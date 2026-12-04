"""Interactive style wizard that saves a declared author profile."""

import os
import sys

import psycopg
from langfuse.langchain import CallbackHandler

from verba_loop.i18n import t
from verba_loop.llm import FallbackMonitor
from verba_loop.profile import Answer, AuthorProfile, load_answers, save_profile
from verba_loop.wizard import WizardQuestion, compose_style, load_wizard, write_excerpts


def ask(question: WizardQuestion, previous: Answer | None) -> Answer:
    """Ask one question until the input is valid; Enter keeps the previous answer."""
    print(t("wizard.question", text=question.text))
    for number, option in enumerate(question.options, 1):
        print(t("wizard.option", number=number, label=option.label))
    other = len(question.options) + 1
    print(t("wizard.option", number=other, label=t("wizard.other")))
    if previous:
        labels = {option.id: option.label for option in question.options}
        choice = ", ".join([labels[option_id] for option_id in previous.option_ids] + [previous.custom or ""])
        print(t("wizard.previous", choice=choice.strip(", ")))
    while True:
        raw = input(t("wizard.choose_many" if question.multi else "wizard.choose_one")).strip()
        if not raw and previous:
            return previous
        if question.multi and (raw == "0" or not raw):
            return Answer(option_ids=[])
        numbers = [part.strip() for part in raw.split(",")]
        if (question.multi or len(numbers) == 1) and all(n.isdigit() and 1 <= int(n) <= other for n in numbers):
            break
        print(t("cli.invalid_number"))
    picked = [int(n) for n in numbers]
    custom = input(t("wizard.custom")).strip() if other in picked else ""
    return Answer(option_ids=[question.options[n - 1].id for n in picked if n != other], custom=custom or None)


def main() -> None:
    """Ask all questions, preview the profile with excerpts and save it after confirmation."""
    wizard = load_wizard()
    url = os.environ["DATABASE_URL"]
    with psycopg.connect(url) as conn:
        previous = load_answers(conn) or {}
    answers = {question.id: ask(question, previous.get(question.id)) for question in wizard.questions}
    style = compose_style(wizard, answers)
    monitor = FallbackMonitor()
    excerpts = write_excerpts(
        style, {"callbacks": [CallbackHandler(), monitor], "metadata": {"langfuse_tags": ["profile"]}}
    )
    profile = AuthorProfile(**style.model_dump(), sample_excerpts=excerpts)
    print(profile.model_dump_json(indent=2))
    for event in monitor.events:
        print(
            t("cli.fallback_used", prompt=event.prompt, version=event.prompt_version, cause=event.cause),
            file=sys.stderr,
        )
    if input(t("wizard.confirm")).strip().lower() != t("wizard.yes"):
        return
    with psycopg.connect(url) as conn:
        save_profile(conn, profile, answers)
    print(t("wizard.saved"))


if __name__ == "__main__":
    main()
