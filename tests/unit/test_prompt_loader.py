from pathlib import Path

import pytest
from jinja2 import UndefinedError
from pydantic import ValidationError

from verba_loop import prompt_loader
from verba_loop.graph import MAX_WORDS, MIN_WORDS, TARGET_WORDS, CritiqueResult, Issue, Topic
from verba_loop.profile import AuthorProfile
from verba_loop.prompt_loader import PROMPTS_DIR, load_prompt


def assert_clean(text: str) -> None:
    assert "None" not in text
    assert "['" not in text
    assert "\n\n\n" not in text


@pytest.mark.parametrize("name", sorted(p.stem for p in PROMPTS_DIR.glob("*.yaml")))
def test_every_prompt_loads(name: str) -> None:
    spec = load_prompt(name)
    assert spec.name == name
    assert all(":" in model for model in [spec.model, *spec.fallbacks])


@pytest.mark.parametrize("name", sorted(p.stem for p in PROMPTS_DIR.glob("*.yaml")))
def test_anthropic_prompts_set_no_temperature(name: str) -> None:
    # Anthropic rejects non-default temperature on current models; the call fails and the fallback answers silently.
    spec = load_prompt(name)
    if any(model.startswith("anthropic:") for model in [spec.model, *spec.fallbacks]):
        assert spec.temperature is None


def test_render_missing_variable_raises() -> None:
    with pytest.raises(UndefinedError):
        load_prompt("smoke").render()


def test_unknown_yaml_key_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "typo.yaml").write_text(
        "version: 1\nmodel: anthropic:x\ntemperature: 0.1\ntemprature: 0.1\nsystem: s\nuser: u\n", encoding="utf-8"
    )
    monkeypatch.setattr(prompt_loader, "PROMPTS_DIR", tmp_path)
    with pytest.raises(ValidationError, match="temprature"):
        load_prompt("typo")


@pytest.mark.parametrize("extra_notes", [None, "dodaj przykład"])
def test_writer_render_is_clean(profile: AuthorProfile, topic: Topic, extra_notes: str | None) -> None:
    system, user = (
        m.content
        for m in load_prompt("writer").render(
            profile=profile,
            topic=topic,
            extra_notes=extra_notes,
            min_words=MIN_WORDS,
            max_words=MAX_WORDS,
            target_words=TARGET_WORDS,
            words_per_section=TARGET_WORDS // len(topic.outline),
        )
    )
    assert isinstance(system, str) and isinstance(user, str)
    assert_clean(system)
    assert_clean(user)
    for item in [profile.tone_of_voice, *profile.style_rules, *profile.banned_phrases, *profile.sample_excerpts]:
        assert item in system
    assert f"około {TARGET_WORDS} słów" in system
    assert f"około {TARGET_WORDS // len(topic.outline)} na każdą sekcję" in system
    for h2 in topic.outline:
        assert f"## {h2}\n" in user
    if extra_notes:
        assert extra_notes in user


def test_editor_render_lists_issues_and_hits(profile: AuthorProfile, topic: Topic) -> None:
    critique = CritiqueResult(
        score=3,
        issues=[
            Issue(quote="cytat A", problem="problem A", suggestion="sugestia A"),
            Issue(quote="cytat B", problem="problem B", suggestion="sugestia B"),
        ],
    )
    system, user = (
        m.content
        for m in load_prompt("editor").render(
            profile=profile,
            topic=topic,
            draft="szkic",
            critique=critique,
            banned_hits=["game changer"],
            constraint_hits=["Tekst ma 612 słów"],
            fact_hits=["Funkcja hashtext_extended nie istnieje"],
        )
    )
    assert isinstance(system, str) and isinstance(user, str)
    assert_clean(system)
    assert_clean(user)
    for issue in critique.issues:
        assert issue.quote in user and issue.problem in user and issue.suggestion in user
    assert "game changer" in user
    assert "Tekst ma 612 słów" in user
    assert "Funkcja hashtext_extended nie istnieje" in user
    for h2 in topic.outline:
        assert f"## {h2}" in system


@pytest.mark.parametrize("with_previous", [False, True])
def test_critic_render_previous_critique(profile: AuthorProfile, topic: Topic, with_previous: bool) -> None:
    previous = CritiqueResult(score=6, issues=[Issue(quote="stary cytat", problem="stary problem", suggestion="s")])
    system, user = (
        m.content
        for m in load_prompt("critic").render(
            profile=profile, topic=topic, draft="szkic", previous_critique=previous if with_previous else None
        )
    )
    assert isinstance(system, str) and isinstance(user, str)
    assert_clean(system)
    assert_clean(user)
    for h2 in topic.outline:
        assert f"## {h2}" in system
    assert ("stary cytat" in user and "stary problem" in user) is with_previous
