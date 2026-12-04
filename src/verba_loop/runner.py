"""Run graph threads in a background thread pool for the panel."""

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from langchain_core.runnables import RunnableConfig
from langfuse.langchain import CallbackHandler
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command
from psycopg_pool import ConnectionPool

from verba_loop.graph import BlogInput, BlogState, Context, TopicChoice
from verba_loop.i18n import t
from verba_loop.llm import FallbackMonitor

logger = logging.getLogger(__name__)

type _Payload = BlogInput | Command[Any] | None


class RunConflictError(Exception):
    """The thread is already being run by this process."""


class RunManager:
    """Start, resume and track graph runs; at most one run per thread at a time."""

    def __init__(
        self,
        graph: CompiledStateGraph[BlogState, Context, BlogInput, BlogState],
        app_pool: ConnectionPool,
        *,
        max_workers: int = 2,
    ) -> None:
        """Create the pool; each run holds one connection from `app_pool` for its node context."""
        self._graph = graph
        self._app_pool = app_pool
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._running: set[str] = set()
        self._lock = threading.Lock()

    def is_running(self, thread_id: str) -> bool:
        """Whether the thread is running or queued in this process."""
        with self._lock:
            return thread_id in self._running

    def start(self, thread_id: str, start: BlogInput) -> None:
        """Run a new thread until the topic interrupt.

        Raises:
            RunConflictError: The thread is already running.
        """
        self._submit(thread_id, start)

    def choose(self, thread_id: str, choice: TopicChoice) -> None:
        """Resume a thread waiting for a topic with the author's choice.

        Raises:
            RunConflictError: The thread is already running.
        """
        self._submit(thread_id, Command(resume=choice.model_dump()))

    def resume(self, thread_id: str) -> None:
        """Continue a stalled thread from its last checkpoint.

        Raises:
            RunConflictError: The thread is already running.
        """
        self._submit(thread_id, None)

    def shutdown(self) -> None:
        """Wait for the runs in progress and stop the pool."""
        self._executor.shutdown(wait=True)

    def _submit(self, thread_id: str, payload: _Payload) -> None:
        with self._lock:
            if thread_id in self._running:
                raise RunConflictError(thread_id)
            self._running.add(thread_id)
        self._executor.submit(self._run, thread_id, payload)

    def _run(self, thread_id: str, payload: _Payload) -> None:
        monitor = FallbackMonitor()
        cfg: RunnableConfig = {
            "configurable": {"thread_id": thread_id},
            "callbacks": [CallbackHandler(), monitor],
            "metadata": {"langfuse_session_id": thread_id},
        }
        try:
            with self._app_pool.connection() as conn:
                self._graph.invoke(payload, cfg, context=Context(conn=conn))
        except Exception:
            # Worker boundary: nobody awaits the future, so an unlogged error would vanish.
            logger.exception(t("run.failed", thread_id=thread_id))
        else:
            for event in monitor.events:
                logger.warning(
                    t("cli.fallback_used", prompt=event.prompt, version=event.prompt_version, cause=event.cause)
                )
        finally:
            with self._lock:
                self._running.discard(thread_id)
