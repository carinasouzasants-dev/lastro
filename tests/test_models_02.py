from sqlalchemy import select


def test_llm_call_gravado(db_session, make_document):
    from lastro.models import LlmCall

    doc = make_document()
    db_session.add(LlmCall(document_id=doc.id, purpose="extracao", model="gemini-x", prompt_version="nfse-v1",
                           prompt_tokens=1200, output_tokens=180, latency_ms=850, ok=True))
    db_session.flush()
    c = db_session.scalars(select(LlmCall)).one()
    assert (c.purpose, c.prompt_tokens, c.ok, c.error) == ("extracao", 1200, True, None) and c.at is not None


def test_tipos_novos(db_session, make_document):
    from lastro.models import DocType, ExtractedField, FieldSource

    doc = make_document(doc_type=DocType("nfse"), text_content="--- página 1 ---\nNFS-e")
    db_session.add(ExtractedField(document_id=doc.id, name="valor_servico", value="4180.00",
                                  source=FieldSource.pessoa, prompt_version="nfse-v1"))
    db_session.flush()
    assert {d.value for d in DocType} >= {"nfe_pdf", "nfse", "boleto", "fatura"}
