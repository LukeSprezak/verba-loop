"""Build the author profile from the samples in data/samples and save it."""

import os
import sys

import psycopg
from langfuse.langchain import CallbackHandler

from verba_loop.i18n import t
from verba_loop.llm import FallbackMonitor
from verba_loop.profile import build_profile, save_profile


def main() -> None:
    """Analyse the samples, save the profile and warn about fallback answers."""
    monitor = FallbackMonitor()
    profile = build_profile({"callbacks": [CallbackHandler(), monitor], "metadata": {"langfuse_tags": ["profile"]}})
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        save_profile(conn, profile, None)
    print(profile.model_dump_json(indent=2))
    for event in monitor.events:
        print(
            t("cli.fallback_used", prompt=event.prompt, version=event.prompt_version, cause=event.cause),
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
