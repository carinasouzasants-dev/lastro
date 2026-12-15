"""Revisão humana: corrigir campo, revalidar e aprovar."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from lastro.audit import record
from lastro.checks.pdf import HUMAN_CONFIRMS
from lastro.extraction.extract import normalize
from lastro.extraction.schemas import KINDS, LABELS
from lastro.models import Document, ExtractedField, FieldSource, Status, User
from lastro.pipeline.decision import Decision, decide
from lastro.pipeline.stages import EXTRACTABLE, compute_checks, save_checks
from lastro.states import transition


class ReviewError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status


def revalidate(session: Session, doc: Document, deps, *, human_confirmed: bool = False) -> Decision:
    results = compute_checks(session, doc, deps)
    save_checks(session, doc, results)
    d = decide([r for r in results if not (human_confirmed and r.code in HUMAN_CONFIRMS)])
    doc.status_reason = "; ".join(d.reasons) or None
    session.flush()
    return d


def correct_field(session: Session, doc: Document, name: str, raw: str, user: User, deps) -> None:
    if doc.doc_type not in EXTRACTABLE:
        raise ReviewError(409, "Campos de XML vêm do próprio XML e não podem ser corrigidos aqui.")
    if doc.status != Status.EM_REVISAO:
        raise ReviewError(409, "Só dá para corrigir campos de documentos em revisão.")
    if name not in KINDS:
        raise ReviewError(404, "Campo não encontrado.")
    value = normalize(KINDS[name], raw)
    if value is None:
        raise ReviewError(422, f"Valor inválido para {LABELS[name]}.")
    f = session.scalars(select(ExtractedField).where(ExtractedField.document_id == doc.id,
                                                     ExtractedField.name == name)).one_or_none()
    before = f.value if f else ""
    if f is None:
        f = ExtractedField(document_id=doc.id, name=name, value=value, source=FieldSource.pessoa)
    f.value, f.source, f.evidence = value, FieldSource.pessoa, None
    session.add(f)
    session.flush()
    record(session, event="campo_corrigido", document=doc, actor=user,
           data={"campo": name, "antes": before, "depois": value})
    revalidate(session, doc, deps)


def approve(session: Session, doc: Document, user: User, deps) -> None:
    if doc.status != Status.EM_REVISAO:
        raise ReviewError(409, "Só dá para aprovar documentos em revisão.")
    d = revalidate(session, doc, deps, human_confirmed=True)
    if not d.launch:
        raise ReviewError(409, "Não dá para aprovar: " + "; ".join(d.reasons))
    transition(session, doc, Status.APROVADO, actor=user)
