import os
import uuid
from dataclasses import dataclass
from pathlib import Path

import psycopg
import pytest
import yaml
from langfuse import get_client
from langfuse.langchain import CallbackHandler
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from verba_loop.graph import SERDE, BlogState, Context, Topic, build_graph
from verba_loop.i18n import t
from verba_loop.llm import chat_model
from verba_loop.profile import AuthorProfile
from verba_loop.prompt_loader import load_prompt

EVALS_DIR = Path(__file__).parent


class EvalCase(BaseModel):
    id: str
    topic: Topic
    extra_notes: str | None


class RuleVerdict(BaseModel):
    rule: str = Field(description=t("schema.verdict.rule"))
    satisfied: bool = Field(description=t("schema.verdict.satisfied"))
    evidence: str = Field(description=t("schema.verdict.evidence"))


class StyleVerdict(BaseModel):
    verdicts: list[RuleVerdict]

    @property
    def pass_rate(self) -> float:
        return sum(v.satisfied for v in self.verdicts) / len(self.verdicts)


@dataclass(frozen=True)
class EvalRun:
    state: BlogState
    verdict: StyleVerdict


CASES = [EvalCase.model_validate(case) for case in yaml.safe_load((EVALS_DIR / "cases.yaml").read_text(encoding="utf-8"))]


def judge_style(profile: AuthorProfile, draft: str) -> StyleVerdict:
    spec = load_prompt("judge")
    verdict = chat_model(spec, StyleVerdict).invoke(spec.render(profile=profile, draft=draft))
    assert isinstance(verdict, StyleVerdict)
    return verdict


def report_scores(thread_id: str, run: EvalRun, metadata: dict[str, object]) -> None:
    client = get_client()
    failed = [f"{v.rule}: {v.evidence}" for v in run.verdict.verdicts if not v.satisfied]
    client.create_score(
        name="style_pass_rate",
        value=run.verdict.pass_rate,
        session_id=thread_id,
        comment="\n".join(failed),
        metadata=metadata,
    )
    client.create_score(name="edit_rounds", value=run.state["revision"], session_id=thread_id, metadata=metadata)


@pytest.fixture(scope="session")
def profile() -> AuthorProfile:
    return AuthorProfile.model_validate_json((EVALS_DIR / "profile.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module", params=CASES, ids=lambda case: case.id)
def eval_run(request: pytest.FixtureRequest, profile: AuthorProfile) -> EvalRun:
    case: EvalCase = request.param
    versions = {"critic_version": load_prompt("critic").version, "writer_version": load_prompt("writer").version}
    url = os.environ["DATABASE_URL"]
    thread_id = f"eval-{case.id}-{uuid.uuid4()}"
    cfg = {
        "configurable": {"thread_id": thread_id},
        "callbacks": [CallbackHandler()],
        "metadata": {
            "langfuse_session_id": thread_id,
            "langfuse_tags": ["eval", f"critic-v{versions['critic_version']}", f"writer-v{versions['writer_version']}"],
        },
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
        state = graph.invoke(None, cfg, context=Context(conn=app_conn))
    run = EvalRun(state=state, verdict=judge_style(profile, state["draft"]))
    report_scores(thread_id, run, {"case_id": case.id, **versions})
    return run
