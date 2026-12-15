from uuid import UUID

import pytest
from sqlalchemy import select

from lastro.models import AuditEvent, Status, User
from tests.factories import build_nfe_xml


@pytest.fixture
def doc_lancado(proc, make_doc):
    doc = make_doc(build_nfe_xml())
    proc(doc.id)
    assert doc.status == Status.LANCADO
    return doc


@pytest.fixture
def doc_em_revisao(proc, make_doc):
    doc = make_doc(build_nfe_xml(destinatario_cnpj="27361584000187", numero=5))
    proc(doc.id)
    return doc


@pytest.fixture
def doc_falhou(proc, make_doc):
    doc = make_doc(b"<?xml version='1.0'?><pedido/>")
    proc(doc.id)
    return doc


@pytest.fixture
def documentos_em_varios_estados(make_document):
    for st in (Status.EM_REVISAO, Status.AGUARDANDO_APROVACAO, Status.PRONTO, Status.LANCADO, Status.LANCADO,
               Status.FALHOU, Status.DESCARTADO):
        make_document(status=st)


def test_abas_contam_certo(analista, documentos_em_varios_estados):
    body = analista.get("/api/documents?aba=acao").json()
    assert body["contagem"] == {"todos": 7, "acao": 2, "prontos": 1, "lancados": 2, "falhas": 1, "descartados": 1}
    assert body["total"] == 2 and {i["status"] for i in body["itens"]} == {"EM_REVISAO", "AGUARDANDO_APROVACAO"}


def test_aba_desconhecida_e_recusada(analista):
    assert analista.get("/api/documents?aba=xyz").status_code == 422


def test_linha_traz_dados_da_nota(analista, doc_lancado):
    (row,) = analista.get("/api/documents").json()["itens"]
    assert row["fornecedor"] == "Metalúrgica Vale Norte Ltda" and row["fornecedor_cnpj"] == "09182736000100"
    assert (row["numero"], row["valor"], row["vencimento"], row["tipo"]) == ("118204", "38920.50", "2027-01-14",
                                                                             "nfe_xml")
    assert row["pendencia"] is None


def test_pendencia_aparece(analista, doc_em_revisao):
    (row,) = analista.get("/api/documents?aba=acao").json()["itens"]
    assert row["pendencia"] == "A nota é para outra empresa (27.361.584/0001-87)."


@pytest.mark.parametrize("q", ["09.182.736/0001-00", "09182736000100", "vale norte", "118204", "nota.xml"])
def test_busca(analista, doc_lancado, q):
    assert analista.get("/api/documents", params={"q": q}).json()["total"] == 1


def test_busca_sem_resultado(analista, doc_lancado):
    assert analista.get("/api/documents", params={"q": "inexistente"}).json()["total"] == 0


def test_mais_recentes_primeiro(analista, make_document):
    from datetime import UTC, datetime, timedelta

    old = make_document(received_at=datetime.now(UTC) - timedelta(days=1))
    new = make_document()
    ids = [i["id"] for i in analista.get("/api/documents").json()["itens"]]
    assert ids == [str(new.id), str(old.id)]


def test_detalhe_traz_campos_validacoes_e_historico(analista, doc_lancado):
    d = analista.get(f"/api/documents/{doc_lancado.id}").json()
    assert d["status"] == "LANCADO"
    assert {c["nome"]: c["valor"] for c in d["campos"]}["valor_total"] == "38920.50"
    assert any(v["codigo"] == "fornecedor_cadastrado" and v["passou"] for v in d["validacoes"])
    assert [h["para"] for h in d["historico"] if h["evento"] == "transicao"][-1] == "LANCADO"
    assert d["historico"][0]["evento"] == "recebido"


def test_detalhe_inexistente(analista):
    assert analista.get("/api/documents/00000000-0000-0000-0000-000000000000").status_code == 404
    assert analista.get("/api/documents/nao-e-uuid").status_code == 422


