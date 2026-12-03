from dataclasses import dataclass

from pydantic import BaseModel, Field

from verba_loop.i18n import t
from verba_loop.llm import chat_model
from verba_loop.profile import AuthorProfile
from verba_loop.prompt_loader import load_prompt


class Violation(BaseModel):
    quote: str = Field(description=t("schema.violation.quote"))
    explanation: str = Field(description=t("schema.violation.explanation"))


class RuleViolations(BaseModel):
    rule: str = Field(description=t("schema.rule_violations.rule"))
    violations: list[Violation] = Field(description=t("schema.rule_violations.violations"))


class StyleVerdict(BaseModel):
    rules: list[RuleViolations]


@dataclass(frozen=True)
class StyleScore:
    violations_per_1k: float
    unverified_quotes: int
    per_rule: dict[str, int]


def judge_style(profile: AuthorProfile, draft: str) -> StyleVerdict:
    spec = load_prompt("judge")
    verdict = chat_model(spec, StyleVerdict).invoke(spec.render(profile=profile, draft=draft))
    assert isinstance(verdict, StyleVerdict)
    return verdict


def score_verdict(verdict: StyleVerdict, draft: str) -> StyleScore:
    text = _normalize(draft)
    per_rule = {r.rule: sum(_is_verified(v.quote, text) for v in r.violations) for r in verdict.rules}
    verified = sum(per_rule.values())
    total = sum(len(r.violations) for r in verdict.rules)
    return StyleScore(
        violations_per_1k=verified / len(draft.split()) * 1000,
        unverified_quotes=total - verified,
        per_rule=per_rule,
    )


def _is_verified(quote: str, text: str) -> bool:
    quote = _normalize(quote)
    return bool(quote) and quote in text


def _normalize(text: str) -> str:
    return " ".join(text.split())
