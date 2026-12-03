from typing import cast

import pytest
from langgraph.graph import END

from verba_loop.graph import (
    APPROVAL_THRESHOLD,
    BlogState,
    CritiqueResult,
    Issue,
    find_banned_phrases,
    route_after_review,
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
    ("score", "issues", "banned_hits", "revision", "expected"),
    [
        (9, 1, [], 0, END),
        (3, 0, [], 0, END),
        (3, 0, ["x"], 0, "edit"),
        (9, 0, ["x"], 0, "edit"),
        (3, 1, [], 0, "edit"),
        (3, 1, ["x"], 3, END),
    ],
)
def test_route_after_review(score: int, issues: int, banned_hits: list[str], revision: int, expected: str) -> None:
    critique = CritiqueResult(score=score, issues=[Issue(quote="q", problem="p", suggestion="s")] * issues)
    state = cast(BlogState, {"critique": critique, "banned_hits": banned_hits, "revision": revision})
    assert route_after_review(state) == expected


@pytest.mark.parametrize(("score", "approved"), [(APPROVAL_THRESHOLD - 1, False), (APPROVAL_THRESHOLD, True)])
def test_critique_approved_at_threshold(score: int, approved: bool) -> None:
    assert CritiqueResult(score=score, issues=[]).approved is approved
