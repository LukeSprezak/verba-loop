from pydantic import BaseModel

from verba_loop.llm import chat_model
from verba_loop.prompt_loader import load_prompt


class SmokeResult(BaseModel):
    topic: str
    keywords: list[str]


def main() -> None:
    spec = load_prompt("smoke")
    model = chat_model(spec).with_structured_output(SmokeResult)
    result = model.invoke(spec.render(text="LangGraph lets you build stateful multi-agent workflows as graphs of nodes."))
    assert isinstance(result, SmokeResult)
    print(result.model_dump_json(indent=2))


if __name__ == "__main__":
    main()
