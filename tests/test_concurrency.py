"""Testes com sessões e conexões separadas, como na produção (API e worker em processos diferentes)."""

import threading
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm.exc import StaleDataError

from lastro.db import SessionLocal, engine
from lastro.erp_sim.client import PayableOut, Supplier
from lastro.ingestion import ingest
from lastro.models import Document, Source, Status
from lastro.pipeline.worker import Deps, process_document
from lastro.states import transition
from tests.factories import build_nfe_xml

TABLES = "audit_events, checks, extracted_fields, documents, erp_payables, erp_suppliers, users"


@pytest.fixture
def committed(_migrated):
    yield
    with engine.begin() as conn:
        conn.execute(text(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE"))


def _new_doc() -> str:
    with SessionLocal() as s:
        doc = ingest(s, data=build_nfe_xml(numero=4242), filename="n.xml", source=Source.upload, user=None).document
        s.commit()
        return str(doc.id)


class SlowErp:
    """ERP falso: durante o lançamento, tenta descartar o documento por outra conexão."""

    def __init__(self, document_id: str):
        self.document_id = document_id
        self.discard_blocked: bool | None = None

    def get_supplier(self, cnpj):
        return Supplier(cnpj, "Fornecedor", True)

    def post_payable(self, p, idempotency_key):
        def try_lock():
            with SessionLocal() as s:
                s.execute(text("SET lock_timeout = '300ms'"))
                try:
                    s.get(Document, self.document_id, with_for_update=True)
                    self.discard_blocked = False
                except OperationalError:
                    self.discard_blocked = True

        t = threading.Thread(target=try_lock)
        t.start()
        t.join()
        return PayableOut(id=1, supplier_cnpj=p.supplier_cnpj, document_number=p.document_number,
                          amount=Decimal(p.amount), due_date=p.due_date, issued_at=p.issued_at)


def test_documento_fica_travado_enquanto_o_worker_lanca(committed):
    doc_id = _new_doc()
    erp = SlowErp(doc_id)
    process_document(doc_id, deps=Deps(session_factory=SessionLocal, erp=erp, company_cnpj="18473629000114",
                                       today=date(2026, 12, 15)))
    assert erp.discard_blocked is True
    with SessionLocal() as s:
        assert s.get(Document, doc_id).status == Status.LANCADO


def test_alteracao_com_dado_velho_e_recusada(committed):
    doc_id = _new_doc()
    with SessionLocal() as a, SessionLocal() as b:
        stale = a.get(Document, doc_id)
        fresh = b.get(Document, doc_id)
        transition(b, fresh, Status.DESCARTADO, reason="duplicada")
        b.commit()
        with pytest.raises(StaleDataError):
            transition(a, stale, Status.LIDO)
            a.commit()
