from typing import cast

import pytest
from langgraph.graph import END

from verba_loop.graph import (
    APPROVAL_THRESHOLD,
    BlogState,
    CritiqueResult,
    MAX_WORDS,
    MIN_WORDS,
    Issue,
    check_constraints,
    find_banned_phrases,
    is_accepted,
    route_after_review,
    split_issues,
)


@pytest.mark.parametrize(
    ("text", "phrases", "expected"),
    [
        ("To GAME Changer, serio.", ["game changer"], ["game changer"]),
        ("czasami tak", ["czas"], []),
        ("czas.", ["czas"], ["czas"]),
        ("Warto zauważyć, że", ["warto zauważyć"], ["warto zauważyć"]),
        ("zauważyćby", ["zauważyć"], []),
        ("Wow!!! serio", ["!!!"], ["!!!"]),
        ("Mega🚀 start", ["🚀"], ["🚀"]),
    ],
)
def test_find_banned_phrases(text: str, phrases: list[str], expected: list[str]) -> None:
    assert find_banned_phrases(text, phrases) == expected


@pytest.mark.parametrize(
    ("score", "issues", "banned_hits", "constraint_hits", "fact_hits", "revision", "expected"),
    [
        (9, 1, [], [], [], 0, END),
        (3, 0, [], [], [], 0, END),
        (3, 0, ["x"], [], [], 0, "edit"),
        (9, 0, ["x"], [], [], 0, "edit"),
        (9, 0, [], ["za krótki"], [], 0, "edit"),
        (9, 0, [], [], ["brak funkcji"], 0, "edit"),
        (3, 1, [], [], [], 0, "edit"),
        (3, 1, ["x"], [], [], 3, END),
        (9, 0, [], ["za krótki"], [], 3, END),
        (9, 0, [], [], ["brak funkcji"], 3, END),
    ],
)
def test_route_after_review(
    score: int,
    issues: int,
    banned_hits: list[str],
    constraint_hits: list[str],
    fact_hits: list[str],
    revision: int,
    expected: str,
) -> None:
    critique = CritiqueResult(score=score, issues=[Issue(quote="q", problem="p", suggestion="s")] * issues)
    state = cast(
        BlogState,
        {
            "critique": critique,
            "banned_hits": banned_hits,
            "constraint_hits": constraint_hits,
            "fact_hits": fact_hits,
            "revision": revision,
        },
    )
    assert route_after_review(state) == expected


@pytest.mark.parametrize(
    ("score", "issues", "fact_hits", "expected"),
    [
        (9, 1, [], True),
        (9, 0, ["brak funkcji"], False),
        (3, 0, [], True),
    ],
)
def test_is_accepted(score: int, issues: int, fact_hits: list[str], expected: bool) -> None:
    critique = CritiqueResult(score=score, issues=[Issue(quote="q", problem="p", suggestion="s")] * issues)
    state = cast(
        BlogState,
        {"critique": critique, "banned_hits": [], "constraint_hits": [], "fact_hits": fact_hits, "revision": 0},
    )
    assert is_accepted(state) is expected


@pytest.mark.parametrize(("score", "approved"), [(APPROVAL_THRESHOLD - 1, False), (APPROVAL_THRESHOLD, True)])
def test_critique_approved_at_threshold(score: int, approved: bool) -> None:
    assert CritiqueResult(score=score, issues=[]).approved is approved


def article(words: int, headings: list[str]) -> str:
    return "\n\n".join(f"## {h}" for h in headings) + "\n\n" + "słowo " * (words - 2 * len(headings))


@pytest.mark.parametrize(
    ("draft", "expected_hits"),
    [
        (article(MIN_WORDS, ["A", "B"]), []),
        (article(MAX_WORDS, ["A", "B"]), []),
        (article(MIN_WORDS - 1, ["A", "B"]), [f"{MIN_WORDS - 1} słów"]),
        (article(MAX_WORDS + 1, ["A", "B"]), [f"{MAX_WORDS + 1} słów"]),
        (article(MIN_WORDS, ["A"]), ["## B"]),
        (article(MIN_WORDS, ["A", "B", "C"]), ["## C"]),
        (article(MIN_WORDS, ["B", "A"]), ["A → B"]),
        (article(MIN_WORDS, ["A", "B"]) + "\n```python\n## komentarz\n```\n", []),
    ],
)
def test_check_constraints(draft: str, expected_hits: list[str]) -> None:
    hits = check_constraints(draft, ["A", "B"])
    assert len(hits) == len(expected_hits)
    for hit, fragment in zip(hits, expected_hits, strict=True):
        assert fragment in hit


@pytest.mark.parametrize(
    ("quote", "verified"),
    [
        ("Checkpointer zapisuje każdy krok.", True),
        ("Checkpointer  zapisuje\nkażdy krok.", True),
        ("Checkpointer nie istnieje.", False),
        ("", False),
    ],
)
def test_split_issues(quote: str, verified: bool) -> None:
    issue = Issue(quote=quote, problem="p", suggestion="s")
    expected = ([issue], []) if verified else ([], [issue])
    assert split_issues([issue], "Checkpointer zapisuje każdy krok. Potem wznawiasz wątek.") == expected