def test_arquivo_vem_como_download(analista, doc_lancado):
    r = analista.get(f"/api/documents/{doc_lancado.id}/arquivo")
    assert r.status_code == 200 and r.content == build_nfe_xml()
    assert r.headers["content-disposition"].startswith("attachment")
    assert r.headers["content-type"].startswith("application/xml")
    assert r.headers["x-content-type-options"] == "nosniff"


def test_descartar_com_motivo(analista, doc_em_revisao, db_session):
    r = analista.post(f"/api/documents/{doc_em_revisao.id}/descartar", json={"motivo": "Nota de outra filial"})
    assert r.status_code == 200 and r.json()["status"] == "DESCARTADO"
    db_session.expire_all()
    assert doc_em_revisao.status_reason == "Nota de outra filial"


def test_descartar_exige_motivo(analista, doc_em_revisao):
    assert analista.post(f"/api/documents/{doc_em_revisao.id}/descartar", json={"motivo": "  "}).status_code == 422


def test_nao_descarta_lancado(analista, doc_lancado):
    r = analista.post(f"/api/documents/{doc_lancado.id}/descartar", json={"motivo": "x"})
    assert r.status_code == 409 and r.json()["detail"] == "Documento já lançado não pode ser descartado."


def test_reprocessar_so_de_falhou(analista, doc_falhou, doc_lancado, fila):
    r = analista.post(f"/api/documents/{doc_falhou.id}/reprocessar")
    assert r.status_code == 200 and r.json()["status"] == "RECEBIDO"
    assert fila.ids == [doc_falhou.id]
    r = analista.post(f"/api/documents/{doc_lancado.id}/reprocessar")
    assert r.status_code == 409 and r.json()["detail"] == "Só é possível reprocessar documentos que falharam ou que ficaram sem leitura."


def test_acoes_registram_quem_fez(analista, doc_em_revisao, db_session):
    analista.post(f"/api/documents/{doc_em_revisao.id}/descartar", json={"motivo": "duplicada em papel"})
    marina = db_session.scalars(select(User).where(User.email == "marina@lastro.dev")).one()
    ev = db_session.scalars(select(AuditEvent).where(AuditEvent.document_id == doc_em_revisao.id)
                            .order_by(AuditEvent.id.desc())).first()
    assert (ev.actor_id, ev.to_status) == (marina.id, Status.DESCARTADO)


def test_historico_mostra_nome_de_quem_fez(analista, doc_em_revisao):
    analista.post(f"/api/documents/{doc_em_revisao.id}/descartar", json={"motivo": "x"})
    h = analista.get(f"/api/documents/{doc_em_revisao.id}").json()["historico"]
    assert h[-1]["autor"] == "Marina Lopes" and h[0]["autor"] == "Sistema"


def test_sem_login(client, doc_lancado):
    assert client.get("/api/documents").status_code == 401
    assert client.get(f"/api/documents/{doc_lancado.id}/arquivo").status_code == 401
    assert isinstance(UUID(str(doc_lancado.id)), UUID)


def test_download_com_nome_fora_do_latin1(analista, make_doc, db_session):
    doc = make_doc(build_nfe_xml(numero=7), "Łódź 発注.xml")
    r = analista.get(f"/api/documents/{doc.id}/arquivo")
    assert r.status_code == 200
    cd = r.headers["content-disposition"]
    assert cd.startswith("attachment") and "filename*=UTF-8''%C5%81%C3%B3d%C5%BA%20%E7%99%BA%E6%B3%A8.xml" in cd


def test_download_que_falha_nao_fica_na_auditoria(analista, make_doc, db_session):
    import os

    from lastro.config import get_settings

    doc = make_doc(build_nfe_xml(numero=8))
    os.remove(get_settings().upload_dir / doc.storage_path)
    r = analista.get(f"/api/documents/{doc.id}/arquivo")
    assert r.status_code == 410
    events = db_session.scalars(select(AuditEvent.event).where(AuditEvent.document_id == doc.id)).all()
    assert "download" not in events
