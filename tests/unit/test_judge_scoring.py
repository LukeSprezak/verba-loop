import pytest

from tests.evals.judge import (
    PlantedViolation,
    RuleViolations,
    SensitivityCase,
    StyleVerdict,
    Violation,
    measure_recall,
    score_verdict,
)

DRAFT = "Pierwsze zdanie testu.\nDrugie   zdanie z  odstępami."
RULES = ["r0", "r1"]


def verdict(*quotes_per_rule: list[str]) -> StyleVerdict:
    return StyleVerdict(
        rules=[
            RuleViolations(rule=f"r{i}", violations=[Violation(quote=q, explanation="e") for q in quotes])
            for i, quotes in enumerate(quotes_per_rule)
        ]
    )


def test_counts_only_verified_quotes() -> None:
    score = score_verdict(verdict(["Pierwsze zdanie", "wymyślony cytat", ""], []), DRAFT)
    assert score.per_rule == {"r0": 1, "r1": 0}
    assert score.unverified_quotes == 2


def test_quote_matching_ignores_whitespace_differences() -> None:
    score = score_verdict(verdict(["Drugie zdanie z odstępami.", "testu.\n\nDrugie"]), DRAFT)
    assert score.per_rule == {"r0": 2}
    assert score.unverified_quotes == 0


def test_violations_normalized_per_1k_words() -> None:
    score = score_verdict(verdict(["słowo", "słowo"]), "słowo " * 500)
    assert score.violations_per_1k == pytest.approx(4.0)


def recall_case(*planted: tuple[int, str]) -> SensitivityCase:
    return SensitivityCase(draft=DRAFT, planted=[PlantedViolation(rule=rule, quote=quote) for rule, quote in planted])


def test_planted_found_when_quotes_overlap() -> None:
    case = recall_case((0, "Drugie zdanie z odstępami."), (1, "Pierwsze zdanie"))
    recall = measure_recall(case, verdict(["zdanie z  odstępami"], ["Pierwsze zdanie testu."]), RULES)
    assert recall.per_rule == {"r0": (1, 1), "r1": (1, 1)}
    assert recall.value == 1.0


def test_report_under_wrong_rule_is_a_miss() -> None:
    recall = measure_recall(recall_case((0, "Pierwsze zdanie testu.")), verdict([], ["Pierwsze zdanie testu."]), RULES)
    assert recall.per_rule == {"r0": (0, 1), "r1": (0, 0)}
    assert recall.unplanted == 1


def test_unplanted_counts_only_verified_unmatched_reports() -> None:
    case = recall_case((0, "Pierwsze zdanie testu."))
    recall = measure_recall(case, verdict(["Pierwsze zdanie testu.", "Drugie", "wymyślony cytat"], []), RULES)
    assert recall.unplanted == 1
