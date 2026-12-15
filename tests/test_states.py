import pytest
from sqlalchemy import select

from lastro.models import ActorType, AuditEvent, Status
from lastro.states import ALLOWED, InvalidTransition, transition


def _events(session, doc):
    return session.scalars(select(AuditEvent).where(AuditEvent.document_id == doc.id).order_by(AuditEvent.id)).all()


def test_transicao_valida_registra_evento(db_session, make_document):
    doc = make_document(status=Status.RECEBIDO)
    transition(db_session, doc, Status.LIDO)
    (ev,) = _events(db_session, doc)
    assert (ev.event, ev.from_status, ev.to_status, ev.actor_type) == (
        "transicao", Status.RECEBIDO, Status.LIDO, ActorType.sistema)


def test_transicao_invalida_nao_muda_nada(db_session, make_document):
    doc = make_document(status=Status.RECEBIDO)
    with pytest.raises(InvalidTransition):
        transition(db_session, doc, Status.LANCADO)
    assert doc.status == Status.RECEBIDO
    assert _events(db_session, doc) == []


def test_lancado_e_final(db_session, make_document):
    doc = make_document(status=Status.LANCADO)
    for alvo in (Status.FALHOU, Status.DESCARTADO, Status.EM_REVISAO):
        with pytest.raises(InvalidTransition):
            transition(db_session, doc, alvo)


def test_descartado_e_final(db_session, make_document):
    doc = make_document(status=Status.DESCARTADO)
    with pytest.raises(InvalidTransition):
        transition(db_session, doc, Status.RECEBIDO)


def test_motivo_fica_no_documento(db_session, make_document):
    doc = make_document(status=Status.CONFERIDO)
    transition(db_session, doc, Status.EM_REVISAO, reason="Fornecedor sem cadastro no ERP")
    assert doc.status_reason == "Fornecedor sem cadastro no ERP"
    assert _events(db_session, doc)[-1].data["motivo"] == "Fornecedor sem cadastro no ERP"


def test_motivo_antigo_e_limpo_ao_seguir(db_session, make_document):
    doc = make_document(status=Status.FALHOU, status_reason="ERP fora")
    transition(db_session, doc, Status.RECEBIDO)
    assert doc.status_reason is None


def test_qualquer_estado_aberto_pode_falhar_ou_ser_descartado():
    for st in Status:
        if st in (Status.LANCADO, Status.DESCARTADO, Status.FALHOU):
            continue
        assert {Status.FALHOU, Status.DESCARTADO} <= ALLOWED[st], st


def test_falhou_pode_ser_descartado_ou_reprocessado():
    assert ALLOWED[Status.FALHOU] == {Status.RECEBIDO, Status.DESCARTADO}
