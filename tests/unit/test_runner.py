import logging
import threading
from typing import Any
from unittest.mock import create_autospec

import pytest
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command
from psycopg_pool import ConnectionPool

from verba_loop.graph import TopicChoice
from verba_loop.llm import FallbackEvent, FallbackMonitor
from verba_loop.runner import RunConflictError, RunManager


@pytest.fixture
def graph() -> Any:
    return create_autospec(CompiledStateGraph, instance=True)


@pytest.fixture
def manager(graph: Any) -> RunManager:
    return RunManager(graph, create_autospec(ConnectionPool, instance=True))


def test_conflict_while_running(graph: Any, manager: RunManager) -> None:
    release = threading.Event()
    graph.invoke.side_effect = lambda *args, **kwargs: release.wait(5)
    manager.start("t1", {"profile": None, "hint": None})  # type: ignore[typeddict-item]  # graph is mocked

    assert manager.is_running("t1")
    with pytest.raises(RunConflictError):
        manager.choose("t1", TopicChoice(index=0, extra_notes=None))
    release.set()
    manager.shutdown()
    assert not manager.is_running("t1")
    graph.invoke.assert_called_once()


def test_failed_run_is_logged_and_released(graph: Any, manager: RunManager, caplog: pytest.LogCaptureFixture) -> None:
    graph.invoke.side_effect = RuntimeError("boom")

    manager.resume("t1")
    manager.shutdown()

    assert not manager.is_running("t1")
    [record] = [r for r in caplog.records if r.name == "verba_loop.runner" and r.levelno == logging.ERROR]
    assert record.exc_info is not None
    assert "boom" in str(record.exc_info[1])
    assert "t1" in record.getMessage()


def test_choose_resumes_with_command(graph: Any, manager: RunManager) -> None:
    manager.choose("t1", TopicChoice(index=1, extra_notes="x"))
    manager.shutdown()

    payload, config = graph.invoke.call_args.args
    assert isinstance(payload, Command)
    assert payload.resume == {"index": 1, "extra_notes": "x"}
    assert config["configurable"]["thread_id"] == "t1"
    assert config["metadata"]["langfuse_session_id"] == "t1"


def test_fallback_events_are_logged(graph: Any, manager: RunManager, caplog: pytest.LogCaptureFixture) -> None:
    def invoke(payload: object, config: RunnableConfig, **kwargs: object) -> None:
        callbacks = config["callbacks"]
        assert isinstance(callbacks, list)
        [monitor] = [c for c in callbacks if isinstance(c, FallbackMonitor)]
        monitor.events.append(FallbackEvent(prompt="critic", prompt_version=5, cause="overloaded"))

    graph.invoke.side_effect = invoke

    manager.resume("t1")
    manager.shutdown()

    [record] = [r for r in caplog.records if r.name == "verba_loop.runner" and r.levelno == logging.WARNING]
    assert "critic" in record.getMessage()
    assert "overloaded" in record.getMessage()
