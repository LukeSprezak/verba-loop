"""Write a blog post: propose topics, let the user choose one and run the review loop."""

import argparse
import os
import sys
import uuid

import psycopg
from langfuse.langchain import CallbackHandler
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from psycopg.rows import dict_row

from verba_loop.graph import SERDE, BlogInput, Context, Topic, TopicChoice, build_graph
from verba_loop.i18n import t
from verba_loop.llm import FallbackMonitor
from verba_loop.profile import load_profile
from verba_loop.threads import register_thread


def ask_choice(proposals: list[Topic]) -> TopicChoice:
    """Show the proposals and read the chosen number and optional notes."""
    for number, topic in enumerate(proposals, 1):
        print(t("cli.topic", number=number, title=topic.title, angle=topic.angle))
        for h2 in topic.outline:
            print(t("cli.outline_item", heading=h2))
    while True:
        raw = input(t("cli.choose_topic", count=len(proposals))).strip()
        if raw.isdigit() and 1 <= int(raw) <= len(proposals):
            break
        print(t("cli.invalid_number"))
    notes = input(t("cli.extra_notes")).strip()
    return TopicChoice(index=int(raw) - 1, extra_notes=notes or None)


def main() -> None:
    """Start a new thread, or resume one waiting for a topic with --thread, and print the final draft."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--hint")
    parser.add_argument("--thread")
    args = parser.parse_args()

    url = os.environ["DATABASE_URL"]
    with (
        psycopg.connect(url, autocommit=True, row_factory=dict_row) as saver_conn,
        psycopg.connect(url, autocommit=True) as app_conn,
    ):
        saver = PostgresSaver(saver_conn, serde=SERDE)
        saver.setup()
        graph = build_graph(saver)
        thread_id = args.thread or str(uuid.uuid4())
        monitor = FallbackMonitor()
        cfg: RunnableConfig = {
            "configurable": {"thread_id": thread_id},
            "callbacks": [CallbackHandler(), monitor],
            "metadata": {"langfuse_session_id": thread_id},
        }
        context = Context(conn=app_conn)

        if args.thread:
            interrupts = graph.get_state(cfg).interrupts
            if not interrupts:
                parser.error(t("cli.thread_not_waiting", thread_id=args.thread))
            proposals = interrupts[0].value
        else:
            print(t("cli.thread", thread_id=thread_id))
            register_thread(app_conn, thread_id, "cli", args.hint)
            profile = load_profile(app_conn)
            start: BlogInput = {"profile": profile, "hint": args.hint}
            first_run = graph.invoke(start, cfg, context=context)
            proposals = first_run["__interrupt__"][0].value

        out = graph.invoke(Command(resume=ask_choice(proposals).model_dump()), cfg, context=context)
    print(out["draft"])
    for event in monitor.events:
        print(
            t("cli.fallback_used", prompt=event.prompt, version=event.prompt_version, cause=event.cause),
            file=sys.stderr,
        )


if __name__ == "__main__":
    main()
