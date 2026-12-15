from collections.abc import Callable

from pydantic import BaseModel, ValidationError

from lastro.llm.provider import LlmBadOutput, LlmResult

Responder = Callable[[str, type[BaseModel]], dict]


class FakeProvider:
    """Provedor para testes e demonstração: responde com o que a função devolver, validado pelo esquema."""

    model = "fake"

    def __init__(self, responder: Responder) -> None:
        self.responder = responder
        self.prompts: list[str] = []

    def generate_json(self, prompt: str, schema: type[BaseModel]) -> LlmResult:
        self.prompts.append(prompt)
        raw = self.responder(prompt, schema)
        try:
            data = schema.model_validate(raw).model_dump(mode="json")
        except ValidationError as e:
            raise LlmBadOutput("O modelo devolveu uma resposta fora do formato.") from e
        return LlmResult(data=data, model=self.model, prompt_tokens=len(prompt) // 4, output_tokens=20, latency_ms=1)
