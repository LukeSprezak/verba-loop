import re
from pathlib import Path

import pytest

from verba_loop.i18n import _CATALOG, t

ROOT = Path(__file__).resolve().parents[2]


def test_every_used_key_exists() -> None:
    used = {
        key
        for directory in (ROOT / "src", ROOT / "scripts", ROOT / "tests")
        for path in directory.rglob("*.py")
        for key in re.findall(r'\bt\("([\w.]+)"', path.read_text(encoding="utf-8"))
    }
    assert used, "regex found no t() calls, so the check would pass vacuously"
    assert used - _CATALOG.keys() == set()


def test_missing_format_variable_raises() -> None:
    with pytest.raises(KeyError):
        t("cli.choose_topic")
