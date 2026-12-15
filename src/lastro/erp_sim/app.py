"""ERP simulado. Fica no mesmo processo por praticidade, mas o resto do sistema só fala com ele por HTTP,
como falaria com um ERP de verdade."""

import os
from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from lastro.auth.deps import SessionDep
from lastro.checks.cnpj import normalize_cnpj
from lastro.config import get_settings
from lastro.erp_sim.models import ErpPayable, ErpSupplier

router = APIRouter(prefix="/erp", tags=["erp simulado"])


class SupplierOut(BaseModel):
    cnpj: str
    name: str
    active: bool


class PayableBody(BaseModel):
    supplier_cnpj: str
    document_number: str = Field(min_length=1, max_length=40)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    due_date: date | None = None
    issued_at: date | None = None


class PayableOut(PayableBody):
    id: int


def _should_fail() -> bool:
    """Modo de falha para testes e demonstração: ERP_FAIL_NEXT=n responde 503 nas próximas n escritas."""
    if not get_settings().is_local:
        return False
    n = int(os.environ.get("ERP_FAIL_NEXT", "0") or 0)
    if n > 0:
        os.environ["ERP_FAIL_NEXT"] = str(n - 1)
        return True
    return False


def _out(p: ErpPayable) -> PayableOut:
    return PayableOut(id=p.id, supplier_cnpj=p.supplier_cnpj, document_number=p.document_number,
                      amount=p.amount, due_date=p.due_date, issued_at=p.issued_at)


@router.get("/suppliers/{cnpj}", response_model=SupplierOut)
def get_supplier(cnpj: str, session: SessionDep) -> SupplierOut:
    s = session.get(ErpSupplier, normalize_cnpj(cnpj))
    if s is None:
        raise HTTPException(404, "Fornecedor não encontrado.")
    return SupplierOut(cnpj=s.cnpj, name=s.name, active=s.active)


@router.post("/payables", response_model=PayableOut, status_code=201)
def post_payable(body: PayableBody, response: Response, session: SessionDep,
                 idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=80)]
                 ) -> PayableOut:
    if _should_fail():
        raise HTTPException(503, "ERP temporariamente indisponível.")
    cnpj = normalize_cnpj(body.supplier_cnpj)
    existing = session.scalars(select(ErpPayable).where(ErpPayable.idempotency_key == idempotency_key)).one_or_none()
    if existing is not None:
        same = (existing.supplier_cnpj, existing.document_number, existing.amount, existing.due_date,
                existing.issued_at) == (cnpj, body.document_number, body.amount, body.due_date, body.issued_at)
        if not same:
            raise HTTPException(409, "Esta chave de idempotência já foi usada com outro conteúdo.")
        response.status_code = 200
        return _out(existing)
    if session.get(ErpSupplier, cnpj) is None:
        raise HTTPException(422, "Fornecedor não cadastrado no ERP.")
    p = ErpPayable(idempotency_key=idempotency_key, supplier_cnpj=cnpj, document_number=body.document_number,
                   amount=body.amount, due_date=body.due_date, issued_at=body.issued_at)
    session.add(p)
    try:
        session.commit()
    except IntegrityError:
        # Duas chamadas simultâneas com a mesma chave: a outra gravou primeiro.
        session.rollback()
        return post_payable(body, response, session, idempotency_key)
    return _out(p)


@router.get("/payables", response_model=list[PayableOut])
def list_payables(session: SessionDep) -> list[PayableOut]:
    return [_out(p) for p in session.scalars(select(ErpPayable).order_by(ErpPayable.id))]
