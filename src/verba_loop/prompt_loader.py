from pathlib import Path

import yaml
from jinja2 import Environment, StrictUndefined
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel, ConfigDict

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"
_jinja = Environment(undefined=StrictUndefined, keep_trailing_newline=True, trim_blocks=True, lstrip_blocks=True)


class PromptSpec(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str
    version: int
    model: str
    fallbacks: list[str] = []
    temperature: float | None = None
    system: str
    user: str

    def render(self, **variables: object) -> list[BaseMessage]:
        return [
            SystemMessage(_jinja.from_string(self.system).render(variables)),
            HumanMessage(_jinja.from_string(self.user).render(variables)),
        ]


def load_prompt(name: str) -> PromptSpec:
    raw = yaml.safe_load((PROMPTS_DIR / f"{name}.yaml").read_text(encoding="utf-8"))
    return PromptSpec.model_validate({**raw, "name": name})
