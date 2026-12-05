"""Graph threads and their saved draft versions, read for the panel."""

from collections.abc import Collection
from datetime import datetime
from typing import Literal

import psycopg
from psycopg.rows import class_row
from pydantic import BaseModel, computed_field

from verba_loop.graph import CritiqueResult, Issue

Origin = Literal["panel", "cli", "eval"]


class ThreadRow(BaseModel):
    """A graph thread, where it was started from and when the panel resumed it after a crash."""

    thread_id: str
    origin: Origin
    hint: str | None
    created_at: datetime
    resumed_at: list[datetime]


class DraftVersion(BaseModel):
    """One reviewed draft version with its critique and check results.

    `fact_hits` and `unverified_issues` are None for versions saved before those checks existed.
    """

    version: int
    content: str
    critique: CritiqueResult
    banned_hits: list[str]
    constraint_hits: list[str]
    fact_hits: list[str] | None
    unverified_issues: list[Issue] | None
    created_at: datetime

    @computed_field  # type: ignore[prop-decorator]  # mypy does not accept a decorator on top of @property
    @property
    def words(self) -> int:
        """Word count, measured the same way as the length constraint."""
        return len(self.content.split())


def register_thread(conn: psycopg.Connection, thread_id: str, origin: Origin, hint: str | None) -> None:
    """Record a new thread so the panel can list it."""
    conn.execute("INSERT INTO threads (thread_id, origin, hint) VALUES (%s, %s, %s)", (thread_id, origin, hint))


def record_resume(conn: psycopg.Connection, thread_id: str) -> None:
    """Remember that a stalled run of the thread was restarted now."""
    conn.execute("UPDATE threads SET resumed_at = array_append(resumed_at, now()) WHERE thread_id = %s", (thread_id,))


def get_thread(conn: psycopg.Connection, thread_id: str) -> ThreadRow | None:
    """Return the thread, or None when it was never registered."""
    with conn.cursor(row_factory=class_row(ThreadRow)) as cur:
        return cur.execute(
            "SELECT thread_id, origin, hint, created_at, resumed_at FROM threads WHERE thread_id = %s", (thread_id,)
        ).fetchone()


def list_threads(conn: psycopg.Connection, origins: Collection[Origin]) -> list[ThreadRow]:
    """Return threads started from the given origins, newest first."""
    with conn.cursor(row_factory=class_row(ThreadRow)) as cur:
        return cur.execute(
            "SELECT thread_id, origin, hint, created_at, resumed_at FROM threads"
            " WHERE origin = ANY(%s) ORDER BY created_at DESC",
            (list(origins),),
        ).fetchall()


def load_versions(conn: psycopg.Connection, thread_id: str) -> list[DraftVersion]:
    """Return the saved versions of a thread, oldest first."""
    with conn.cursor(row_factory=class_row(DraftVersion)) as cur:
        return cur.execute(
            """
            SELECT version, content, critique, banned_hits, constraint_hits, fact_hits, unverified_issues, created_at
            FROM drafts WHERE thread_id = %s ORDER BY version
            """,
            (thread_id,),
        ).fetchall()
