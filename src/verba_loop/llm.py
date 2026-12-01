from langchain.chat_models import init_chat_model
from langchain_core.runnables import Runnable
from pydantic import BaseModel

from verba_loop.prompt_loader import PromptSpec


def chat_model(spec: PromptSpec, schema: type[BaseModel] | None = None) -> Runnable:
    models: list[Runnable] = [init_chat_model(m, temperature=spec.temperature) for m in [spec.model, *spec.fallbacks]]
    if schema:
        models = [m.with_structured_output(schema, method="json_schema") for m in models]
    primary, *fallbacks = models
    return primary.with_fallbacks(fallbacks).with_config(
        run_name=spec.name, metadata={"prompt": spec.name, "prompt_version": spec.version}
    )
