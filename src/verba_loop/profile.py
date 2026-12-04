"""Author style profile: building it from samples and storing it in the database."""

from pathlib import Path

import psycopg
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from verba_loop.i18n import t
from verba_loop.llm import chat_model
from verba_loop.prompt_loader import load_prompt

SAMPLES_DIR = Path(__file__).resolve().parents[2] / "data" / "samples"


class StyleAnalysis(BaseModel):
    """Tone, rules and banned phrases describing how the author writes."""

    tone_of_voice: str = Field(description=t("schema.style.tone_of_voice"))
    style_rules: list[str] = Field(description=t("schema.style.style_rules"))
    banned_phrases: list[str] = Field(description=t("schema.style.banned_phrases"))


class AuthorProfile(StyleAnalysis):
    """Style analysis plus excerpts that show the style in practice."""

    model_config = ConfigDict(frozen=True)

    sample_excerpts: list[str]


class Answer(BaseModel):
    """Answer to one style wizard question: chosen option ids and optional free text."""

    model_config = ConfigDict(frozen=True)

    option_ids: list[str]
    custom: str | None = None


_ANSWERS = TypeAdapter(dict[str, Answer])


def build_profile(config: RunnableConfig) -> AuthorProfile:
    """Analyse the author's samples from `data/samples/*.md` with the profiler prompt.

    Raises:
        FileNotFoundError: There are no samples.
    """
    samples = [path.read_text(encoding="utf-8") for path in sorted(SAMPLES_DIR.glob("*.md"))]
    if not samples:
        raise FileNotFoundError(f"No *.md samples in {SAMPLES_DIR}")
    spec = load_prompt("profiler")
    analysis = chat_model(spec, StyleAnalysis).invoke(spec.render(samples=samples), config)
    assert isinstance(analysis, StyleAnalysis)
    return AuthorProfile(**analysis.model_dump(), sample_excerpts=_pick_excerpts(samples))


def save_profile(conn: psycopg.Connection, profile: AuthorProfile, answers: dict[str, Answer] | None) -> None:
    """Store a new profile version; `answers` are the wizard answers it came from, if any."""
    conn.execute(
        "INSERT INTO author_profiles (data, answers) VALUES (%s::jsonb, %s::jsonb)",
        (profile.model_dump_json(), None if answers is None else _ANSWERS.dump_json(answers).decode()),
    )


def load_profile(conn: psycopg.Connection) -> AuthorProfile:
    """Return the latest profile.

    Raises:
        LookupError: No profile has been saved yet.
    """
    row = conn.execute("SELECT data FROM author_profiles ORDER BY id DESC LIMIT 1").fetchone()
    if row is None:
        raise LookupError("No author profile in database, run scripts/build_profile.py")
    return AuthorProfile.model_validate(row[0])


def load_answers(conn: psycopg.Connection) -> dict[str, Answer] | None:
    """Return the latest wizard answers, or None when no profile came from the wizard."""
    row = conn.execute(
        "SELECT answers FROM author_profiles WHERE answers IS NOT NULL ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return None if row is None else _ANSWERS.validate_python(row[0])


def _pick_excerpts(samples: list[str]) -> list[str]:
    return [
        next(p.strip() for p in sample.split("\n\n") if p.strip() and not p.lstrip().startswith("#"))
        for sample in samples
    ]
