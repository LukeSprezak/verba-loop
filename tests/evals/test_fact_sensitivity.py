import os
import uuid
from pathlib import Path

import psycopg
import pytest
import yaml
from langchain_core.runnables import RunnableConfig
from langfuse import get_client
from langfuse.langchain import CallbackHandler
from pydantic import BaseModel

from verba_loop.facts import find_false_claims
from verba_loop.prompt_loader import load_prompt

pytestmark = pytest.mark.eval


class FactSensitivityCase(BaseModel):
    draft: str
    planted: list[str]
    genuine: list[str]


def test_fact_check_finds_planted_errors() -> None:
    case = FactSensitivityCase.model_validate(
        yaml.safe_load((Path(__file__).parent / "fact_sensitivity.yaml").read_text(encoding="utf-8"))
    )
    extractor_version = load_prompt("fact_extractor").version
    session_id = f"fact-sensitivity-{uuid.uuid4()}"
    cfg: RunnableConfig = {
        "callbacks": [CallbackHandler()],
        "metadata": {
            "langfuse_session_id": session_id,
            "langfuse_tags": ["eval", f"fact-extractor-v{extractor_version}"],
        },
    }
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        flagged = {claim.identifier for claim in find_false_claims(case.draft, conn, config=cfg)}
    missed = [identifier for identifier in case.planted if identifier not in flagged]
    false_alarms = [identifier for identifier in case.genuine if identifier in flagged]
    get_client().create_score(
        name="fact_recall",
        value=(len(case.planted) - len(missed)) / len(case.planted),
        session_id=session_id,
        comment="\n".join(
            [f"missed: {identifier}" for identifier in missed] + [f"false alarm: {i}" for i in false_alarms]
        ),
        metadata={"fact_extractor_version": extractor_version},
    )
    assert missed == [], flagged
    assert false_alarms == [], flagged
