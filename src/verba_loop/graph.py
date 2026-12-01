from typing import TypedDict

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import interrupt
from pydantic import BaseModel, ConfigDict, Field

from verba_loop.llm import chat_model
from verba_loop.profile import AuthorProfile
from verba_loop.prompt_loader import load_prompt

SERDE = JsonPlusSerializer(
    allowed_msgpack_modules=[("verba_loop.profile", "AuthorProfile"), ("verba_loop.graph", "Topic")]
)


class Topic(BaseModel):
    model_config = ConfigDict(frozen=True)

    title: str = Field(description="Tytuł artykułu, konkretny, bez clickbaitu.")
    angle: str = Field(description="Teza artykułu w jednym zdaniu, z którą czytelnik mógłby się nie zgodzić.")
    outline: list[str] = Field(description="Od 3 do 6 nagłówków H2, sam tekst bez '##' i bez numeracji.")


class TopicProposals(BaseModel):
    topics: list[Topic] = Field(min_length=3, max_length=5)


class TopicChoice(BaseModel):
    index: int
    extra_notes: str | None


class BlogState(TypedDict):
    profile: AuthorProfile
    hint: str | None
    proposals: list[Topic]
    topic: Topic
    extra_notes: str | None
    draft: str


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


def build_graph(checkpointer: BaseCheckpointSaver) -> CompiledStateGraph:
    builder = StateGraph(BlogState)
    builder.add_sequence([ideate, select_topic, write_draft])
    builder.add_edge(START, "ideate")
    return builder.compile(checkpointer=checkpointer)
