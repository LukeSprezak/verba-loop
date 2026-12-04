import importlib
from types import ModuleType

import pytest

from verba_loop.facts import _python_symbol_exists


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("langgraph.checkpoint.postgres.PostgresSaver.setup", True),
        ("pydantic", True),
        ("langgraph.checkpoint.postgres.PostgresSaver.setup_tables", False),
        ("langgraph.checkpoint.nonexistent.Saver", False),
        ("numpy.array", None),
    ],
)
def test_python_symbol_exists(path: str, expected: bool | None) -> None:
    assert _python_symbol_exists(path) is expected


def test_missing_dependency_of_existing_module_is_unverifiable(monkeypatch: pytest.MonkeyPatch) -> None:
    real_import = importlib.import_module

    def import_module(name: str) -> ModuleType:
        if name == "langchain_core.tracers":
            raise ModuleNotFoundError("No module named 'numpy'", name="numpy")
        return real_import(name)

    monkeypatch.setattr(importlib, "import_module", import_module)
    assert _python_symbol_exists("langchain_core.tracers.LangChainTracer") is None
