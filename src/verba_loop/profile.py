from pathlib import Path

import psycopg
from pydantic import BaseModel, ConfigDict, Field

from verba_loop.llm import chat_model
from verba_loop.prompt_loader import load_prompt

SAMPLES_DIR = Path(__file__).resolve().parents[2] / "data" / "samples"


class StyleAnalysis(BaseModel):
    tone_of_voice: str = Field(
        description="Ton i rejestr autora w 1-2 zdaniach, np. 'bezpośredni, lekko ironiczny, techniczny bez żargonu marketingowego'."
    )
    style_rules: list[str] = Field(
        description=(
            "Konkretne, sprawdzalne zasady stylu widoczne w próbkach: długość zdań, budowa akapitów, "
            "użycie przykładów i kodu, sposób zwracania się do czytelnika. Każda zasada to jedno zdanie w trybie rozkazującym."
        )
    )
    banned_phrases: list[str] = Field(
        description="Frazy i konstrukcje typowe dla generycznych tekstów blogowych i korpomowy, których autor wyraźnie unika."
    )


class AuthorProfile(StyleAnalysis):
    model_config = ConfigDict(frozen=True)

    sample_excerpts: list[str]


def build_profile() -> AuthorProfile:
    samples = [path.read_text(encoding="utf-8") for path in sorted(SAMPLES_DIR.glob("*.md"))]
    if not samples:
        raise FileNotFoundError(f"Brak próbek *.md w {SAMPLES_DIR}")
    spec = load_prompt("profiler")
    analysis = chat_model(spec).with_structured_output(StyleAnalysis).invoke(spec.render(samples=samples))
    assert isinstance(analysis, StyleAnalysis)
    return AuthorProfile(**analysis.model_dump(), sample_excerpts=_pick_excerpts(samples))


def save_profile(conn: psycopg.Connection, profile: AuthorProfile) -> None:
    conn.execute("INSERT INTO author_profiles (data) VALUES (%s::jsonb)", (profile.model_dump_json(),))


def load_profile(conn: psycopg.Connection) -> AuthorProfile:
    row = conn.execute("SELECT data FROM author_profiles ORDER BY id DESC LIMIT 1").fetchone()
    if row is None:
        raise LookupError("Brak profilu w bazie, uruchom scripts/build_profile.py")
    return AuthorProfile.model_validate(row[0])


def _pick_excerpts(samples: list[str]) -> list[str]:
    return [
        next(p.strip() for p in sample.split("\n\n") if p.strip() and not p.lstrip().startswith("#"))
        for sample in samples
    ]
