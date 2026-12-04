"""Verification of identifiers a draft mentions against installed libraries and PostgreSQL."""

import importlib
from typing import Literal

import psycopg
from langchain_core.runnables import RunnableConfig
from pydantic import BaseModel, ConfigDict, Field

from verba_loop.i18n import t
from verba_loop.llm import chat_model
from verba_loop.prompt_loader import load_prompt
from verba_loop.quotes import quote_in

ClaimKind = Literal["python_symbol", "sql_function", "other"]

# LLM output names the modules to import, so only project dependencies are ever imported (§91).
PYTHON_PACKAGES = frozenset(
    {
        "langgraph",
        "langchain",
        "langchain_core",
        "langchain_anthropic",
        "langchain_google_genai",
        "langfuse",
        "pydantic",
        "psycopg",
        "jinja2",
        "yaml",
    }
)


class Claim(BaseModel):
    """Identifier the draft states exists, with the fragment that states it."""

    model_config = ConfigDict(frozen=True)

    kind: ClaimKind = Field(description=t("schema.claim.kind"))
    identifier: str = Field(description=t("schema.claim.identifier"))
    quote: str = Field(description=t("schema.claim.quote"))


class Claims(BaseModel):
    """Structured output of the fact extractor prompt."""

    claims: list[Claim] = Field(description=t("schema.claims.claims"))


def find_false_claims(draft: str, conn: psycopg.Connection, *, config: RunnableConfig | None = None) -> list[Claim]:
    """Return the claims of the draft whose identifier does not exist.

    Args:
        draft: Markdown text to check.
        conn: Database whose catalog decides which SQL functions exist.
        config: Run config for the extraction call; inside a graph node the node's config is used.
    """
    # An extractor quote missing from the draft means the claim was invented, not made by the draft.
    claims = [claim for claim in extract_claims(draft, config=config) if quote_in(claim.quote, draft)]
    return [claim for claim in claims if verify_claim(claim, conn) is False]


def extract_claims(draft: str, *, config: RunnableConfig | None = None) -> list[Claim]:
    """Ask the model which identifiers the draft states exist."""
    spec = load_prompt("fact_extractor")
    result = chat_model(spec, Claims).invoke(spec.render(draft=draft), config)
    assert isinstance(result, Claims)
    return result.claims


def verify_claim(claim: Claim, conn: psycopg.Connection) -> bool | None:
    """Whether the identifier exists; None when its kind or package cannot be checked."""
    match claim.kind:
        case "python_symbol":
            return _python_symbol_exists(claim.identifier)
        case "sql_function":
            return _sql_function_exists(conn, claim.identifier)
        case "other":
            return None


def describe_error(claim: Claim) -> str:
    """Message for the editor about a claim that failed verification."""
    match claim.kind:
        case "python_symbol":
            return t("fact.python_symbol", identifier=claim.identifier, quote=claim.quote)
        case "sql_function":
            return t("fact.sql_function", identifier=claim.identifier, quote=claim.quote)
        case "other":
            raise ValueError(f"Claims of kind {claim.kind!r} are never verified: {claim!r}")


def _python_symbol_exists(path: str) -> bool | None:
    parts = path.split(".")
    if parts[0] not in PYTHON_PACKAGES:
        return None
    # The longest importable prefix is the module; the rest are attributes inside it.
    for split in range(len(parts), 0, -1):
        module = ".".join(parts[:split])
        try:
            target: object = importlib.import_module(module)
        except ModuleNotFoundError as error:
            # A missing optional dependency of an existing module says nothing about the identifier.
            if error.name is None or not f"{module}.".startswith(f"{error.name}."):
                return None
            continue
        for name in parts[split:]:
            if not hasattr(target, name):
                return False
            target = getattr(target, name)
        return True
    return False


def _sql_function_exists(conn: psycopg.Connection, name: str) -> bool:
    row = conn.execute("SELECT EXISTS (SELECT 1 FROM pg_proc WHERE proname = %s)", (name.lower(),)).fetchone()
    assert row is not None
    return bool(row[0])
