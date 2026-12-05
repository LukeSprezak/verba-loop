"""HTTP API of the panel: watch graph threads and start new ones."""

import os
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated, Any, cast

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import StateSnapshot
import psycopg
from psycopg.rows import DictRow, dict_row
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, Field

from verba_loop.graph import SERDE, BlogInput, BlogState, Context, Topic, TopicChoice, build_graph, is_accepted
from verba_loop.i18n import t
from verba_loop.progress import CheckpointView, ThreadStatus, TimelineStep, build_timeline, derive_status, from_snapshot
from verba_loop.profile import load_profile
from verba_loop.runner import RunConflictError, RunManager
from verba_loop.threads import (
    DraftVersion,
    Origin,
    ThreadRow,
    get_thread,
    list_threads,
    load_versions,
    record_resume,
    register_thread,
)


@dataclass(frozen=True)
class Services:
    """Long-lived objects shared by the request handlers."""

    graph: CompiledStateGraph[BlogState, Context, BlogInput, BlogState]
    app_pool: ConnectionPool
    runs: RunManager


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open the connection pools, compile the graph and stop background runs on shutdown."""
    url = os.environ["DATABASE_URL"]
    with (
        ConnectionPool(
            url,
            connection_class=psycopg.Connection[DictRow],
            kwargs={"autocommit": True, "row_factory": dict_row},
        ) as saver_pool,
        ConnectionPool(url, kwargs={"autocommit": True}) as app_pool,
    ):
        saver = PostgresSaver(saver_pool, serde=SERDE)
        saver.setup()
        graph = build_graph(saver)
        runs = RunManager(graph, app_pool)
        app.state.services = Services(graph=graph, app_pool=app_pool, runs=runs)
        try:
            yield
        finally:
            runs.shutdown()


app = FastAPI(lifespan=lifespan)


def services(request: Request) -> Services:
    """Dependency returning the objects created in `lifespan`."""
    return cast(Services, request.app.state.services)


class ThreadSummary(BaseModel):
    """One row of the thread list."""

    thread_id: str
    origin: Origin
    created_at: datetime
    hint: str | None
    title: str | None
    status: ThreadStatus
    revision: int
    last_score: int | None


class ThreadDetail(BaseModel):
    """Everything the panel shows about one thread."""

    thread_id: str
    origin: Origin
    hint: str | None
    status: ThreadStatus
    proposals: list[Topic]
    topic: Topic | None
    extra_notes: str | None
    timeline: list[TimelineStep]
    versions: list[DraftVersion]
    langfuse_url: str


@app.get("/api/threads")
def get_threads(
    svc: Annotated[Services, Depends(services)], origin: Annotated[list[Origin] | None, Query()] = None
) -> list[ThreadSummary]:
    """List threads, newest first; `origin` defaults to panel and CLI threads, so evaluations stay hidden."""
    origins: list[Origin] = ["panel", "cli"] if origin is None else origin
    with svc.app_pool.connection() as conn:
        threads = list_threads(conn, origins)
    summaries = []
    for thread in threads:
        latest = _latest(svc.graph.get_state(_config(thread.thread_id)))
        values = _values(latest)
        topic: Topic | None = values.get("topic")
        critique = values.get("critique")
        summaries.append(
            ThreadSummary(
                thread_id=thread.thread_id,
                origin=thread.origin,
                created_at=thread.created_at,
                hint=thread.hint,
                title=None if topic is None else topic.title,
                status=_status(thread, latest, svc),
                revision=values.get("revision", 0),
                last_score=None if critique is None else critique.score,
            )
        )
    return summaries


@app.get("/api/threads/{thread_id}")
def get_thread_detail(thread_id: str, svc: Annotated[Services, Depends(services)]) -> ThreadDetail:
    """Return the thread with its proposals, chosen topic, timeline and saved versions.

    Raises:
        HTTPException: 404 when the thread was never registered.
    """
    with svc.app_pool.connection() as conn:
        thread = _registered(conn, thread_id)
        versions = load_versions(conn, thread_id)
    history = list(svc.graph.get_state_history(_config(thread_id)))
    latest = history[0] if history else None
    values = _values(latest)
    views = [from_snapshot(snapshot) for snapshot in reversed(history)] or [_initial_view(thread)]
    return ThreadDetail(
        thread_id=thread_id,
        origin=thread.origin,
        hint=thread.hint,
        status=_status(thread, latest, svc),
        proposals=values.get("proposals", []),
        topic=values.get("topic"),
        extra_notes=values.get("extra_notes"),
        timeline=build_timeline(views, thread.resumed_at),
        versions=versions,
        langfuse_url=_langfuse_url(thread_id),
    )


class StartRequest(BaseModel):
    """A new article; the hint steers the ideator."""

    hint: str | None = None


class StartResponse(BaseModel):
    """The id of the thread that was started."""

    thread_id: str


class ChoiceRequest(BaseModel):
    """The author's topic choice: index into the proposals and optional notes for the writer."""

    index: int = Field(ge=0)
    extra_notes: str | None = None


