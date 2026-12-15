"""Modo demonstração (LLM_PROVIDER=fake): responde com respostas gravadas em examples/gabarito.json.

Serve para ver o sistema funcionando sem chave do Gemini. Não mede nada: a qualidade real do modelo
só aparece com o Gemini ligado e na avaliação. Documento fora do gabarito recebe "resposta fora do formato"."""

import json
from pathlib import Path

from pydantic import BaseModel

from lastro.extraction.schemas import Classificacao
from lastro.llm.fake import FakeProvider
from lastro.llm.provider import LlmBadOutput

GABARITO = Path(__file__).resolve().parents[3] / "examples" / "gabarito.json"


def demo_provider(path: Path = GABARITO) -> FakeProvider:
    entries = json.loads(path.read_text()) if path.exists() else []

    def answer(prompt: str, schema: type[BaseModel]) -> dict:
        if schema is Classificacao:
            return {"tipo": "outro"}
        document = prompt.split("<documento>\n", 1)[-1]  # procura só no texto do documento, nunca nas regras
        for e in entries:
            if all(m in document for m in e["marcadores"]):
                given = e["resposta_do_modelo"]
                return {n: {"valor": given.get(n), "trecho": given.get(n)} for n in schema.model_fields}
        raise LlmBadOutput("Documento fora do gabarito do modo demonstração.")

    p = FakeProvider(answer)
    p.model = "demonstracao"
    return p
