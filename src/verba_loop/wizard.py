"""Style wizard: questions with predefined answers mapped to an author style."""

from pathlib import Path
from typing import Literal

import yaml
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel, ConfigDict, Field

from verba_loop.i18n import LOCALE, t
from verba_loop.llm import chat_model
from verba_loop.profile import Answer, StyleAnalysis
from verba_loop.prompt_loader import load_prompt

WIZARD_PATH = Path(__file__).resolve().parents[2] / "locales" / "wizard" / f"{LOCALE}.yaml"


class WizardOption(BaseModel):
    """One answer option and the tone, rules and banned phrases it contributes."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    label: str
    tone: str | None = None
    rules: list[str] = []
    banned: list[str] = []


class WizardQuestion(BaseModel):
    """One question; `custom_target` says where a free-text answer goes."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    text: str
    multi: bool = False
    custom_target: Literal["tone", "rules", "banned"] = "rules"
    options: list[WizardOption]


class Wizard(BaseModel):
    """All wizard questions in the order they are asked."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    questions: list[WizardQuestion]


class Excerpts(BaseModel):
    """Structured output of the excerpts prompt."""

    paragraphs: list[str] = Field(min_length=2, max_length=2, description=t("schema.excerpts.paragraphs"))


def load_wizard() -> Wizard:
    """Load the wizard definition for the current locale."""
    return Wizard.model_validate(yaml.safe_load(WIZARD_PATH.read_text(encoding="utf-8")))


def compose_style(wizard: Wizard, answers: dict[str, Answer]) -> StyleAnalysis:
    """Merge the chosen options and free-text answers into a style, without duplicate rules or phrases.

    Args:
        wizard: Questions and their options.
        answers: Answer for every question, keyed by question id.
    """
    tone: list[str] = []
    rules: list[str] = []
    banned: list[str] = []
    for question in wizard.questions:
        answer = answers[question.id]
        options = {option.id: option for option in question.options}
        for option in (options[option_id] for option_id in answer.option_ids):
            tone += [option.tone] if option.tone else []
            rules += option.rules
            banned += option.banned
        if answer.custom:
            match question.custom_target:
                case "tone":
                    tone.append(answer.custom)
                case "rules":
                    rules.append(answer.custom)
                case "banned":
                    # Empty phrase would match every draft and block approval forever.
                    banned += [phrase.strip() for phrase in answer.custom.split(",") if phrase.strip()]
    return StyleAnalysis(
        tone_of_voice=" ".join(tone),
        style_rules=list(dict.fromkeys(rules)),
        banned_phrases=list(dict.fromkeys(banned)),
    )


def write_excerpts(style: StyleAnalysis, config: RunnableConfig) -> list[str]:
    """Ask the model for two paragraphs that follow every rule of `style`."""
    spec = load_prompt("excerpts")
    result = chat_model(spec, Excerpts).invoke(spec.render(style=style), config)
    assert isinstance(result, Excerpts)
    return result.paragraphs
