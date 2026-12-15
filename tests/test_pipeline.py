import pytest
from sqlalchemy import select

from lastro.erp_sim.client import ErpUnavailable
from lastro.models import AuditEvent, Check, ExtractedField, Status
from lastro.pipeline.worker import mark_failed_after_retries
from tests.factories import build_nfe_xml

XXE = b"<?xml version='1.0'?><!DOCTYPE x [<!ENTITY e SYSTEM 'file:///etc/passwd'>]><x>&e;</x>"


class SimulatedCrash(BaseException):
    """Simula o processo morrendo (não é uma exceção que o código possa tratar)."""


def _transitions(session, doc):
    q = select(AuditEvent.to_status).where(AuditEvent.document_id == doc.id, AuditEvent.event == "transicao")
    return [s.value for s in session.scalars(q.order_by(AuditEvent.id))]


def test_nota_boa_chega_lancada(proc, make_doc, db_session, erp_payables):
    doc = make_doc(build_nfe_xml())
    proc(doc.id)
    assert doc.status == Status.LANCADO
    assert _transitions(db_session, doc) == ["LIDO", "CLASSIFICADO", "EXTRAIDO", "VALIDADO", "CONFERIDO",
                                             "PRONTO", "LANCADO"]
    (p,) = erp_payables()
    assert (p["document_number"], p["amount"], p["due_date"]) == ("118204", "38920.50", "2027-01-14")


def test_campos_e_validacoes_ficam_gravados(proc, make_doc, db_session):
    doc = make_doc(build_nfe_xml())
    proc(doc.id)
    fields = {f.name: f for f in db_session.scalars(select(ExtractedField).where(ExtractedField.document_id == doc.id))}
    assert fields["valor_total"].value == "38920.50" and fields["valor_total"].source.value == "xml"
    assert fields["emitente_nome"].value == "Metalúrgica Vale Norte Ltda"
    checks = db_session.scalars(select(Check).where(Check.document_id == doc.id)).all()
    assert {c.code for c in checks} >= {"destinatario_empresa", "fornecedor_cadastrado", "chave_dv"}


def test_rodar_duas_vezes_lanca_uma_vez(proc, make_doc, erp_payables):
    doc = make_doc(build_nfe_xml())
    proc(doc.id)
    proc(doc.id)
    assert len(erp_payables()) == 1


def test_queda_entre_erp_e_banco_nao_duplica(proc, make_doc, db_session, erp_payables, monkeypatch):
    doc = make_doc(build_nfe_xml())
    real_commit = db_session.commit
    state = {"crashed": False}

    def crash_once():
        if doc.status == Status.LANCADO and not state["crashed"]:
            state["crashed"] = True
            raise SimulatedCrash
        real_commit()

    monkeypatch.setattr(db_session, "commit", crash_once)
    with pytest.raises(SimulatedCrash):
        proc(doc.id)
    db_session.rollback()
    assert db_session.get(type(doc), doc.id).status == Status.PRONTO
    proc(doc.id)
    assert doc.status == Status.LANCADO and len(erp_payables()) == 1


def test_outra_empresa_vai_para_revisao(proc, make_doc, erp_payables):
    doc = make_doc(build_nfe_xml(destinatario_cnpj="27361584000187"))
    proc(doc.id)
    assert doc.status == Status.EM_REVISAO
    assert doc.status_reason == "A nota é para outra empresa (27.361.584/0001-87)."
    assert erp_payables() == []


def test_fornecedor_sem_cadastro_vai_para_revisao(proc, make_doc, erp_payables):
    doc = make_doc(build_nfe_xml(emitente_cnpj="11222333000181"))
    proc(doc.id)
    assert (doc.status, doc.status_reason) == (Status.EM_REVISAO, "Fornecedor sem cadastro no ERP.")
    assert erp_payables() == []


def test_varios_motivos_juntos(proc, make_doc):
    doc = make_doc(build_nfe_xml(emitente_cnpj="11222333000181", destinatario_cnpj="27361584000187"))
    proc(doc.id)
    assert doc.status_reason == "A nota é para outra empresa (27.361.584/0001-87).; Fornecedor sem cadastro no ERP."


def test_xml_malicioso_falha_sem_derrubar(proc, make_doc):
    doc = make_doc(XXE)
    proc(doc.id)
    assert doc.status == Status.FALHOU
    assert doc.status_reason == "Este XML usa recursos que não é permitido processar."


def test_xml_que_nao_e_nfe_falha_com_motivo(proc, make_doc):
    doc = make_doc(b"<?xml version='1.0'?><pedido><numero>1</numero></pedido>")
    proc(doc.id)
    assert (doc.status, doc.status_reason) == (Status.FALHOU, "O arquivo é um XML, mas não é uma NF-e.")


