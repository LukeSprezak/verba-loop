import operator
import re
from typing import Annotated, Literal, TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import interrupt
from pydantic import BaseModel, ConfigDict, Field

from verba_loop.i18n import t
from verba_loop.llm import chat_model
from verba_loop.profile import AuthorProfile
from verba_loop.prompt_loader import load_prompt

APPROVAL_THRESHOLD = 8
MAX_REVISIONS = 3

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


def find_banned_phrases(text: str, phrases: list[str]) -> list[str]:
    return [p for p in phrases if re.search(_phrase_pattern(p), text, re.IGNORECASE)]


def _phrase_pattern(phrase: str) -> str:
    # A word boundary only makes sense on a side where the phrase itself starts/ends with a word character.
    start = r"(?<!\w)" if re.match(r"\w", phrase) else ""
    end = r"(?!\w)" if re.search(r"\w$", phrase) else ""
    return start + re.escape(phrase) + end


def ideate(state: BlogState) -> dict:
    spec = load_prompt("ideator")
    result = chat_model(spec).with_structured_output(TopicProposals).invoke(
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
        spec.render(profile=state["profile"], topic=state["topic"], extra_notes=state["extra_notes"])
    )
    return {"draft": message.text}


def review(state: BlogState) -> dict:
    spec = load_prompt("critic")
    result = chat_model(spec).with_structured_output(CritiqueResult).invoke(
        spec.render(profile=state["profile"], topic=state["topic"], draft=state["draft"])
    )
    assert isinstance(result, CritiqueResult)
    return {"critique": result, "banned_hits": find_banned_phrases(state["draft"], state["profile"].banned_phrases)}


def edit(state: BlogState) -> dict:
    spec = load_prompt("editor")
    message = chat_model(spec).invoke(
        spec.render(
            profile=state["profile"],
            draft=state["draft"],
            critique=state["critique"],
            banned_hits=state["banned_hits"],
        )
    )
    return {"draft": message.text, "revision": 1}


def route_after_review(state: BlogState) -> Literal["edit", "__end__"]:
    nothing_to_fix = state["critique"].approved or not state["critique"].issues
    if (nothing_to_fix and not state["banned_hits"]) or state["revision"] >= MAX_REVISIONS:
        return END
    return "edit"


def build_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    builder = StateGraph(BlogState)
    builder.add_sequence([ideate, select_topic, write_draft, review])
    builder.add_node(edit)
    builder.add_edge(START, "ideate")
    builder.add_conditional_edges("review", route_after_review)
    builder.add_edge("edit", "review")
    return builder.compile(checkpointer=checkpointer)
