from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel


class LlmNotConfigured(Exception):
    """Não há chave ou provedor configurado."""


class LlmUnavailable(Exception):
    """Falha temporária (429, 5xx, rede). Vale tentar de novo mais tarde."""


class LlmBadOutput(Exception):
    """O modelo respondeu fora do esquema, ou recusou o pedido."""


@dataclass(frozen=True)
class LlmResult:
    data: dict
    model: str
    prompt_tokens: int | None
    output_tokens: int | None
    latency_ms: int


class LlmProvider(Protocol):
    model: str

    def generate_json(self, prompt: str, schema: type[BaseModel]) -> LlmResult: ...
