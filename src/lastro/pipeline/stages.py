"""Uma função por etapa. Cada etapa só age sobre o documento no seu estado de entrada,
e é segura para rodar de novo: é isso que deixa a reentrega da fila inofensiva."""

import json
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session, aliased

from lastro.checks.nfe import CheckResult, check_nfe
from lastro.checks.pdf import PAYABLE, PAYABLE_LABELS, pdf_checks
from lastro.classification import classify
from lastro.erp_sim.client import ErpRejected, PayableIn
from lastro.extraction.extract import extract_document
from lastro.extraction.prompts import CLASSIFY_VERSION, PROMPT_VERSIONS, build_classify_prompt
from lastro.extraction.schemas import KINDS, LABELS, Classificacao
from lastro.grounding import locate, near_label
from lastro.llm.provider import LlmBadOutput, LlmNotConfigured
from lastro.llm.recorder import call_llm
from lastro.models import Check, DocType, Document, ExtractedField, FieldSource, Status
from lastro.nfe.parse import InvalidNFe, NFeData, looks_like_nfe, parse_nfe_xml
from lastro.pipeline.decision import decide
from lastro.reading.cache import load_pdf
from lastro.reading.model import ReadError
from lastro.states import transition
from lastro.storage import read_original

if TYPE_CHECKING:
    from lastro.pipeline.worker import Deps

PDF_TYPES = {DocType.pdf, DocType.nfe_pdf, DocType.nfse, DocType.boleto, DocType.fatura, DocType.desconhecido}
EXTRACTABLE = {DocType.nfe_pdf, DocType.nfse}
PENDING = {
    DocType.boleto: "Leitura de boleto chega na versão 0.3.",
    DocType.fatura: "Leitura de fatura chega na versão 0.3.",
    DocType.desconhecido: "Não reconheci o tipo do documento.",
}
NO_MODEL = "Leitura por modelo indisponível: a chave do Gemini não está configurada."
BAD_OUTPUT = "O modelo devolveu uma resposta fora do formato."
_FIELD_ORDER = list(KINDS)


def _classifier(session: Session, doc: Document, deps: "Deps"):
    if deps.llm is None:
        return None

    def ask(text: str) -> str:
        try:
            r = call_llm(session, deps.llm, prompt=build_classify_prompt(text), schema=Classificacao,
                         purpose="classificacao", prompt_version=CLASSIFY_VERSION, document_id=doc.id)
        except (LlmNotConfigured, LlmBadOutput):
            return "outro"  # LlmUnavailable sobe: é passageiro, o RQ tenta de novo
        return r.data["tipo"]

    return ask


def _extract_pdf(session: Session, doc: Document, deps: "Deps") -> None:
    if deps.llm is None:
        transition(session, doc, Status.EM_REVISAO, reason=NO_MODEL)
        return
    pdf = load_pdf(doc.sha256, doc.storage_path)
    try:
        values = extract_document(session, deps.llm, document_id=doc.id, doc_type=doc.doc_type, pdf=pdf)
    except LlmNotConfigured:
        transition(session, doc, Status.EM_REVISAO, reason=NO_MODEL)
        return
    except LlmBadOutput:
        transition(session, doc, Status.EM_REVISAO, reason=BAD_OUTPUT)
        return
    existing = {f.name: f for f in session.scalars(select(ExtractedField).where(ExtractedField.document_id == doc.id))}
    version = PROMPT_VERSIONS[doc.doc_type]
    for v in values:
        hint = PAYABLE_LABELS[doc.doc_type] if v.name == PAYABLE[doc.doc_type] else LABELS[v.name]
        ev = locate(pdf, value=v.value, quote=v.quote, kind=v.kind, label=hint) if v.value else None
        if ev and v.name == PAYABLE[doc.doc_type] and not near_label(pdf, ev, PAYABLE_LABELS[doc.doc_type]):
            ev = None  # o valor a pagar precisa estar junto do rótulo dele, não em qualquer lugar da página
        f = existing.get(v.name) or ExtractedField(document_id=doc.id, name=v.name, source=FieldSource.modelo)
        if f.source == FieldSource.pessoa:
            continue  # o que a pessoa corrigiu não é sobrescrito por um reprocessamento
        f.value = v.value or ""
        f.source = FieldSource.modelo
        f.prompt_version = version
        f.page = ev.page if ev else None
        f.bbox = ev.bbox if ev else None
        f.evidence = ev.text if ev else None
        session.add(f)
    session.flush()
    transition(session, doc, Status.EXTRAIDO, data={"prompt": version, "modelo": deps.llm.model})


def _read(doc: Document) -> bytes:
    return read_original(doc.storage_path)


def received(session: Session, doc: Document, deps: "Deps") -> None:
    _read(doc)  # o original precisa existir e ser legível
    transition(session, doc, Status.LIDO)


def read(session: Session, doc: Document, deps: "Deps") -> None:
    data = _read(doc)
    if doc.doc_type in PDF_TYPES:
        try:
            pdf = load_pdf(doc.sha256, doc.storage_path)
        except ReadError as e:
            transition(session, doc, Status.FALHOU, reason=str(e))
            return
        doc.text_content = pdf.text()
        doc_type, how = classify(pdf, llm=_classifier(session, doc, deps))
        doc.doc_type = doc_type
        transition(session, doc, Status.CLASSIFICADO, data={"tipo": doc_type.value, "como": how,
                                                             "ocr": any(p.ocr for p in pdf.pages)})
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
    if doc.doc_type in PENDING:
        transition(session, doc, Status.EM_REVISAO, reason=PENDING[doc.doc_type])
        return
    if doc.doc_type in EXTRACTABLE:
        _extract_pdf(session, doc, deps)
        return
    try:
        nfe = parse_nfe_xml(_read(doc))
    except InvalidNFe as e:
        transition(session, doc, Status.FALHOU, reason=str(e))
        return
    _save_fields(session, doc, nfe)
    transition(session, doc, Status.EXTRAIDO)


