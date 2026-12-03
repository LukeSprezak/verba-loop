import pytest
from pydantic import BaseModel, Field

from verba_loop.graph import BlogState, find_banned_phrases
from verba_loop.i18n import t
from verba_loop.llm import chat_model
from verba_loop.profile import AuthorProfile
from verba_loop.prompt_loader import load_prompt

MIN_RULE_PASS_RATE = 0.8
MIN_WORDS, MAX_WORDS = 800, 1_500

pytestmark = pytest.mark.eval


class RuleVerdict(BaseModel):
    rule: str = Field(description=t("schema.verdict.rule"))
    satisfied: bool = Field(description=t("schema.verdict.satisfied"))
    evidence: str = Field(description=t("schema.verdict.evidence"))


class StyleVerdict(BaseModel):
    verdicts: list[RuleVerdict]


def judge_style(profile: AuthorProfile, draft: str) -> StyleVerdict:
    spec = load_prompt("judge")
    verdict = chat_model(spec, StyleVerdict).invoke(spec.render(profile=profile, draft=draft))
    assert isinstance(verdict, StyleVerdict)
    return verdict


def test_no_banned_phrases(final_state: BlogState) -> None:
    assert find_banned_phrases(final_state["draft"], final_state["profile"].banned_phrases) == []


def test_outline_followed(final_state: BlogState) -> None:
    missing = [h2 for h2 in final_state["topic"].outline if f"## {h2}" not in final_state["draft"]]
    assert missing == []


def test_length_within_bounds(final_state: BlogState) -> None:
    assert MIN_WORDS <= len(final_state["draft"].split()) <= MAX_WORDS


def test_style_rules_followed(final_state: BlogState) -> None:
    profile = final_state["profile"]
    verdicts = judge_style(profile, final_state["draft"]).verdicts
    assert len(verdicts) == len(profile.style_rules), [v.rule for v in verdicts]
    failed = [v for v in verdicts if not v.satisfied]
    assert 1 - len(failed) / len(verdicts) >= MIN_RULE_PASS_RATE, failed
