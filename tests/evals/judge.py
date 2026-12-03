from dataclasses import dataclass

from langchain_core.runnables import RunnableConfig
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


class PlantedViolation(BaseModel):
    rule: int
    quote: str


class SensitivityCase(BaseModel):
    draft: str
    planted: list[PlantedViolation]


@dataclass(frozen=True)
class Recall:
    per_rule: dict[str, tuple[int, int]]
    unplanted: int

    @property
    def value(self) -> float:
        return sum(found for found, _ in self.per_rule.values()) / sum(planted for _, planted in self.per_rule.values())


def judge_style(profile: AuthorProfile, draft: str, config: RunnableConfig) -> StyleVerdict:
    spec = load_prompt("judge")
    verdict = chat_model(spec, StyleVerdict).invoke(spec.render(profile=profile, draft=draft), config)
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


def measure_recall(case: SensitivityCase, verdict: StyleVerdict, rules: list[str]) -> Recall:
    text = _normalize(case.draft)
    reported = [[v.quote for v in r.violations if _is_verified(v.quote, text)] for r in verdict.rules]
    planted = [[p.quote for p in case.planted if p.rule == i] for i in range(len(rules))]
    return Recall(
        per_rule={
            rule: (sum(any(_overlaps(p, q) for q in reported[i]) for p in planted[i]), len(planted[i]))
            for i, rule in enumerate(rules)
        },
        unplanted=sum(not any(_overlaps(p, q) for p in planted[i]) for i in range(len(rules)) for q in reported[i]),
    )


def _overlaps(a: str, b: str) -> bool:
    a, b = _normalize(a), _normalize(b)
    return bool(a and b) and (a in b or b in a)


def _is_verified(quote: str, text: str) -> bool:
    quote = _normalize(quote)
    return bool(quote) and quote in text


def _normalize(text: str) -> str:
    return " ".join(text.split())
