import os
import uuid
from pathlib import Path

import psycopg
import pytest
import yaml
from langfuse.langchain import CallbackHandler
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from pydantic import BaseModel

from verba_loop.graph import SERDE, BlogState, Context, Topic, build_graph
from verba_loop.profile import AuthorProfile

EVALS_DIR = Path(__file__).parent


class EvalCase(BaseModel):
    id: str
    topic: Topic
    extra_notes: str | None


CASES = [EvalCase.model_validate(case) for case in yaml.safe_load((EVALS_DIR / "cases.yaml").read_text(encoding="utf-8"))]


@pytest.fixture(scope="session")
def profile() -> AuthorProfile:
    return AuthorProfile.model_validate_json((EVALS_DIR / "profile.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module", params=CASES, ids=lambda case: case.id)
def final_state(request: pytest.FixtureRequest, profile: AuthorProfile) -> BlogState:
    case: EvalCase = request.param
    url = os.environ["DATABASE_URL"]
    thread_id = f"eval-{case.id}-{uuid.uuid4()}"
    cfg = {
        "configurable": {"thread_id": thread_id},
        "callbacks": [CallbackHandler()],
        "metadata": {"langfuse_session_id": thread_id, "langfuse_tags": ["eval"]},
    }
    with (
        psycopg.connect(url, autocommit=True, row_factory=dict_row) as saver_conn,
        psycopg.connect(url, autocommit=True) as app_conn,
    ):
        saver = PostgresSaver(saver_conn, serde=SERDE)
        saver.setup()
        graph = build_graph(saver)
        graph.update_state(
            cfg,
            {"profile": profile, "hint": None, "topic": case.topic, "extra_notes": case.extra_notes},
            as_node="select_topic",
        )
        return graph.invoke(None, cfg, context=Context(conn=app_conn))
