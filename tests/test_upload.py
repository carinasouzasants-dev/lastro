from uuid import UUID

from sqlalchemy import func, select

from lastro.models import AuditEvent, DocType, Document


def _send(c, *files):
    return c.post("/api/documents", files=[("files", f) for f in files])


def test_xml_aceito_e_enfileirado(analista, nfe_xml, fila):
    r = _send(analista, ("nota.xml", nfe_xml, "application/xml"))
    assert r.status_code == 200
    doc = r.json()["aceitos"][0]
    assert doc["status"] == "RECEBIDO" and doc["duplicado"] is False and doc["filename"] == "nota.xml"
    assert fila.ids == [UUID(doc["id"])]


def test_original_fica_guardado(analista, nfe_xml, db_session):
    from lastro.config import get_settings

    _send(analista, ("nota.xml", nfe_xml, "application/xml"))
    doc = db_session.scalars(select(Document)).one()
    assert (get_settings().upload_dir / doc.storage_path).read_bytes() == nfe_xml
    assert doc.size == len(nfe_xml) and doc.uploaded_by_id is not None


def test_mesmo_arquivo_duas_vezes_um_documento(analista, nfe_xml, fila, db_session):
    first = _send(analista, ("nota.xml", nfe_xml, "application/xml")).json()["aceitos"][0]
    r = _send(analista, ("copia.xml", nfe_xml, "application/xml"))
    again = r.json()["aceitos"][0]
    assert again["duplicado"] is True and again["id"] == first["id"]
    assert db_session.scalar(select(func.count(Document.id))) == 1
    assert len(fila.ids) == 1
    events = db_session.scalars(select(AuditEvent.event).where(AuditEvent.document_id == UUID(first["id"]))).all()
    assert "duplicata_exata" in events


def test_varios_arquivos_de_uma_vez(analista, nfe_xml, pdf_bytes, fila):
    r = _send(analista, ("a.xml", nfe_xml, "application/xml"), ("b.pdf", pdf_bytes, "application/pdf"),
              ("c.png", b"\x89PNG\r\n", "image/png"))
    body = r.json()
    assert [a["filename"] for a in body["aceitos"]] == ["a.xml", "b.pdf"]
    assert body["recusados"] == [{"filename": "c.png", "motivo": "Não é PDF nem XML."}]
    assert len(fila.ids) == 2


def test_extensao_enganosa_vale_o_conteudo(analista, pdf_bytes, db_session):
    r = _send(analista, ("nota.xml", pdf_bytes, "application/xml"))
    assert r.json()["aceitos"][0]["filename"] == "nota.xml"
    assert db_session.scalars(select(Document)).one().doc_type == DocType.pdf


def test_lixo_e_recusado(analista):
    r = _send(analista, ("nota.pdf", b"\x89PNG....", "application/pdf"))
    assert r.json() == {"aceitos": [], "recusados": [{"filename": "nota.pdf", "motivo": "Não é PDF nem XML."}]}


def test_xml_quebrado_e_recusado(analista):
    r = _send(analista, ("nota.xml", b"<?xml version='1.0'?><nfeProc><NFe><sem fim", "application/xml"))
    assert r.json()["recusados"][0]["motivo"] == "XML malformado: o arquivo está incompleto ou com tags quebradas."


def test_xml_com_entidade_externa_e_aceito_e_falha_depois(analista):
    # O upload não processa o XML; quem decide é o processamento, que recusa com motivo (Tarefa 9).
    xxe = b"<?xml version='1.0'?><!DOCTYPE x [<!ENTITY e SYSTEM 'file:///etc/passwd'>]><x>&e;</x>"
    assert len(_send(analista, ("nota.xml", xxe, "application/xml")).json()["aceitos"]) == 1


def test_arquivo_vazio_e_recusado(analista):
    r = _send(analista, ("vazio.xml", b"", "application/xml"))
    assert r.json()["recusados"][0]["motivo"] == "Arquivo vazio."


def test_arquivo_grande_recusado(analista, monkeypatch):
    from lastro.config import get_settings

    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    big = b"%PDF-1.4\n" + b"0" * (1024 * 1024)
    r = _send(analista, ("grande.pdf", big, "application/pdf"))
    assert r.json()["recusados"] == [{"filename": "grande.pdf", "motivo": "Arquivo maior que 1 MB."}]


def test_nome_de_arquivo_com_caminho_e_limpo(analista, nfe_xml):
    r = _send(analista, ("../../etc/nota.xml", nfe_xml, "application/xml"))
    assert r.json()["aceitos"][0]["filename"] == "nota.xml"


def test_sem_login_nao_envia(client, nfe_xml):
    assert _send(client, ("nota.xml", nfe_xml, "application/xml")).status_code == 401
