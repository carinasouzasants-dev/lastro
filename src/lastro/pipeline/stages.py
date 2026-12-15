"""Uma função por etapa. Cada etapa só age sobre o documento no seu estado de entrada,
e é segura para rodar de novo: é isso que deixa a reentrega da fila inofensiva."""

import json
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session

from lastro.checks.nfe import CheckResult, check_nfe
from lastro.erp_sim.client import ErpRejected, PayableIn
from lastro.models import Check, DocType, Document, ExtractedField, FieldSource, Status
from lastro.nfe.parse import InvalidNFe, NFeData, looks_like_nfe, parse_nfe_xml
from lastro.pipeline.decision import decide
from lastro.states import transition
from lastro.storage import read_original

if TYPE_CHECKING:
    from lastro.pipeline.worker import Deps

PDF_PENDING = "Leitura de PDF chega na versão 0.2."


def _read(doc: Document) -> bytes:
    return read_original(doc.storage_path)


def received(session: Session, doc: Document, deps: "Deps") -> None:
    _read(doc)  # o original precisa existir e ser legível
    transition(session, doc, Status.LIDO)


def read(session: Session, doc: Document, deps: "Deps") -> None:
    data = _read(doc)
    if doc.doc_type == DocType.pdf:
        transition(session, doc, Status.CLASSIFICADO, data={"tipo": "pdf"})
        return
    if looks_like_nfe(data):
        doc.doc_type = DocType.nfe_xml
        transition(session, doc, Status.CLASSIFICADO, data={"tipo": "nfe_xml"})
        return
    doc.doc_type = DocType.desconhecido
    try:
        parse_nfe_xml(data)
        reason = "O arquivo é um XML, mas não é uma NF-e."
    except InvalidNFe as e:
        reason = str(e)
    transition(session, doc, Status.FALHOU, reason=reason)


def classified(session: Session, doc: Document, deps: "Deps") -> None:
    if doc.doc_type == DocType.pdf:
        transition(session, doc, Status.EM_REVISAO, reason=PDF_PENDING)
        return
    try:
        nfe = parse_nfe_xml(_read(doc))
    except InvalidNFe as e:
        transition(session, doc, Status.FALHOU, reason=str(e))
        return
    _save_fields(session, doc, nfe)
    transition(session, doc, Status.EXTRAIDO)


def extracted(session: Session, doc: Document, deps: "Deps") -> None:
    nfe = parse_nfe_xml(_read(doc))
    supplier = deps.erp.get_supplier(nfe.emitente_cnpj)
    results = check_nfe(nfe, company_cnpj=deps.company_cnpj, supplier=supplier, today=deps.today)
    results.append(_duplicate_check(session, doc, nfe))
    existing = {c.code: c for c in session.scalars(select(Check).where(Check.document_id == doc.id))}
    for r in results:
        c = existing.get(r.code) or Check(document_id=doc.id, code=r.code)
        c.passed, c.blocking, c.message, c.fields = r.passed, r.blocking, r.message, r.fields
        session.add(c)
    session.flush()
    transition(session, doc, Status.VALIDADO, data={"bloqueantes_falharam": sum(
        1 for r in results if r.blocking and not r.passed)})


def _duplicate_check(session: Session, doc: Document, nfe: NFeData) -> CheckResult:
    other = session.scalars(
        select(Document.id).join(ExtractedField, ExtractedField.document_id == Document.id)
        .where(ExtractedField.name == "chave", ExtractedField.value == nfe.chave, Document.id != doc.id,
               Document.status != Status.DESCARTADO)
        .limit(1)
    ).first()
    return CheckResult("nfe_duplicada", other is None, True,
                       "Primeira vez que esta NF-e é recebida." if other is None
                       else f"Esta NF-e já foi recebida em outro documento (nota {nfe.numero}).", ["chave"])


def validated(session: Session, doc: Document, deps: "Deps") -> None:
    transition(session, doc, Status.CONFERIDO, data={"conferencia": "conferência com pedido chega na versão 0.5"})


def matched(session: Session, doc: Document, deps: "Deps") -> None:
    checks = session.scalars(select(Check).where(Check.document_id == doc.id).order_by(Check.id)).all()
    d = decide(list(checks))
    if d.launch:
        transition(session, doc, Status.PRONTO)
    else:
        transition(session, doc, Status.EM_REVISAO, reason="; ".join(d.reasons))


def ready(session: Session, doc: Document, deps: "Deps") -> None:
    f = _fields(session, doc)
    payable = PayableIn(
        supplier_cnpj=f["emitente_cnpj"], document_number=f["numero"], amount=Decimal(f["valor_total"]),
        due_date=date.fromisoformat(f["vencimento"]) if f.get("vencimento") else None,
        issued_at=date.fromisoformat(f["emissao"]),
    )
    try:
        # A chave da NF-e identifica a nota, não o arquivo: a mesma nota nunca vira dois lançamentos.
        key = f"nfe:{f['chave']}" if f.get("chave") else str(doc.id)
        out = deps.erp.post_payable(payable, idempotency_key=key)
    except ErpRejected as e:
        transition(session, doc, Status.FALHOU, reason=f"ERP recusou o lançamento: {e}")
        return
    transition(session, doc, Status.LANCADO, data={"erp_id": out.id})


STAGES: dict[Status, Callable[[Session, Document, "Deps"], None]] = {
    Status.RECEBIDO: received,
    Status.LIDO: read,
    Status.CLASSIFICADO: classified,
    Status.EXTRAIDO: extracted,
    Status.VALIDADO: validated,
    Status.CONFERIDO: matched,
    Status.PRONTO: ready,
    Status.APROVADO: ready,
}


def _save_fields(session: Session, doc: Document, nfe: NFeData) -> None:
    values = {
        "chave": nfe.chave, "numero": str(nfe.numero), "serie": str(nfe.serie), "emissao": nfe.emissao.isoformat(),
        "emitente_cnpj": nfe.emitente_cnpj, "emitente_nome": nfe.emitente_nome,
        "destinatario_cnpj": nfe.destinatario_cnpj, "valor_produtos": str(nfe.valor_produtos),
        "valor_total": str(nfe.valor_total), "vencimento": nfe.vencimento.isoformat() if nfe.vencimento else "",
        "itens": json.dumps([{"descricao": i.descricao, "quantidade": str(i.quantidade),
                              "valor_unitario": str(i.valor_unitario), "valor_total": str(i.valor_total)}
                             for i in nfe.itens], ensure_ascii=False),
    }
    existing = {f.name: f for f in session.scalars(select(ExtractedField).where(ExtractedField.document_id == doc.id))}
    for name, value in values.items():
        f = existing.get(name) or ExtractedField(document_id=doc.id, name=name, source=FieldSource.xml)
        f.value = value
        session.add(f)
    session.flush()


def _fields(session: Session, doc: Document) -> dict[str, str]:
    q = select(ExtractedField).where(ExtractedField.document_id == doc.id)
    return {f.name: f.value for f in session.scalars(q)}
