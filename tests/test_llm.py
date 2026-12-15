from types import SimpleNamespace

import pytest
from google.genai import errors
from pydantic import BaseModel
from sqlalchemy import select

from lastro.llm.fake import FakeProvider
from lastro.llm.gemini import GeminiProvider
from lastro.llm.provider import LlmBadOutput, LlmNotConfigured, LlmUnavailable
from lastro.llm.recorder import call_llm
from lastro.models import LlmCall


class Tipo(BaseModel):
    tipo: str


class FakeClient:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []
        self.models = self

    def generate_content(self, *, model, contents, config):
        self.calls.append((model, contents, config))
        out = self.outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return SimpleNamespace(text=out, usage_metadata=SimpleNamespace(prompt_token_count=100,
                                                                         candidates_token_count=7))


def _503():
    return errors.ServerError(503, {"error": {"message": "overloaded", "status": "UNAVAILABLE"}})


def test_sem_chave_nao_chama_o_cliente():
    client = FakeClient([])
    with pytest.raises(LlmNotConfigured):
        GeminiProvider(api_key=None, model="m", client=client).generate_json("p", Tipo)
    assert client.calls == []


def test_tenta_de_novo_nos_erros_temporarios():
    client = FakeClient([_503(), _503(), '{"tipo": "nfse"}'])
    waits = []
    r = GeminiProvider(api_key="k", model="m", client=client, sleep=waits.append).generate_json("p", Tipo)
    assert r.data == {"tipo": "nfse"} and (r.prompt_tokens, r.output_tokens) == (100, 7) and r.model == "m"
    assert waits == [1, 2]
    _, _, config = client.calls[0]
    assert config.response_mime_type == "application/json" and config.temperature == 0
    assert config.response_json_schema == Tipo.model_json_schema()


def test_desiste_depois_de_quatro_tentativas():
    client = FakeClient([_503()] * 4)
    with pytest.raises(LlmUnavailable):
        GeminiProvider(api_key="k", model="m", client=client, sleep=lambda s: None).generate_json("p", Tipo)
    assert len(client.calls) == 4


def test_429_tambem_e_temporario():
    client = FakeClient([errors.ClientError(429, {"error": {"message": "quota"}}), '{"tipo": "x"}'])
    assert GeminiProvider(api_key="k", model="m", client=client, sleep=lambda s: None).generate_json("p", Tipo).data


def test_erro_400_nao_tenta_de_novo():
    client = FakeClient([errors.ClientError(400, {"error": {"message": "bad"}})])
    with pytest.raises(LlmBadOutput):
        GeminiProvider(api_key="k", model="m", client=client, sleep=lambda s: None).generate_json("p", Tipo)


def test_resposta_fora_do_esquema():
    client = FakeClient(['{"outro": 1}'])
    with pytest.raises(LlmBadOutput):
        GeminiProvider(api_key="k", model="m", client=client).generate_json("p", Tipo)


def test_fake_registra_prompts_e_valida():
    f = FakeProvider(lambda prompt, schema: {"tipo": "boleto"})
    assert f.generate_json("abc", Tipo).data == {"tipo": "boleto"} and f.prompts == ["abc"]
    with pytest.raises(LlmBadOutput):
        FakeProvider(lambda p, s: {"nada": 1}).generate_json("x", Tipo)


def test_call_llm_grava_sucesso(db_session, make_document):
    doc = make_document()
    r = call_llm(db_session, FakeProvider(lambda p, s: {"tipo": "nfse"}), prompt="SEGREDO do documento",
                 schema=Tipo, purpose="classificacao", prompt_version="tipo-v1", document_id=doc.id)
    assert r.data["tipo"] == "nfse"
    c = db_session.scalars(select(LlmCall)).one()
    assert (c.ok, c.purpose, c.prompt_version, c.document_id) == (True, "classificacao", "tipo-v1", doc.id)


def test_call_llm_grava_falha_sem_o_texto(db_session):
    def boom(p, s):
        raise LlmUnavailable("Gemini respondeu 503")

    with pytest.raises(LlmUnavailable):
        call_llm(db_session, FakeProvider(boom), prompt="SEGREDO do documento", schema=Tipo,
                 purpose="extracao", prompt_version="nfse-v1", document_id=None)
    c = db_session.scalars(select(LlmCall)).one()
    assert c.ok is False and "503" in c.error
    assert all("SEGREDO" not in str(v) for v in vars(c).values())