def test_nfe_sem_campo_obrigatorio_falha(proc, make_doc):
    doc = make_doc(build_nfe_xml(omitir=("vNF",)))
    proc(doc.id)
    assert (doc.status, doc.status_reason) == (Status.FALHOU, "A NF-e não tem valor total.")


def test_pdf_que_nao_abre_falha_com_motivo(proc, make_doc, pdf_bytes):
    # Desde a 0.2 o PDF é lido; um PDF quebrado falha com o motivo (os PDFs válidos estão em test_pipeline_pdf).
    doc = make_doc(pdf_bytes, "nota.pdf")
    proc(doc.id)
    assert doc.status == Status.FALHOU and "não foi possível abrir" in doc.status_reason


def test_erp_fora_mantem_pronto_e_relanca(proc, make_doc, monkeypatch, erp_payables):
    doc = make_doc(build_nfe_xml())
    monkeypatch.setenv("ERP_FAIL_NEXT", "1")
    with pytest.raises(ErpUnavailable):
        proc(doc.id)
    assert doc.status == Status.PRONTO
    proc(doc.id)
    assert doc.status == Status.LANCADO and len(erp_payables()) == 1


def test_erro_inesperado_vira_falhou(proc, make_doc, monkeypatch):
    doc = make_doc(build_nfe_xml())
    monkeypatch.setattr("lastro.pipeline.stages.check_nfe", lambda *a, **k: 1 / 0)
    proc(doc.id)
    assert doc.status == Status.FALHOU
    assert doc.status_reason == "Erro inesperado no processamento. Detalhes na auditoria."


def test_documento_inexistente_nao_quebra(proc):
    proc("00000000-0000-0000-0000-000000000000")


def test_falha_definitiva_do_erp(proc, make_doc, monkeypatch):
    doc = make_doc(build_nfe_xml())
    monkeypatch.setenv("ERP_FAIL_NEXT", "5")
    with pytest.raises(ErpUnavailable):
        proc(doc.id)
    mark_failed_after_retries(str(doc.id), ErpUnavailable("ERP respondeu 503"), deps=proc.deps)
    assert (doc.status, doc.status_reason) == (Status.FALHOU, "ERP indisponível depois de 3 tentativas.")


def test_falha_definitiva_nao_mexe_em_lancado(proc, make_doc):
    doc = make_doc(build_nfe_xml())
    proc(doc.id)
    mark_failed_after_retries(str(doc.id), ErpUnavailable("x"), deps=proc.deps)
    assert doc.status == Status.LANCADO


def test_mesma_nfe_em_outro_arquivo_nao_lanca_duas_vezes(proc, make_doc, erp_payables):
    primeiro = make_doc(build_nfe_xml(com_proc=True))
    segundo = make_doc(build_nfe_xml(com_proc=False), "mesma_nota_sem_envelope.xml")
    assert primeiro.sha256 != segundo.sha256
    proc(primeiro.id)
    proc(segundo.id)
    assert primeiro.status == Status.LANCADO
    assert segundo.status == Status.EM_REVISAO
    assert segundo.status_reason == "Esta NF-e já foi recebida em outro documento (nota 118204)."
    assert len(erp_payables()) == 1


def test_nfe_descartada_nao_impede_nova(proc, make_doc, db_session, erp_payables):
    from lastro.states import transition

    primeiro = make_doc(build_nfe_xml(com_proc=True, destinatario_cnpj="27361584000187"))
    proc(primeiro.id)
    transition(db_session, primeiro, Status.DESCARTADO, reason="era de outra filial")
    db_session.commit()
    segundo = make_doc(build_nfe_xml(com_proc=False))
    proc(segundo.id)
    assert segundo.status == Status.LANCADO and len(erp_payables()) == 1


def test_chave_da_nfe_e_a_chave_de_idempotencia(proc, make_doc, erp_payables, client):
    doc = make_doc(build_nfe_xml())
    proc(doc.id)
    # Mesmo que dois documentos cheguem ao lançamento, o ERP recebe a mesma chave para a mesma NF-e.
    from tests.factories import make_access_key
    body = erp_payables()[0]
    r = client.post("/erp/payables", json={k: body[k] for k in ("supplier_cnpj", "document_number", "amount",
                                                                  "due_date", "issued_at")},
                    headers={"Idempotency-Key": "nfe:" + make_access_key("09182736000100", 1, 118204)})
    assert r.status_code == 200 and r.json()["id"] == body["id"]
