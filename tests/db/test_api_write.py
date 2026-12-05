from collections.abc import Callable
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient

from verba_loop.graph import TopicChoice
from verba_loop.i18n import t
from verba_loop.profile import load_profile
from verba_loop.runner import RunConflictError
from verba_loop.threads import get_thread, register_thread

pytestmark = pytest.mark.db


def test_start_registers_panel_thread(
    client: TestClient, runs: Any, db_conn: psycopg.Connection, created_threads: list[str]
) -> None:
    response = client.post("/api/threads", json={"hint": "x"})
    thread_id = response.json()["thread_id"]
    created_threads.append(thread_id)

    assert response.status_code == 202
    thread = get_thread(db_conn, thread_id)
    assert thread is not None
    assert (thread.origin, thread.hint) == ("panel", "x")
    runs.start.assert_called_once_with(thread_id, {"profile": load_profile(db_conn), "hint": "x"})


def test_choice_resumes_waiting_thread(client: TestClient, runs: Any, make_waiting_thread: Callable[[], str]) -> None:
    thread_id = make_waiting_thread()

    response = client.post(f"/api/threads/{thread_id}/choice", json={"index": 1, "extra_notes": "y"})

    assert response.status_code == 202
    runs.choose.assert_called_once_with(thread_id, TopicChoice(index=1, extra_notes="y"))


@pytest.mark.parametrize("index", [2, -1])
def test_choice_index_out_of_range_422(
    client: TestClient, runs: Any, make_waiting_thread: Callable[[], str], index: int
) -> None:
    thread_id = make_waiting_thread()

    response = client.post(f"/api/threads/{thread_id}/choice", json={"index": index})

    assert response.status_code == 422
    runs.choose.assert_not_called()


def test_choice_conflict_409(client: TestClient, runs: Any, make_waiting_thread: Callable[[], str]) -> None:
    thread_id = make_waiting_thread()
    runs.choose.side_effect = RunConflictError(thread_id)

    assert client.post(f"/api/threads/{thread_id}/choice", json={"index": 0}).status_code == 409


def test_choice_on_thread_not_waiting_409(
    client: TestClient, runs: Any, db_conn: psycopg.Connection, make_thread_id: Callable[[], str]
) -> None:
    thread_id = make_thread_id()
    register_thread(db_conn, thread_id, "panel", None)

    assert client.post(f"/api/threads/{thread_id}/choice", json={"index": 0}).status_code == 409
    runs.choose.assert_not_called()


def test_choice_unknown_thread_404(client: TestClient, runs: Any) -> None:
    response = client.post("/api/threads/test-missing/choice", json={"index": 0})

    assert response.status_code == 404
    assert response.json()["detail"] == t("api.thread_not_found", thread_id="test-missing")


def test_resume_requires_stalled_409(client: TestClient, runs: Any, make_waiting_thread: Callable[[], str]) -> None:
    thread_id = make_waiting_thread()

    assert client.post(f"/api/threads/{thread_id}/resume").status_code == 409
    runs.resume.assert_not_called()


def test_resume_stalled_thread(
    client: TestClient, runs: Any, db_conn: psycopg.Connection, make_thread_id: Callable[[], str]
) -> None:
    thread_id = make_thread_id()
    register_thread(db_conn, thread_id, "panel", None)
    db_conn.execute("UPDATE threads SET created_at = now() - interval '10 minutes' WHERE thread_id = %s", (thread_id,))

    assert client.post(f"/api/threads/{thread_id}/resume").status_code == 202
    runs.resume.assert_called_once_with(thread_id)
    thread = get_thread(db_conn, thread_id)
    assert thread is not None
    assert len(thread.resumed_at) == 1
