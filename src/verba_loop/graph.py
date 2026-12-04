"""Blog writing graph: ideation, topic choice by a human, drafting and the critic-editor loop."""

import operator
import re
from dataclasses import dataclass
from typing import Annotated, Literal, TypedDict

import psycopg
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from verba_loop.facts import describe_error, find_false_claims
from verba_loop.i18n import t
from verba_loop.llm import chat_model
from verba_loop.profile import AuthorProfile
from verba_loop.prompt_loader import load_prompt
from verba_loop.quotes import quote_in

APPROVAL_THRESHOLD = 8
MAX_REVISIONS = 3
MIN_WORDS, MAX_WORDS = 800, 1_500
# Claude delivers 55-80% of the requested length; aiming near the upper bound lands inside the range.
TARGET_WORDS = 1_400

SERDE = JsonPlusSerializer(
    allowed_msgpack_modules=[
        ("verba_loop.profile", "AuthorProfile"),
        ("verba_loop.graph", "Topic"),
        ("verba_loop.graph", "Issue"),
        ("verba_loop.graph", "CritiqueResult"),
    ]
)


class Topic(BaseModel):
    """Article idea with a fixed outline of H2 headings."""

    model_config = ConfigDict(frozen=True)

    title: str = Field(description=t("schema.topic.title"))
    angle: str = Field(description=t("schema.topic.angle"))
    outline: list[str] = Field(description=t("schema.topic.outline"))


class TopicProposals(BaseModel):
    """Structured output of the ideator prompt."""

    topics: list[Topic] = Field(min_length=3, max_length=5)


class TopicChoice(BaseModel):
    """Human answer to the topic interrupt: index into the proposals and optional notes."""

    index: int
    extra_notes: str | None


class Issue(BaseModel):
    """One critic remark tied to a quote from the draft."""

    model_config = ConfigDict(frozen=True)

    quote: str = Field(description=t("schema.issue.quote"))
    problem: str = Field(description=t("schema.issue.problem"))
    suggestion: str = Field(description=t("schema.issue.suggestion"))


class CritiqueResult(BaseModel):
    """Critic verdict on a draft version."""

    model_config = ConfigDict(frozen=True)

    score: int = Field(ge=1, le=10, description=t("schema.critique.score", threshold=APPROVAL_THRESHOLD))
    issues: list[Issue] = Field(description=t("schema.critique.issues"))

    @property
    def approved(self) -> bool:
        """Whether the score reaches the approval threshold."""
        return self.score >= APPROVAL_THRESHOLD


@dataclass(frozen=True)
class Context:
    """Run-scoped dependencies for graph nodes."""

    conn: psycopg.Connection


class BlogState(TypedDict):
    """Graph state; `revision` counts edits and is summed across node updates."""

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
    unverified_issues: list[Issue]
    fact_hits: list[str]


class BlogInput(TypedDict):
    """What a new thread starts with."""

    profile: AuthorProfile
    hint: str | None


_ISSUES = TypeAdapter(list[Issue])


def find_banned_phrases(text: str, phrases: list[str]) -> list[str]:
    """Return the phrases that occur in `text` as whole words, ignoring case."""
    return [p for p in phrases if re.search(_phrase_pattern(p), text, re.IGNORECASE)]


def _phrase_pattern(phrase: str) -> str:
    # A word boundary only makes sense on a side where the phrase itself starts/ends with a word character.
    start = r"(?<!\w)" if re.match(r"\w", phrase) else ""
    end = r"(?!\w)" if re.search(r"\w$", phrase) else ""
    return start + re.escape(phrase) + end


def h2_headings(draft: str) -> list[str]:
    """Return the H2 headings of a Markdown draft in order, skipping fenced code blocks."""
    headings, in_code = [], False
    for line in draft.splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
        elif not in_code and line.startswith("## "):
            headings.append(line[3:].strip())
    return headings


def check_constraints(draft: str, outline: list[str]) -> list[str]:
    """Return messages for every violated length or outline requirement; empty when the draft meets them."""
    words = len(draft.split())
    length = (
        [] if MIN_WORDS <= words <= MAX_WORDS else [t("constraint.length", words=words, min=MIN_WORDS, max=MAX_WORDS)]
    )
    headings = h2_headings(draft)
    missing = [t("constraint.missing_section", heading=h2) for h2 in outline if h2 not in headings]
    extra = [t("constraint.extra_section", heading=h2) for h2 in headings if h2 not in outline]
    # Order and duplicates are only worth reporting once every section is the right one.
    order = (
        [] if missing or extra or headings == outline else [t("constraint.section_order", outline=" → ".join(outline))]
    )
    return length + missing + extra + order


