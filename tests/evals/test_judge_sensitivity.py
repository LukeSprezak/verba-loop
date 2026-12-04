import uuid
from pathlib import Path

import pytest
import yaml
from langchain_core.runnables import RunnableConfig
from langfuse import get_client
from langfuse.langchain import CallbackHandler

from tests.evals.judge import SensitivityCase, judge_style, measure_recall
from verba_loop.profile import AuthorProfile
from verba_loop.prompt_loader import load_prompt

MIN_JUDGE_RECALL = 0.7

pytestmark = pytest.mark.eval


def test_judge_finds_planted_violations(profile: AuthorProfile) -> None:
    case = SensitivityCase.model_validate(
        yaml.safe_load((Path(__file__).parent / "sensitivity.yaml").read_text(encoding="utf-8"))
    )
    judge_version = load_prompt("judge").version
    session_id = f"judge-sensitivity-{uuid.uuid4()}"
    cfg: RunnableConfig = {
        "callbacks": [CallbackHandler()],
        "metadata": {"langfuse_session_id": session_id, "langfuse_tags": ["eval", f"judge-v{judge_version}"]},
    }
    verdict = judge_style(profile, case.draft, cfg)
    assert len(verdict.rules) == len(profile.style_rules), [r.rule for r in verdict.rules]
    recall = measure_recall(case, verdict, profile.style_rules)
    get_client().create_score(
        name="judge_recall",
        value=recall.value,
        session_id=session_id,
        comment="\n".join(
            [f"{found}/{planted} {rule}" for rule, (found, planted) in recall.per_rule.items()]
            + [f"unplanted: {recall.unplanted}"]
        ),
        metadata={"judge_version": judge_version},
    )
    assert recall.value >= MIN_JUDGE_RECALL, recall.per_rule
