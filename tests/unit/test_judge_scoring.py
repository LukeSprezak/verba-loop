import pytest

from tests.evals.judge import RuleViolations, StyleVerdict, Violation, score_verdict

DRAFT = "Pierwsze zdanie testu.\nDrugie   zdanie z  odstępami."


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
