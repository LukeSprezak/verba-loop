import operator
import re
from dataclasses import dataclass
from typing import Annotated, Literal, TypedDict

import psycopg
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt
from pydantic import BaseModel, ConfigDict, Field

from verba_loop.i18n import t
from verba_loop.llm import chat_model
from verba_loop.profile import AuthorProfile
from verba_loop.prompt_loader import load_prompt

APPROVAL_THRESHOLD = 8
MAX_REVISIONS = 3
MIN_WORDS, MAX_WORDS = 800, 1_500
# Mid-range target: Claude treats the lower bound as the goal and undershoots it.
TARGET_WORDS = (MIN_WORDS + MAX_WORDS) // 2

SERDE = JsonPlusSerializer(
    allowed_msgpack_modules=[
        ("verba_loop.profile", "AuthorProfile"),
        ("verba_loop.graph", "Topic"),
        ("verba_loop.graph", "Issue"),
        ("verba_loop.graph", "CritiqueResult"),
    ]
)


class Topic(BaseModel):
    model_config = ConfigDict(frozen=True)

    title: str = Field(description=t("schema.topic.title"))
    angle: str = Field(description=t("schema.topic.angle"))
    outline: list[str] = Field(description=t("schema.topic.outline"))


class TopicProposals(BaseModel):
    topics: list[Topic] = Field(min_length=3, max_length=5)


class TopicChoice(BaseModel):
    index: int
    extra_notes: str | None


class Issue(BaseModel):
    model_config = ConfigDict(frozen=True)

    quote: str = Field(description=t("schema.issue.quote"))
    problem: str = Field(description=t("schema.issue.problem"))
    suggestion: str = Field(description=t("schema.issue.suggestion"))


class CritiqueResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    score: int = Field(ge=1, le=10, description=t("schema.critique.score", threshold=APPROVAL_THRESHOLD))
    issues: list[Issue] = Field(description=t("schema.critique.issues"))

    @property
    def approved(self) -> bool:
        return self.score >= APPROVAL_THRESHOLD


@dataclass(frozen=True)
class Context:
    conn: psycopg.Connection


class BlogState(TypedDict):
    profile: AuthorProfile
    hint: str | None
    proposals: list[Topic]
    topic: Topic
    extra_notes: str | None
    draft: str
    critique: CritiqueResult
    revision: Annotated[int, operator.add]
    banned_hits: list[str]
    constraint_hits: list[str]


def find_banned_phrases(text: str, phrases: list[str]) -> list[str]:
    return [p for p in phrases if re.search(_phrase_pattern(p), text, re.IGNORECASE)]


def _phrase_pattern(phrase: str) -> str:
    # A word boundary only makes sense on a side where the phrase itself starts/ends with a word character.
    start = r"(?<!\w)" if re.match(r"\w", phrase) else ""
    end = r"(?!\w)" if re.search(r"\w$", phrase) else ""
    return start + re.escape(phrase) + end


def h2_headings(draft: str) -> list[str]:
    headings, in_code = [], False
    for line in draft.splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
        elif not in_code and line.startswith("## "):
            headings.append(line[3:].strip())
    return headings


def check_constraints(draft: str, outline: list[str]) -> list[str]:
    words = len(draft.split())
    length = [] if MIN_WORDS <= words <= MAX_WORDS else [t("constraint.length", words=words, min=MIN_WORDS, max=MAX_WORDS)]
    headings = h2_headings(draft)
    missing = [t("constraint.missing_section", heading=h2) for h2 in outline if h2 not in headings]
    extra = [t("constraint.extra_section", heading=h2) for h2 in headings if h2 not in outline]
    # Order and duplicates are only worth reporting once every section is the right one.
    order = [] if missing or extra or headings == outline else [t("constraint.section_order", outline=" → ".join(outline))]
    return length + missing + extra + order


def quote_in(quote: str, text: str) -> bool:
    quote = " ".join(quote.split())
    return bool(quote) and quote in " ".join(text.split())


def ideate(state: BlogState) -> dict:
    spec = load_prompt("ideator")
    result = chat_model(spec, TopicProposals).invoke(
        spec.render(profile=state["profile"], hint=state["hint"])
    )
    assert isinstance(result, TopicProposals)
    return {"proposals": result.topics}


def select_topic(state: BlogState) -> dict:
    choice = TopicChoice.model_validate(interrupt(state["proposals"]))
    return {"topic": state["proposals"][choice.index], "extra_notes": choice.extra_notes}


def write_draft(state: BlogState) -> dict:
    spec = load_prompt("writer")
    message = chat_model(spec).invoke(
        spec.render(
            profile=state["profile"],
            topic=state["topic"],
            extra_notes=state["extra_notes"],
            min_words=MIN_WORDS,
            max_words=MAX_WORDS,
            target_words=TARGET_WORDS,
            words_per_section=TARGET_WORDS // len(state["topic"].outline),
        )
    )
    return {"draft": str(message.text)}


def review(state: BlogState) -> dict:
    spec = load_prompt("critic")
    result = chat_model(spec, CritiqueResult).invoke(
        spec.render(
            profile=state["profile"],
            topic=state["topic"],
            draft=state["draft"],
            previous_critique=state["critique"] if state["revision"] else None,
        )
    )
    assert isinstance(result, CritiqueResult)
    # A quote missing from the draft sends the Editor after text that does not exist.
    issues = [issue for issue in result.issues if quote_in(issue.quote, state["draft"])]
    return {
        "critique": result.model_copy(update={"issues": issues}),
        "banned_hits": find_banned_phrases(state["draft"], state["profile"].banned_phrases),
        "constraint_hits": check_constraints(state["draft"], state["topic"].outline),
    }


def edit(state: BlogState) -> dict:
    spec = load_prompt("editor")
    message = chat_model(spec).invoke(
        spec.render(
            profile=state["profile"],
            topic=state["topic"],
            draft=state["draft"],
            critique=state["critique"],
            banned_hits=state["banned_hits"],
            constraint_hits=state["constraint_hits"],
        )
    )
    return {"draft": str(message.text), "revision": 1}


def save_version(state: BlogState, config: RunnableConfig, runtime: Runtime[Context]) -> dict:
    runtime.context.conn.execute(
        """
        INSERT INTO drafts (thread_id, version, content, critique, banned_hits, constraint_hits)
        VALUES (%s, %s, %s, %s::jsonb, %s, %s)
        ON CONFLICT (thread_id, version) DO UPDATE
        SET content = EXCLUDED.content, critique = EXCLUDED.critique,
            banned_hits = EXCLUDED.banned_hits, constraint_hits = EXCLUDED.constraint_hits
        """,
        (
            config["configurable"]["thread_id"],
            state["revision"] + 1,
            state["draft"],
            state["critique"].model_dump_json(),
            state["banned_hits"],
            state["constraint_hits"],
        ),
    )
    return {}


def route_after_review(state: BlogState) -> Literal["edit", "__end__"]:
    nothing_to_fix = state["critique"].approved or not state["critique"].issues
    blocked = state["banned_hits"] or state["constraint_hits"]
    if (nothing_to_fix and not blocked) or state["revision"] >= MAX_REVISIONS:
        return END
    return "edit"


def build_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    builder = StateGraph(BlogState, context_schema=Context)
    builder.add_sequence([ideate, select_topic, write_draft, review, save_version])
    builder.add_node(edit)
    builder.add_edge(START, "ideate")
    builder.add_conditional_edges("save_version", route_after_review)
    builder.add_edge("edit", "review")
    return builder.compile(checkpointer=checkpointer)