def compute_checks(session: Session, doc: Document, deps: "Deps") -> list[CheckResult]:
    if doc.doc_type in EXTRACTABLE:
        return run_pdf_checks(session, doc, deps)
    nfe = parse_nfe_xml(_read(doc))
    supplier = deps.erp.get_supplier(nfe.emitente_cnpj)
    results = check_nfe(nfe, company_cnpj=deps.company_cnpj, supplier=supplier, today=deps.today)
    results.append(_duplicate_check(session, doc, nfe))
    return results


def extracted(session: Session, doc: Document, deps: "Deps") -> None:
    results = compute_checks(session, doc, deps)
    save_checks(session, doc, results)
    transition(session, doc, Status.VALIDADO, data={"bloqueantes_falharam": sum(
        1 for r in results if r.blocking and not r.passed)})


def _duplicate_check(session: Session, doc: Document, nfe: NFeData) -> CheckResult:
    return nfe_duplicate_check(session, doc, nfe.chave, str(nfe.numero))


def _other_doc_with(session: Session, doc: Document, **values: str) -> bool:
    q = select(Document.id).where(Document.id != doc.id, Document.status != Status.DESCARTADO)
    for name, value in values.items():
        f = aliased(ExtractedField)
        q = q.join(f, (f.document_id == Document.id) & (f.name == name) & (f.value == value))
    return session.scalars(q.limit(1)).first() is not None


def nfe_duplicate_check(session: Session, doc: Document, chave: str, numero: str) -> CheckResult:
    dup = _other_doc_with(session, doc, chave=chave)
    return CheckResult("nfe_duplicada", not dup, True,
                       f"Esta NF-e já foi recebida em outro documento (nota {numero})." if dup
                       else "Primeira vez que esta NF-e é recebida.", ["chave"])


def nfse_duplicate_check(session: Session, doc: Document, cnpj: str, numero: str) -> CheckResult:
    dup = _other_doc_with(session, doc, emitente_cnpj=cnpj, numero=numero)
    return CheckResult("nfse_duplicada", not dup, True,
                       f"Esta NFS-e já foi recebida em outro documento (nota {numero})." if dup
                       else "Primeira vez que esta NFS-e é recebida.", ["numero", "emitente_cnpj"])


def run_pdf_checks(session: Session, doc: Document, deps: "Deps") -> list[CheckResult]:
    rows = session.scalars(select(ExtractedField).where(ExtractedField.document_id == doc.id)).all()
    fields = {f.name: f.value for f in rows if f.value}
    # A série de um DANFE é conferida pela chave de acesso (chave_coerente); sozinha, "1" não prova nada.
    verified_by_key = {"serie"} if doc.doc_type == DocType.nfe_pdf else set()
    without = [f.name for f in rows
               if f.value and f.source == FieldSource.modelo and not f.evidence and f.name not in verified_by_key]
    cnpj = fields.get("emitente_cnpj")
    supplier = deps.erp.get_supplier(cnpj) if cnpj and len(cnpj) == 14 else None
    ocr = any(p.ocr for p in load_pdf(doc.sha256, doc.storage_path).pages)
    results = pdf_checks(doc.doc_type, fields, without_evidence=sorted(without, key=_FIELD_ORDER.index),
                         company_cnpj=deps.company_cnpj, supplier=supplier, today=deps.today or date.today(), ocr=ocr)
    if doc.doc_type == DocType.nfe_pdf and fields.get("chave"):
        results.append(nfe_duplicate_check(session, doc, fields["chave"], fields.get("numero", "")))
    elif doc.doc_type == DocType.nfse and cnpj and fields.get("numero"):
        results.append(nfse_duplicate_check(session, doc, cnpj, fields["numero"]))
    return results


def save_checks(session: Session, doc: Document, results: list[CheckResult]) -> None:
    existing = {c.code: c for c in session.scalars(select(Check).where(Check.document_id == doc.id))}
    for r in results:
        c = existing.pop(r.code, None) or Check(document_id=doc.id, code=r.code)
        c.passed, c.blocking, c.message, c.fields = r.passed, r.blocking, r.message, r.fields
        session.add(c)
    for stale in existing.values():  # validação que não se aplica mais (ex.: campo corrigido)
        session.delete(stale)
    session.flush()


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
    if doc.doc_type == DocType.nfse:
        amount = Decimal(f.get("valor_liquido") or f["valor_servico"])
        key = f"nfse:{f['emitente_cnpj']}:{f['numero']}"
    else:
        amount = Decimal(f["valor_total"])
        # A chave da NF-e identifica a nota, não o arquivo: a mesma nota nunca vira dois lançamentos.
        key = f"nfe:{f['chave']}" if f.get("chave") else str(doc.id)
    payable = PayableIn(
        supplier_cnpj=f["emitente_cnpj"], document_number=f["numero"], amount=amount,
        due_date=date.fromisoformat(f["vencimento"]) if f.get("vencimento") else None,
        issued_at=date.fromisoformat(f["emissao"]) if f.get("emissao") else None,
    )
    try:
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