@app.exception_handler(RunConflictError)
def run_conflict(request: Request, error: RunConflictError) -> JSONResponse:
    """Answer 409 when the thread is already being run."""
    return JSONResponse(status_code=409, content={"detail": t("api.already_running", thread_id=str(error))})


@app.post("/api/threads", status_code=202)
def start_thread(body: StartRequest, svc: Annotated[Services, Depends(services)]) -> StartResponse:
    """Register a new panel thread and run the ideator in the background."""
    thread_id = str(uuid.uuid4())
    with svc.app_pool.connection() as conn:
        # Load first, so a missing profile leaves no thread on the list.
        profile = load_profile(conn)
        register_thread(conn, thread_id, "panel", body.hint)
    svc.runs.start(thread_id, {"profile": profile, "hint": body.hint})
    return StartResponse(thread_id=thread_id)


@app.post("/api/threads/{thread_id}/choice", status_code=202)
def choose_topic(thread_id: str, body: ChoiceRequest, svc: Annotated[Services, Depends(services)]) -> None:
    """Resume a thread waiting for a topic with the author's choice.

    Raises:
        HTTPException: 404 for an unknown thread, 409 when it does not wait for a topic,
            422 when the index is past the proposals.
    """
    with svc.app_pool.connection() as conn:
        thread = _registered(conn, thread_id)
    latest = _latest(svc.graph.get_state(_config(thread_id)))
    if _status(thread, latest, svc) != "waiting_for_topic":
        raise HTTPException(status_code=409, detail=t("api.not_waiting", thread_id=thread_id))
    if body.index >= (count := len(_values(latest)["proposals"])):
        raise HTTPException(status_code=422, detail=t("api.topic_out_of_range", index=body.index, count=count))
    svc.runs.choose(thread_id, TopicChoice(index=body.index, extra_notes=body.extra_notes))


@app.post("/api/threads/{thread_id}/resume", status_code=202)
def resume_thread(thread_id: str, svc: Annotated[Services, Depends(services)]) -> None:
    """Continue a stalled thread from its last checkpoint.

    Raises:
        HTTPException: 404 for an unknown thread, 409 when it is not stalled.
    """
    with svc.app_pool.connection() as conn:
        thread = _registered(conn, thread_id)
    if _status(thread, _latest(svc.graph.get_state(_config(thread_id))), svc) != "stalled":
        raise HTTPException(status_code=409, detail=t("api.not_stalled", thread_id=thread_id))
    svc.runs.resume(thread_id)
    with svc.app_pool.connection() as conn:
        record_resume(conn, thread_id)


def _registered(conn: psycopg.Connection, thread_id: str) -> ThreadRow:
    if (thread := get_thread(conn, thread_id)) is None:
        raise HTTPException(status_code=404, detail=t("api.thread_not_found", thread_id=thread_id))
    return thread


def _config(thread_id: str) -> RunnableConfig:
    return {"configurable": {"thread_id": thread_id}}


def _latest(snapshot: StateSnapshot) -> StateSnapshot | None:
    """The snapshot, or None when the thread has no checkpoint yet."""
    return snapshot if snapshot.created_at is not None else None


def _values(snapshot: StateSnapshot | None) -> dict[str, Any]:
    # Evaluation threads skip the ideator and fresh threads have no state yet, so keys may be missing.
    return {} if snapshot is None else cast(dict[str, Any], snapshot.values)


def _initial_view(thread: ThreadRow) -> CheckpointView:
    """Stand-in for a thread registered moments ago whose first checkpoint is not written yet."""
    return CheckpointView(created_at=thread.created_at, next=("__start__",), interrupted=False)


def _status(thread: ThreadRow, latest: StateSnapshot | None, svc: Services) -> ThreadStatus:
    last = _initial_view(thread) if latest is None else from_snapshot(latest)
    return derive_status(
        last,
        executing=svc.runs.is_running(thread.thread_id),
        accepted=latest is not None and not last.next and is_accepted(cast(BlogState, latest.values)),
        now=datetime.now(UTC),
    )


def _langfuse_url(thread_id: str) -> str:
    return f"{os.environ['LANGFUSE_BASE_URL']}/project/{os.environ['LANGFUSE_INIT_PROJECT_ID']}/sessions/{thread_id}"
