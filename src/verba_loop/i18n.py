"""User-facing texts loaded from the locale catalog."""

from pathlib import Path

import yaml

LOCALE = "pl"
_CATALOG: dict[str, str] = yaml.safe_load(
    (Path(__file__).resolve().parents[2] / "locales" / f"{LOCALE}.yaml").read_text(encoding="utf-8")
)


def t(key: str, **variables: object) -> str:
    """Return the catalog text for `key` with `variables` substituted.

    Raises:
        KeyError: The key is not in the catalog or a placeholder has no variable.
    """
    return _CATALOG[key].format(**variables)
