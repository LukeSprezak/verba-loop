"""Chat models built from prompt specs, with fallbacks and detection of fallback use."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from langchain.chat_models import init_chat_model
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.language_models import LanguageModelInput
from langchain_core.runnables import Runnable
from pydantic import BaseModel

from verba_loop.prompt_loader import PromptSpec

FALLBACK_TAG = "fallback"


@dataclass(frozen=True)
class FallbackEvent:
    """A prompt answered by a fallback model; `cause` is the primary model's error, if one was seen."""

    prompt: str
    prompt_version: int
    cause: str | None


class FallbackMonitor(BaseCallbackHandler):
    """Callback handler that records every switch to a fallback model built by `chat_model`."""

    raise_error = True

    def __init__(self) -> None:
        self.events: list[FallbackEvent] = []
        self._prompt_of: dict[UUID, tuple[str, int]] = {}
        self._last_error: dict[str, str] = {}
        self._fallback_runs: set[UUID] = set()

    def on_chain_start(
        self,
        serialized: dict[str, Any],
        inputs: dict[str, Any],
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        """Remember the prompt of a run and record a fallback when the run is one."""
        self._on_start(run_id, parent_run_id, tags, metadata)

    def on_chat_model_start(
        self,
        serialized: dict[str, Any],
        messages: list[list[Any]],
        *,
        run_id: UUID,
        parent_run_id: UUID | None = None,
        tags: list[str] | None = None,
        metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        """Remember the prompt of a run and record a fallback when the run is one."""
        self._on_start(run_id, parent_run_id, tags, metadata)

    def on_chain_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        """Keep the error as the cause of a possible fallback."""
        self._on_error(error, run_id)

    def on_llm_error(self, error: BaseException, *, run_id: UUID, **kwargs: Any) -> None:
        """Keep the error as the cause of a possible fallback."""
        self._on_error(error, run_id)

    def _on_start(
        self, run_id: UUID, parent_run_id: UUID | None, tags: list[str] | None, metadata: dict[str, Any] | None
    ) -> None:
        # Graph node runs also reach the handler; only runs built by chat_model carry the prompt metadata.
        if metadata and "prompt" in metadata:
            self._prompt_of[run_id] = (metadata["prompt"], metadata["prompt_version"])
        if tags and FALLBACK_TAG in tags:
            self._fallback_runs.add(run_id)
            # Children of a fallback run inherit its tag; count only the run where the switch happened.
            if parent_run_id not in self._fallback_runs:
                prompt, version = self._prompt_of[run_id]
                self.events.append(FallbackEvent(prompt, version, self._last_error.get(prompt)))

    def _on_error(self, error: BaseException, run_id: UUID) -> None:
        if run_id in self._prompt_of:
            self._last_error[self._prompt_of[run_id][0]] = f"{type(error).__name__}: {error}"


def chat_model(spec: PromptSpec, schema: type[BaseModel] | None = None) -> Runnable[LanguageModelInput, Any]:
    """Build the primary model with the fallbacks from `spec`, tagged with the prompt name and version.

    Args:
        spec: Prompt whose models, temperature and version are used.
        schema: When given, every model returns an instance of it instead of a message.
    """
    params: dict[str, Any] = {} if spec.temperature is None else {"temperature": spec.temperature}
    chat_models = [init_chat_model(m, **params) for m in [spec.model, *spec.fallbacks]]
    models: list[Runnable[LanguageModelInput, Any]] = (
        [m.with_structured_output(schema, method="json_schema") for m in chat_models] if schema else [*chat_models]
    )
    primary, *fallbacks = models
    return primary.with_fallbacks([m.with_config(tags=[FALLBACK_TAG]) for m in fallbacks]).with_config(
        run_name=spec.name, metadata={"prompt": spec.name, "prompt_version": spec.version}
    )
