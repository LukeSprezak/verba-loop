import os

import psycopg
from langfuse.langchain import CallbackHandler

from verba_loop.profile import build_profile, save_profile


def main() -> None:
    profile = build_profile({"callbacks": [CallbackHandler()], "metadata": {"langfuse_tags": ["profile"]}})
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        save_profile(conn, profile, None)
    print(profile.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
