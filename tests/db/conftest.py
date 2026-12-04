import os
import uuid
from collections.abc import Callable, Iterator
from dataclasses import replace
from typing import Any, cast
from unittest.mock import create_autospec

import psycopg
import pytest
from fastapi.testclient import TestClient
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row

from verba_loop.api import Services, app, services
from verba_loop.graph import SERDE, Context, Topic
from verba_loop.profile import AuthorProfile
from verba_loop.runner import RunManager
from verba_loop.threads import register_thread

PROFILE = AuthorProfile(
    tone_of_voice="bezpośredni",
    style_rules=["Pisz krótko."],
    banned_phrases=[],
    sample_excerpts=["Próbka."],
)
PROPOSALS = [
    Topic(title="Checkpointy w LangGraph", angle="Dziennik, nie cache.", outline=["Problem", "Rozwiązanie"]),
    Topic(title="Fallbacki modeli", angle="Zapasowy model to nie darmowy lunch.", outline=["Koszt", "Jakość"]),
]


@pytest.fixture
def db_conn() -> Iterator[psycopg.Connection]:
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        yield conn


@pytest.fixture
def created_threads(db_conn: psycopg.Connection) -> Iterator[list[str]]:
    """Thread ids to delete after the test, with their drafts and checkpoints."""
    created: list[str] = []
    yield created
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, row_factory=dict_row) as saver_conn:
        saver = PostgresSaver(saver_conn, serde=SERDE)
        for thread_id in created:
            saver.delete_thread(thread_id)
    db_conn.execute("DELETE FROM drafts WHERE thread_id = ANY(%s)", (created,))
    db_conn.execute("DELETE FROM threads WHERE thread_id = ANY(%s)", (created,))


@pytest.fixture
def make_thread_id(created_threads: list[str]) -> Callable[[], str]:
    def make() -> str:
        thread_id = f"test-{uuid.uuid4()}"
        created_threads.append(thread_id)
        return thread_id

    return make


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_waiting_thread(
    client: TestClient,  # the graph exists only while the app lifespan runs
    db_conn: psycopg.Connection,
    make_thread_id: Callable[[], str],
) -> Callable[[], str]:
    """Return a factory of panel threads paused at the topic choice with two proposals, without LLM calls."""

    def make() -> str:
        thread_id = make_thread_id()
        register_thread(db_conn, thread_id, "panel", None)
        graph = cast(Services, app.state.services).graph
        cfg: RunnableConfig = {"configurable": {"thread_id": thread_id}}
        graph.update_state(cfg, {"profile": PROFILE, "hint": None, "proposals": PROPOSALS}, as_node="ideate")
        graph.invoke(None, cfg, context=Context(conn=db_conn))
        return thread_id

    return make


@pytest.fixture
def runs(client: TestClient) -> Iterator[Any]:
    """Replace the background runner with a mock, so endpoints start no LLM calls."""
    mock = create_autospec(RunManager, instance=True)
    mock.is_running.return_value = False
    real = cast(Services, app.state.services)
    app.dependency_overrides[services] = lambda: replace(real, runs=mock)
    yield mock
    app.dependency_overrides.clear()
