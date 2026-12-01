import argparse
import os
import uuid

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.types import Command
from psycopg.rows import dict_row

from verba_loop.graph import SERDE, Topic, TopicChoice, build_graph
from verba_loop.i18n import t
from verba_loop.profile import load_profile


def ask_choice(proposals: list[Topic]) -> TopicChoice:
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
    parser = argparse.ArgumentParser()
    parser.add_argument("--hint")
    parser.add_argument("--thread")
    args = parser.parse_args()

    url = os.environ["DATABASE_URL"]
    with psycopg.connect(url, autocommit=True, row_factory=dict_row) as conn:
        saver = PostgresSaver(conn, serde=SERDE)
        saver.setup()
        graph = build_graph(saver)
        cfg = {"configurable": {"thread_id": args.thread or str(uuid.uuid4())}}

        if args.thread:
            interrupts = graph.get_state(cfg).interrupts
            if not interrupts:
                parser.error(t("cli.thread_not_waiting", thread_id=args.thread))
            proposals = interrupts[0].value
        else:
            print(t("cli.thread", thread_id=cfg["configurable"]["thread_id"]))
            with psycopg.connect(url) as profile_conn:
                profile = load_profile(profile_conn)
            proposals = graph.invoke({"profile": profile, "hint": args.hint}, cfg)["__interrupt__"][0].value

        out = graph.invoke(Command(resume=ask_choice(proposals).model_dump()), cfg)
    print(out["draft"])


if __name__ == "__main__":
    main()
