import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError


def test_sha256_unico(db_session, make_document):
    make_document(sha256="a" * 64)
    with pytest.raises(IntegrityError), db_session.begin_nested():
        make_document(sha256="a" * 64)


def test_auditoria_nao_aceita_update(db_session, make_event):
    ev = make_event()
    with pytest.raises(DBAPIError, match="somente inclusão"), db_session.begin_nested():
        db_session.execute(text("UPDATE audit_events SET event='x' WHERE id=:i"), {"i": ev.id})


def test_auditoria_nao_aceita_delete(db_session, make_event):
    ev = make_event()
    with pytest.raises(DBAPIError, match="somente inclusão"), db_session.begin_nested():
        db_session.execute(text("DELETE FROM audit_events WHERE id=:i"), {"i": ev.id})


def test_campo_extraido_unico_por_documento(db_session, make_document):
    from lastro.models import ExtractedField, FieldSource

    doc = make_document()
    db_session.add(ExtractedField(document_id=doc.id, name="numero", value="1", source=FieldSource.xml))
    db_session.flush()
    with pytest.raises(IntegrityError), db_session.begin_nested():
        db_session.add(ExtractedField(document_id=doc.id, name="numero", value="2", source=FieldSource.xml))
        db_session.flush()
