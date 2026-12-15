import pytest
from sqlalchemy import select

from lastro.llm.fake import FakeProvider
from lastro.models import AuditEvent, Status
from tests.factories import build_nfe_xml
from tests.factories_pdf import build_nfse_pdf
from tests.llm_helpers import NFSE_OK, responder


@pytest.fixture
def em_revisao_sem_evidencia(run, make_doc):
    doc = make_doc(build_nfse_pdf(), "nfse.pdf")
    run(doc.id, FakeProvider(responder({**NFSE_OK, "valor_servico": "R$ 4.810,00"})))
    assert doc.status == Status.EM_REVISAO
    return doc


@pytest.fixture
def outra_empresa(run, make_doc):
    doc = make_doc(build_nfse_pdf(tomador_cnpj="27.361.584/0001-87", numero="903"), "nfse.pdf")
    run(doc.id, FakeProvider(responder({**NFSE_OK, "numero": "903", "destinatario_cnpj": "27.361.584/0001-87"})))
    assert doc.status == Status.EM_REVISAO
    return doc


def test_pagina_em_png(analista, em_revisao_sem_evidencia):
    r = analista.get(f"/api/documents/{em_revisao_sem_evidencia.id}/paginas/0")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png" and r.content[:4] == b"\x89PNG"
    assert analista.get(f"/api/documents/{em_revisao_sem_evidencia.id}/paginas/5").status_code == 404


def test_pagina_de_xml_nao_existe(analista, make_doc, proc):
    doc = make_doc(build_nfe_xml())
    assert analista.get(f"/api/documents/{doc.id}/paginas/0").status_code == 404


def test_detalhe_com_caixas(analista, em_revisao_sem_evidencia):
    d = analista.get(f"/api/documents/{em_revisao_sem_evidencia.id}").json()
    assert d["paginas"] == 1
    campos = {c["nome"]: c for c in d["campos"]}
    assert campos["valor_liquido"]["pagina"] == 0 and campos["valor_liquido"]["caixa"]["x1"] > 0
    assert campos["valor_servico"]["caixa"] is None and campos["valor_servico"]["obrigatorio"] is True
    assert campos["iss_retido"]["obrigatorio"] is False


def test_corrigir_campo_resolve_a_evidencia(analista, em_revisao_sem_evidencia):
    doc_id = em_revisao_sem_evidencia.id
    r = analista.patch(f"/api/documents/{doc_id}/campos/valor_servico", json={"valor": "4.180,00"})
    assert r.status_code == 200
    d = r.json()
    campo = next(c for c in d["campos"] if c["nome"] == "valor_servico")
    assert (campo["valor"], campo["origem"]) == ("4180.00", "pessoa")
    assert d["pendencia"] is None and d["status"] == "EM_REVISAO"
    ev = next(h for h in d["historico"] if h["evento"] == "campo_corrigido")
    assert ev["dados"] == {"campo": "valor_servico", "antes": "4810.00", "depois": "4180.00"} and ev["autor"] == "Marina Lopes"


def test_corrigir_valor_ilegivel(analista, em_revisao_sem_evidencia):
    r = analista.patch(f"/api/documents/{em_revisao_sem_evidencia.id}/campos/valor_servico", json={"valor": "abc"})
    assert r.status_code == 422 and r.json()["detail"] == "Valor inválido para valor do serviço."


def test_corrigir_campo_desconhecido(analista, em_revisao_sem_evidencia):
    r = analista.patch(f"/api/documents/{em_revisao_sem_evidencia.id}/campos/senha", json={"valor": "1"})
    assert r.status_code == 404


def test_corrigir_fora_da_revisao(analista, run, make_doc):
    doc = make_doc(build_nfse_pdf(), "nfse.pdf")
    run(doc.id, FakeProvider(responder(NFSE_OK)))
    r = analista.patch(f"/api/documents/{doc.id}/campos/valor_servico", json={"valor": "1,00"})
    assert r.status_code == 409


def test_aprovar_com_bloqueio(analista, outra_empresa, fila):
    r = analista.post(f"/api/documents/{outra_empresa.id}/aprovar")
    assert r.status_code == 409
    assert r.json()["detail"] == "Não dá para aprovar: A nota é para outra empresa (27.361.584/0001-87)."
    assert fila.ids == []


def test_aprovar_sem_bloqueio_enfileira(analista, em_revisao_sem_evidencia, fila, db_session):
    doc_id = em_revisao_sem_evidencia.id
    analista.patch(f"/api/documents/{doc_id}/campos/valor_servico", json={"valor": "4.180,00"})
    r = analista.post(f"/api/documents/{doc_id}/aprovar")
    assert r.status_code == 200 and r.json()["status"] == "APROVADO"
    assert fila.ids == [doc_id]
    ev = db_session.scalars(select(AuditEvent).where(AuditEvent.document_id == doc_id,
                                                     AuditEvent.to_status == Status.APROVADO)).one()
    assert ev.actor_id is not None


def test_aprovado_e_lancado_com_o_valor_corrigido(analista, em_revisao_sem_evidencia, proc, erp_payables):
    doc_id = em_revisao_sem_evidencia.id
    analista.patch(f"/api/documents/{doc_id}/campos/valor_servico", json={"valor": "4.180,00"})
    analista.post(f"/api/documents/{doc_id}/aprovar")
    proc(doc_id)
    assert erp_payables()[0]["amount"] == "4033.70"


def test_xml_nao_tem_campo_editavel(analista, make_doc, proc):
    doc = make_doc(build_nfe_xml(destinatario_cnpj="27361584000187"))
    proc(doc.id)
    r = analista.patch(f"/api/documents/{doc.id}/campos/destinatario_cnpj", json={"valor": "18473629000114"})
    assert r.status_code == 409


def test_xml_aprovado_depois_do_cadastro(analista, make_doc, proc, db_session, fila):
    from lastro.erp_sim.models import ErpSupplier

    doc = make_doc(build_nfe_xml(emitente_cnpj="11222333000181", numero=55))
    proc(doc.id)
    assert analista.post(f"/api/documents/{doc.id}/aprovar").status_code == 409
    db_session.add(ErpSupplier(cnpj="11222333000181", name="Gráfica Ponto Certo Ltda", active=True))
    db_session.flush()
    assert analista.post(f"/api/documents/{doc.id}/aprovar").json()["status"] == "APROVADO"


def test_linha_da_nfse_mostra_o_valor_a_pagar(analista, run, make_doc):
    doc = make_doc(build_nfse_pdf(), "nfse.pdf")
    run(doc.id, FakeProvider(responder(NFSE_OK)))
    (row,) = analista.get("/api/documents").json()["itens"]
    assert row["valor"] == "4033.70"
