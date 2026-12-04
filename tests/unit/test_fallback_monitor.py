from typing import Any

import pytest
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatResult
from langchain_core.runnables import Runnable, RunnableLambda

from verba_loop import llm
from verba_loop.llm import FALLBACK_TAG, FallbackEvent, FallbackMonitor, chat_model
from verba_loop.prompt_loader import load_prompt


def fail(_: object) -> object:
    raise ValueError("boom")


def wrapped(primary: Runnable[Any, Any], fallback: Runnable[Any, Any]) -> Runnable[Any, Any]:
    return primary.with_fallbacks([fallback.with_config(tags=[FALLBACK_TAG])]).with_config(
        metadata={"prompt": "critic", "prompt_version": 3}
    )


def run(runnable: Runnable[Any, Any]) -> list[FallbackEvent]:
    monitor = FallbackMonitor()
    runnable.invoke("wejście", {"callbacks": [monitor]})
    return monitor.events


def test_no_event_when_primary_answers() -> None:
    assert run(wrapped(RunnableLambda(lambda x: x), RunnableLambda(lambda x: x))) == []


def test_fallback_recorded_with_prompt_and_cause() -> None:
    assert run(wrapped(RunnableLambda(fail), RunnableLambda(lambda x: x))) == [
        FallbackEvent("critic", 3, "ValueError: boom")
    ]


def test_nested_fallback_counted_once() -> None:
    fallback = RunnableLambda(lambda x: x) | RunnableLambda(lambda x: x)
    assert len(run(wrapped(RunnableLambda(fail), fallback))) == 1


class BrokenChatModel(BaseChatModel):
    @property
    def _llm_type(self) -> str:
        return "broken"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        raise ValueError("`temperature` is not supported")


def test_chat_model_error_becomes_cause(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_init(model: str, **params: object) -> BaseChatModel:
        if model.startswith("anthropic:"):
            return BrokenChatModel()
        return GenericFakeChatModel(messages=iter([AIMessage("ok")]))

    monkeypatch.setattr(llm, "init_chat_model", fake_init)
    spec = load_prompt("smoke")
    assert run(chat_model(spec)) == [FallbackEvent("smoke", spec.version, "ValueError: `temperature` is not supported")]
