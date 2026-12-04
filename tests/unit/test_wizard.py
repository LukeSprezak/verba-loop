import pytest

from verba_loop.profile import Answer
from verba_loop.wizard import compose_style, load_wizard

INTERVIEW = {
    "audience": Answer(option_ids=["senior"]),
    "tone": Answer(option_ids=["neutral"]),
    "address": Answer(option_ids=["first_person"]),
    "code": Answer(option_ids=["balanced"]),
    "anglicisms": Answer(option_ids=["pl_en_once"]),
    "length": Answer(option_ids=["short"]),
    "ending": Answer(option_ids=["summary"]),
    "banned": Answer(option_ids=["corpo", "hype", "trivializing", "clickbait"]),
}


def test_wizard_catalog_loads() -> None:
    wizard = load_wizard()
    assert len({q.id for q in wizard.questions}) == len(wizard.questions)
    for question in wizard.questions:
        assert len({o.id for o in question.options}) == len(question.options), question.id


def test_interview_answers_compose_declared_style() -> None:
    style = compose_style(load_wizard(), INTERVIEW)
    assert style.tone_of_voice.startswith("Rzeczowy i neutralny")
    assert style.tone_of_voice.endswith("a nie budowaniu narracji.")
    assert len(style.style_rules) == 8
    assert any(rule.startswith("Nie wymyślaj zdarzeń") for rule in style.style_rules)
    assert len(style.banned_phrases) == 23


def test_unknown_option_raises() -> None:
    with pytest.raises(KeyError):
        compose_style(load_wizard(), {**INTERVIEW, "tone": Answer(option_ids=["sarcastic"])})


def test_custom_answers_go_to_their_target() -> None:
    style = compose_style(
        load_wizard(),
        {
            **INTERVIEW,
            "tone": Answer(option_ids=[], custom="Chłodny."),
            "ending": Answer(option_ids=[], custom="Zakończ cytatem."),
            "banned": Answer(option_ids=["trivializing"], custom="szybki strzał, , po prostu"),
        },
    )
    assert style.tone_of_voice.startswith("Chłodny.")
    assert style.style_rules[-1] == "Zakończ cytatem."
    assert style.banned_phrases == ["po prostu", "banalnie", "oczywiście", "szybki strzał"]


def test_shared_rule_from_two_options_appears_once() -> None:
    style = compose_style(load_wizard(), {**INTERVIEW, "tone": Answer(option_ids=["personal"])})
    assert sum(rule.startswith("Nie wymyślaj zdarzeń") for rule in style.style_rules) == 1
