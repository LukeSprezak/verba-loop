import os
import uuid
from collections.abc import Callable, Iterator

import psycopg
import pytest
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row

from verba_loop.graph import SERDE


@pytest.fixture
def db_conn() -> Iterator[psycopg.Connection]:
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        yield conn


@pytest.fixture
def make_thread_id(db_conn: psycopg.Connection) -> Iterator[Callable[[], str]]:
    created: list[str] = []

    def make() -> str:
        thread_id = f"test-{uuid.uuid4()}"
        created.append(thread_id)
        return thread_id

    yield make
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True, row_factory=dict_row) as saver_conn:
        saver = PostgresSaver(saver_conn, serde=SERDE)
        for thread_id in created:
            saver.delete_thread(thread_id)
    db_conn.execute("DELETE FROM drafts WHERE thread_id = ANY(%s)", (created,))
    db_conn.execute("DELETE FROM threads WHERE thread_id = ANY(%s)", (created,))