def split_issues(issues: list[Issue], draft: str) -> tuple[list[Issue], list[Issue]]:
    """Split critic issues into those whose quote is in the draft and those whose quote is not."""
    verified = [issue for issue in issues if quote_in(issue.quote, draft)]
    unverified = [issue for issue in issues if not quote_in(issue.quote, draft)]
    return verified, unverified


def ideate(state: BlogState) -> dict[str, object]:
    """Propose topics for the author profile and the optional hint."""
    spec = load_prompt("ideator")
    result = chat_model(spec, TopicProposals).invoke(spec.render(profile=state["profile"], hint=state["hint"]))
    assert isinstance(result, TopicProposals)
    return {"proposals": result.topics}


def select_topic(state: BlogState) -> dict[str, object]:
    """Pause the graph until a human picks one of the proposals."""
    choice = TopicChoice.model_validate(interrupt(state["proposals"]))
    return {"topic": state["proposals"][choice.index], "extra_notes": choice.extra_notes}


def write_draft(state: BlogState) -> dict[str, object]:
    """Write the first draft of the chosen topic."""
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


def fact_check(state: BlogState, runtime: Runtime[Context]) -> dict[str, object]:
    """Report identifiers in the draft that do not exist in the installed libraries or PostgreSQL."""
    false_claims = find_false_claims(state["draft"], runtime.context.conn)
    return {"fact_hits": [describe_error(claim) for claim in false_claims]}


def review(state: BlogState) -> dict[str, object]:
    """Critique the draft and run the deterministic checks; drop critic issues quoting text absent from the draft."""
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
    verified, unverified = split_issues(result.issues, state["draft"])
    return {
        "critique": result.model_copy(update={"issues": verified}),
        "unverified_issues": unverified,
        "banned_hits": find_banned_phrases(state["draft"], state["profile"].banned_phrases),
        "constraint_hits": check_constraints(state["draft"], state["topic"].outline),
    }


def edit(state: BlogState) -> dict[str, object]:
    """Revise the draft according to the critique and the failed checks."""
    spec = load_prompt("editor")
    message = chat_model(spec).invoke(
        spec.render(
            profile=state["profile"],
            topic=state["topic"],
            draft=state["draft"],
            critique=state["critique"],
            banned_hits=state["banned_hits"],
            constraint_hits=state["constraint_hits"],
            fact_hits=state["fact_hits"],
        )
    )
    return {"draft": str(message.text), "revision": 1}


def save_version(state: BlogState, runtime: Runtime[Context]) -> dict[str, object]:
    """Store the reviewed draft version with its critique, check results, unverified critic issues and fact errors."""
    info = runtime.execution_info
    # The graph is always compiled with a checkpointer, so every run has a thread_id.
    assert info is not None and info.thread_id is not None
    runtime.context.conn.execute(
        """
        INSERT INTO drafts
            (thread_id, version, content, critique, banned_hits, constraint_hits, unverified_issues, fact_hits)
        VALUES (%s, %s, %s, %s::jsonb, %s, %s, %s::jsonb, %s)
        ON CONFLICT (thread_id, version) DO UPDATE
        SET content = EXCLUDED.content, critique = EXCLUDED.critique,
            banned_hits = EXCLUDED.banned_hits, constraint_hits = EXCLUDED.constraint_hits,
            unverified_issues = EXCLUDED.unverified_issues, fact_hits = EXCLUDED.fact_hits
        """,
        (
            info.thread_id,
            state["revision"] + 1,
            state["draft"],
            state["critique"].model_dump_json(),
            state["banned_hits"],
            state["constraint_hits"],
            _ISSUES.dump_json(state["unverified_issues"]).decode(),
            state["fact_hits"],
        ),
    )
    return {}


def is_accepted(state: BlogState) -> bool:
    """Whether the reviewed draft needs no fixing and no check blocks its approval."""
    nothing_to_fix = state["critique"].approved or not state["critique"].issues
    blocked = state["banned_hits"] or state["constraint_hits"] or state["fact_hits"]
    return nothing_to_fix and not blocked


def route_after_review(state: BlogState) -> Literal["edit", "__end__"]:
    """End when the draft is accepted or when the edit limit is reached."""
    if is_accepted(state) or state["revision"] >= MAX_REVISIONS:
        return "__end__"
    return "edit"


def build_graph(checkpointer: BaseCheckpointSaver[str]) -> CompiledStateGraph[BlogState, Context, BlogInput, BlogState]:
    """Compile the graph; `checkpointer` persists state so a thread can resume after the topic interrupt."""
    builder = StateGraph(BlogState, context_schema=Context, input_schema=BlogInput)
    builder.add_sequence((ideate, select_topic, write_draft, fact_check, review, save_version))
    builder.add_node(edit)
    builder.add_edge(START, "ideate")
    builder.add_conditional_edges("save_version", route_after_review)
    builder.add_edge("edit", "fact_check")
    return builder.compile(checkpointer=checkpointer)
