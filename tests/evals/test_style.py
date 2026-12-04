import pytest

from tests.evals.conftest import EvalRun
from verba_loop.graph import MAX_WORDS, MIN_WORDS, find_banned_phrases, h2_headings

MAX_VIOLATIONS_PER_1K = 5.0

pytestmark = pytest.mark.eval


def test_no_banned_phrases(eval_run: EvalRun) -> None:
    assert find_banned_phrases(eval_run.state["draft"], eval_run.state["profile"].banned_phrases) == []


def test_outline_followed(eval_run: EvalRun) -> None:
    assert h2_headings(eval_run.state["draft"]) == eval_run.state["topic"].outline


def test_length_within_bounds(eval_run: EvalRun) -> None:
    assert MIN_WORDS <= len(eval_run.state["draft"].split()) <= MAX_WORDS


def test_style_violations_within_limit(eval_run: EvalRun) -> None:
    rules = eval_run.verdict.rules
    assert len(rules) == len(eval_run.state["profile"].style_rules), [r.rule for r in rules]
    assert eval_run.score.violations_per_1k <= MAX_VIOLATIONS_PER_1K, eval_run.score.per_rule


def test_primary_model_answered(eval_run: EvalRun) -> None:
    assert eval_run.fallbacks == []


def test_no_fact_errors(eval_run: EvalRun) -> None:
    assert eval_run.state["fact_hits"] == []
