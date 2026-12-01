from pathlib import Path

import yaml

LOCALE = "pl"
_CATALOG: dict[str, str] = yaml.safe_load(
    (Path(__file__).resolve().parents[2] / "locales" / f"{LOCALE}.yaml").read_text(encoding="utf-8")
)


def t(key: str, **variables: object) -> str:
    return _CATALOG[key].format(**variables)
