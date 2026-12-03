import pytest

from tests.evals.conftest import EvalRun
from verba_loop.graph import find_banned_phrases

MIN_RULE_PASS_RATE = 0.8
MIN_WORDS, MAX_WORDS = 800, 1_500

pytestmark = pytest.mark.eval


def test_no_banned_phrases(eval_run: EvalRun) -> None:
    assert find_banned_phrases(eval_run.state["draft"], eval_run.state["profile"].banned_phrases) == []


def test_outline_followed(eval_run: EvalRun) -> None:
    missing = [h2 for h2 in eval_run.state["topic"].outline if f"## {h2}" not in eval_run.state["draft"]]
    assert missing == []


def test_length_within_bounds(eval_run: EvalRun) -> None:
    assert MIN_WORDS <= len(eval_run.state["draft"].split()) <= MAX_WORDS


def test_style_rules_followed(eval_run: EvalRun) -> None:
    verdicts = eval_run.verdict.verdicts
    assert len(verdicts) == len(eval_run.state["profile"].style_rules), [v.rule for v in verdicts]
    failed = [v for v in verdicts if not v.satisfied]
    assert eval_run.verdict.pass_rate >= MIN_RULE_PASS_RATE, failed
