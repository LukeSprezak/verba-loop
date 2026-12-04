import os
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import psycopg
import pytest
import yaml
from langchain_core.runnables import RunnableConfig
from langfuse import get_client
from langfuse.langchain import CallbackHandler
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from pydantic import BaseModel

from tests.evals.judge import StyleScore, StyleVerdict, judge_style, score_verdict
from verba_loop.graph import SERDE, BlogState, Context, Topic, build_graph
from verba_loop.llm import FallbackEvent, FallbackMonitor
from verba_loop.profile import AuthorProfile
from verba_loop.prompt_loader import load_prompt
from verba_loop.threads import register_thread

EVALS_DIR = Path(__file__).parent


class EvalCase(BaseModel):
    id: str
    topic: Topic
    extra_notes: str | None


@dataclass(frozen=True)
class EvalRun:
    state: BlogState
    verdict: StyleVerdict
    score: StyleScore
    fallbacks: list[FallbackEvent]
    critic_unverified_quotes: int


CASES = [
    EvalCase.model_validate(case) for case in yaml.safe_load((EVALS_DIR / "cases.yaml").read_text(encoding="utf-8"))
]


def report_scores(thread_id: str, run: EvalRun, metadata: dict[str, object]) -> None:
    client = get_client()
    client.create_score(
        name="style_violations_per_1k",
        value=run.score.violations_per_1k,
        session_id=thread_id,
        comment="\n".join(f"{count}x {rule}" for rule, count in run.score.per_rule.items()),
        metadata=metadata,
    )
    client.create_score(
        name="judge_unverified_quotes", value=run.score.unverified_quotes, session_id=thread_id, metadata=metadata
    )
    client.create_score(name="edit_rounds", value=run.state["revision"], session_id=thread_id, metadata=metadata)
    client.create_score(name="fallback_calls", value=len(run.fallbacks), session_id=thread_id, metadata=metadata)
    client.create_score(
        name="critic_unverified_quotes", value=run.critic_unverified_quotes, session_id=thread_id, metadata=metadata
    )
    client.create_score(
        name="fact_errors",
        value=len(run.state["fact_hits"]),
        session_id=thread_id,
        comment="\n".join(run.state["fact_hits"]),
        metadata=metadata,
    )


@pytest.fixture(scope="session")
def profile() -> AuthorProfile:
    return AuthorProfile.model_validate_json((EVALS_DIR / "profile.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module", params=CASES, ids=lambda case: case.id)
def eval_run(request: pytest.FixtureRequest, profile: AuthorProfile) -> EvalRun:
    case: EvalCase = request.param
    versions = {
        "critic_version": load_prompt("critic").version,
        "writer_version": load_prompt("writer").version,
        "judge_version": load_prompt("judge").version,
    }
    url = os.environ["DATABASE_URL"]
    thread_id = f"eval-{case.id}-{uuid.uuid4()}"
    monitor = FallbackMonitor()
    cfg: RunnableConfig = {
        "configurable": {"thread_id": thread_id},
        "callbacks": [CallbackHandler(), monitor],
        "metadata": {
            "langfuse_session_id": thread_id,
            "langfuse_tags": [
                "eval",
                f"critic-v{versions['critic_version']}",
                f"writer-v{versions['writer_version']}",
                f"judge-v{versions['judge_version']}",
            ],
        },
    }
    with (
        psycopg.connect(url, autocommit=True, row_factory=dict_row) as saver_conn,
        psycopg.connect(url, autocommit=True) as app_conn,
    ):
        saver = PostgresSaver(saver_conn, serde=SERDE)
        saver.setup()
        graph = build_graph(saver)
        register_thread(app_conn, thread_id, "eval", None)
        graph.update_state(
            cfg,
            {"profile": profile, "hint": None, "topic": case.topic, "extra_notes": case.extra_notes},
            as_node="select_topic",
        )
        state = cast(BlogState, graph.invoke(None, cfg, context=Context(conn=app_conn)))
        row = app_conn.execute(
            "SELECT coalesce(sum(jsonb_array_length(unverified_issues)), 0) FROM drafts WHERE thread_id = %s",
            (thread_id,),
        ).fetchone()
    assert row is not None
    verdict = judge_style(profile, state["draft"], cfg)
    run = EvalRun(
        state=state,
        verdict=verdict,
        score=score_verdict(verdict, state["draft"]),
        fallbacks=monitor.events,
        critic_unverified_quotes=row[0],
    )
    report_scores(thread_id, run, {"case_id": case.id, **versions})
    return run
