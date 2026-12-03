import pytest

from verba_loop.profile import _pick_excerpts


@pytest.mark.parametrize(
    ("sample", "expected"),
    [
        ("# Tytuł\n\nPierwszy akapit.\nDruga linia.\n\nDrugi akapit.", "Pierwszy akapit.\nDruga linia."),
        ("Bez nagłówka.\n\nDalej.", "Bez nagłówka."),
        ("## Nagłówek\n\n\n\nPo pustych liniach.", "Po pustych liniach."),
    ],
)
def test_pick_excerpts(sample: str, expected: str) -> None:
    assert _pick_excerpts([sample]) == [expected]
