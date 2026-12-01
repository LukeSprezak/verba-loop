from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from verba_loop.prompt_loader import PromptSpec


def chat_model(spec: PromptSpec) -> BaseChatModel:
    return init_chat_model(spec.model, temperature=spec.temperature)
