from collections.abc import Callable

import psycopg
import pytest

from verba_loop.graph import CritiqueResult, Issue
from verba_loop.threads import get_thread, list_threads, load_versions, record_resume, register_thread

pytestmark = pytest.mark.db


def test_register_and_get_thread(db_conn: psycopg.Connection, make_thread_id: Callable[[], str]) -> None:
    thread_id = make_thread_id()
    register_thread(db_conn, thread_id, "panel", "hint")

    row = get_thread(db_conn, thread_id)

    assert row is not None
    assert (row.thread_id, row.origin, row.hint) == (thread_id, "panel", "hint")


def test_get_unknown_thread_returns_none(db_conn: psycopg.Connection) -> None:
    assert get_thread(db_conn, "test-missing") is None


def test_list_threads_filters_origin_newest_first(
    db_conn: psycopg.Connection, make_thread_id: Callable[[], str]
) -> None:
    older, newer, evaluation = make_thread_id(), make_thread_id(), make_thread_id()
    register_thread(db_conn, older, "panel", None)
    register_thread(db_conn, newer, "panel", None)
    register_thread(db_conn, evaluation, "eval", None)

    rows = list_threads(db_conn, ["panel"])

    assert {row.origin for row in rows} == {"panel"}
    assert [row.thread_id for row in rows if row.thread_id in {older, newer, evaluation}] == [newer, older]


def test_load_versions_reads_drafts(db_conn: psycopg.Connection, make_thread_id: Callable[[], str]) -> None:
    thread_id = make_thread_id()
    critique = CritiqueResult(score=6, issues=[Issue(quote="a", problem="b", suggestion="c")])
    for version, fact_hits in ((2, ["zły identyfikator"]), (1, None)):
        db_conn.execute(
            "INSERT INTO drafts (thread_id, version, content, critique, banned_hits, constraint_hits, fact_hits)"
            " VALUES (%s, %s, %s, %s::jsonb, %s, %s, %s)",
            (thread_id, version, "jeden dwa  trzy", critique.model_dump_json(), [], ["za krótki"], fact_hits),
        )

    versions = load_versions(db_conn, thread_id)

    assert [v.version for v in versions] == [1, 2]
    first, second = versions
    assert first.critique == critique
    assert first.fact_hits is None
    assert first.unverified_issues is None
    assert first.words == 3
    assert first.constraint_hits == ["za krótki"]
    assert second.fact_hits == ["zły identyfikator"]
    assert first.model_dump()["words"] == 3


def test_record_resume_appends_timestamps(db_conn: psycopg.Connection, make_thread_id: Callable[[], str]) -> None:
    thread_id = make_thread_id()
    register_thread(db_conn, thread_id, "panel", None)

    record_resume(db_conn, thread_id)
    record_resume(db_conn, thread_id)

    row = get_thread(db_conn, thread_id)
    assert row is not None
    first, second = row.resumed_at
    assert first <= second
