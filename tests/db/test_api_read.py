from collections.abc import Callable

import psycopg
import pytest
from fastapi.testclient import TestClient

from verba_loop.graph import CritiqueResult
from verba_loop.threads import register_thread

pytestmark = pytest.mark.db


def test_detail_waiting_for_topic(client: TestClient, make_waiting_thread: Callable[[], str]) -> None:
    thread_id = make_waiting_thread()

    detail = client.get(f"/api/threads/{thread_id}").json()

    assert detail["status"] == "waiting_for_topic"
    assert [p["title"] for p in detail["proposals"]] == ["Checkpointy w LangGraph", "Fallbacki modeli"]
    assert detail["topic"] is None
    assert detail["timeline"][-1]["node"] == "select_topic"
    assert detail["timeline"][-1]["finished_at"] is None
    assert detail["langfuse_url"].endswith(f"/sessions/{thread_id}")


def test_detail_unknown_thread_404(client: TestClient) -> None:
    assert client.get("/api/threads/test-missing").status_code == 404


def test_detail_fresh_thread_without_checkpoints_is_running(
    client: TestClient, db_conn: psycopg.Connection, make_thread_id: Callable[[], str]
) -> None:
    thread_id = make_thread_id()
    register_thread(db_conn, thread_id, "panel", "hint")

    detail = client.get(f"/api/threads/{thread_id}").json()

    assert detail["status"] == "running"
    assert detail["timeline"] == []
    assert detail["proposals"] == []
    assert detail["hint"] == "hint"


def test_list_hides_eval_by_default(
    client: TestClient,
    db_conn: psycopg.Connection,
    make_thread_id: Callable[[], str],
    make_waiting_thread: Callable[[], str],
) -> None:
    waiting = make_waiting_thread()
    evaluation = make_thread_id()
    register_thread(db_conn, evaluation, "eval", None)
    hinted = make_thread_id()
    register_thread(db_conn, hinted, "panel", "o checkpointach")

    default = {row["thread_id"]: row for row in client.get("/api/threads").json()}
    evals = {row["thread_id"] for row in client.get("/api/threads", params={"origin": "eval"}).json()}

    assert evaluation not in default
    assert evaluation in evals
    assert waiting not in evals
    assert default[waiting]["status"] == "waiting_for_topic"
    assert (default[waiting]["title"], default[waiting]["revision"], default[waiting]["last_score"]) == (None, 0, None)
    assert default[hinted]["hint"] == "o checkpointach"


def test_detail_versions_from_drafts(
    client: TestClient, db_conn: psycopg.Connection, make_waiting_thread: Callable[[], str]
) -> None:
    thread_id = make_waiting_thread()
    db_conn.execute(
        "INSERT INTO drafts (thread_id, version, content, critique, banned_hits)"
        " VALUES (%s, 1, 'raz dwa', %s::jsonb, '{}')",
        (thread_id, CritiqueResult(score=6, issues=[]).model_dump_json()),
    )

    [version] = client.get(f"/api/threads/{thread_id}").json()["versions"]

    assert (version["version"], version["critique"]["score"], version["words"]) == (1, 6, 2)
