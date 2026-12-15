import re
from typing import Annotated, Literal
from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy import func, or_, select

from lastro.audit import record
from lastro.auth.deps import CurrentUser, SessionDep
from lastro.checks.pdf import REQUIRED
from lastro.config import get_settings
from lastro.erp_sim.client import ErpClient, make_erp_client
from lastro.extraction.schemas import KINDS
from lastro.ingestion import clean_filename, ingest
from lastro.models import AuditEvent, Check, DocType, Document, ExtractedField, Source, Status, User
from lastro.pipeline.queue import Enqueuer, get_enqueuer
from lastro.pipeline.stages import PDF_TYPES
from lastro.pipeline.worker import Deps
from lastro.reading.render import page_count, render_page_png
from lastro.review import ReviewError, approve, correct_field
from lastro.states import transition
from lastro.storage import read_original

from .schemas import (
    Accepted,
    CheckOut,
    DiscardIn,
    DocumentDetail,
    DocumentList,
    DocumentRow,
    EventOut,
    FieldIn,
    FieldOut,
    Refused,
    UploadResult,
)

router = APIRouter(prefix="/api/documents", tags=["documentos"])

EnqueuerDep = Annotated[Enqueuer, Depends(get_enqueuer)]


@router.post("", response_model=UploadResult)
def upload(files: Annotated[list[UploadFile], File()], user: CurrentUser, session: SessionDep,
           queue: EnqueuerDep) -> UploadResult:
    limit_mb = get_settings().max_upload_mb
    limit = limit_mb * 1024 * 1024
    accepted: list[Accepted] = []
    refused: list[Refused] = []
    to_enqueue = []
    for f in files:
        name = clean_filename(f.filename or "")
        data = f.file.read(limit + 1)
        if len(data) > limit:
            refused.append(Refused(filename=name, motivo=f"Arquivo maior que {limit_mb} MB."))
            continue
        if not data:
            refused.append(Refused(filename=name, motivo="Arquivo vazio."))
            continue
        try:
            result = ingest(session, data=data, filename=name, source=Source.upload, user=user)
        except ValueError as e:
            refused.append(Refused(filename=name, motivo=str(e)))
            continue
        doc = result.document
        accepted.append(Accepted(id=str(doc.id), filename=name if not result.duplicate else doc.filename,
                                 status=doc.status.value, duplicado=result.duplicate))
        if not result.duplicate:
            to_enqueue.append(doc.id)
    session.commit()  # o documento existe no banco antes de qualquer worker pegar a tarefa
    for doc_id in to_enqueue:
        queue.enqueue_processing(doc_id)
    return UploadResult(aceitos=accepted, recusados=refused)


TABS: dict[str, set[Status] | None] = {
    "todos": None,
    "acao": {Status.EM_REVISAO, Status.AGUARDANDO_APROVACAO},
    "prontos": {Status.PRONTO, Status.APROVADO},
    "lancados": {Status.LANCADO},
    "falhas": {Status.FALHOU},
    "descartados": {Status.DESCARTADO},
}
PAGE = 50
_ROW_FIELDS = ("emitente_nome", "emitente_cnpj", "numero", "valor_total", "valor_liquido", "valor_servico", "vencimento")


def _fields_for(session, ids: list) -> dict:
    out: dict = {i: {} for i in ids}
    if not ids:
        return out
    q = select(ExtractedField).where(ExtractedField.document_id.in_(ids), ExtractedField.name.in_(_ROW_FIELDS))
    for f in session.scalars(q):
        out[f.document_id][f.name] = f.value
    return out


def _row(doc: Document, f: dict) -> DocumentRow:
    pending = doc.status in (TABS["acao"] | TABS["falhas"])
    return DocumentRow(
        id=str(doc.id), filename=doc.filename, recebido_em=doc.received_at.isoformat(),
        tipo=doc.doc_type.value if doc.doc_type else None, fornecedor=f.get("emitente_nome"),
        fornecedor_cnpj=f.get("emitente_cnpj"), numero=f.get("numero"),
        valor=f.get("valor_total") or f.get("valor_liquido") or f.get("valor_servico") or None,
        vencimento=f.get("vencimento") or None, status=doc.status.value,
        pendencia=doc.status_reason if pending else None,
    )


@router.get("", response_model=DocumentList)
def list_documents(user: CurrentUser, session: SessionDep,
                   aba: Literal["todos", "acao", "prontos", "lancados", "falhas", "descartados"] = "todos",
                   q: Annotated[str, Query(max_length=100)] = "", pagina: Annotated[int, Query(ge=1)] = 1
                   ) -> DocumentList:
    base = select(Document)
    term = q.strip()
    if term:
        like = f"%{term}%"
        digits = re.sub(r"\D", "", term)
        field_match = select(ExtractedField.document_id).where(
            ExtractedField.name.in_(_ROW_FIELDS),
            or_(ExtractedField.value.ilike(like), *( [ExtractedField.value == digits] if len(digits) >= 4 else [])),
        )
        base = base.where(or_(Document.filename.ilike(like), Document.id.in_(field_match)))
    counts = dict(session.execute(base.with_only_columns(Document.status, func.count()).group_by(Document.status))
                  .all())
    contagem = {tab: (sum(counts.values()) if sts is None else sum(counts.get(s, 0) for s in sts))
                for tab, sts in TABS.items()}
    statuses = TABS[aba]
    if statuses is not None:
        base = base.where(Document.status.in_(statuses))
    docs = session.scalars(base.order_by(Document.received_at.desc()).offset((pagina - 1) * PAGE).limit(PAGE)).all()
    fields = _fields_for(session, [d.id for d in docs])
    return DocumentList(itens=[_row(d, fields[d.id]) for d in docs], total=contagem[aba], contagem=contagem)


def _page_count(doc: Document) -> int:
    """Conta páginas sem ler o conteúdo: o detalhe é consultado a cada 2 s e nunca pode disparar OCR."""
    if doc.doc_type not in PDF_TYPES:
        return 0
    try:
        return page_count(read_original(doc.storage_path))
    except Exception:  # noqa: BLE001  PDF que não abre não tem páginas para mostrar
        return 0


def _get(session, document_id: UUID, *, lock: bool = False) -> Document:
    doc = session.get(Document, document_id, with_for_update=lock, populate_existing=lock)
    if doc is None:
        raise HTTPException(404, "Documento não encontrado.")
    return doc


def _detail(session, doc: Document) -> DocumentDetail:
    fields = session.scalars(select(ExtractedField).where(ExtractedField.document_id == doc.id)
                             .order_by(ExtractedField.id)).all()
    checks = session.scalars(select(Check).where(Check.document_id == doc.id).order_by(Check.id)).all()
    events = session.execute(
        select(AuditEvent, User.name).outerjoin(User, User.id == AuditEvent.actor_id)
        .where(AuditEvent.document_id == doc.id).order_by(AuditEvent.id)).all()
    row = _row(doc, {f.name: f.value for f in fields})
    return DocumentDetail(
        **row.model_dump(), tamanho=doc.size, origem=doc.source.value,
        paginas=_page_count(doc),
        campos=[FieldOut(nome=f.name, valor=f.value, origem=f.source.value, tipo=KINDS.get(f.name, "text"),
                         pagina=f.page, caixa=f.bbox, evidencia=f.evidence,
                         obrigatorio=f.name in REQUIRED.get(doc.doc_type, ())) for f in fields],
        validacoes=[CheckOut(codigo=c.code, passou=c.passed, bloqueia=c.blocking, mensagem=c.message,
                             campos=c.fields) for c in checks],
        historico=[EventOut(evento=e.event, de=e.from_status.value if e.from_status else None,
                            para=e.to_status.value if e.to_status else None, autor=name or "Sistema",
                            em=e.at.isoformat(), dados=e.data) for e, name in events],
    )


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: UUID, user: CurrentUser, session: SessionDep) -> DocumentDetail:
    return _detail(session, _get(session, document_id))


@router.get("/{document_id}/arquivo")
def download(document_id: UUID, user: CurrentUser, session: SessionDep) -> Response:
    doc = _get(session, document_id)
    try:
        data = read_original(doc.storage_path)
    except FileNotFoundError as e:
        raise HTTPException(410, "O arquivo original não está mais disponível no servidor.") from e
    media = "application/pdf" if doc.doc_type == DocType.pdf else "application/xml"
    ascii_name = re.sub(r"[^\w.\- ]", "_", doc.filename, flags=re.ASCII) or "documento"
    disposition = f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(doc.filename, safe='')}"
    record(session, event="download", document=doc, actor=user)
    session.commit()
    return Response(data, media_type=media, headers={
        "Content-Disposition": disposition, "X-Content-Type-Options": "nosniff"})


@router.post("/{document_id}/descartar", response_model=DocumentDetail)
def discard(document_id: UUID, body: DiscardIn, user: CurrentUser, session: SessionDep) -> DocumentDetail:
    reason = body.motivo.strip()
    if not reason:
        raise HTTPException(422, "Diga por que o documento está sendo descartado.")
    doc = _get(session, document_id, lock=True)
    if doc.status == Status.LANCADO:
        raise HTTPException(409, "Documento já lançado não pode ser descartado.")
    if doc.status == Status.DESCARTADO:
        raise HTTPException(409, "Documento já está descartado.")
    transition(session, doc, Status.DESCARTADO, actor=user, reason=reason[:500])
    session.commit()
    return _detail(session, doc)


@router.post("/{document_id}/reprocessar", response_model=DocumentDetail)
def reprocess(document_id: UUID, user: CurrentUser, session: SessionDep, queue: EnqueuerDep) -> DocumentDetail:
    doc = _get(session, document_id, lock=True)
    has_fields = session.scalar(select(func.count(ExtractedField.id)).where(ExtractedField.document_id == doc.id))
    parked = doc.status == Status.EM_REVISAO and not has_fields  # PDF que ficou sem leitura (tipo não reconhecido)
    if doc.status != Status.FALHOU and not parked:
        raise HTTPException(409, "Só é possível reprocessar documentos que falharam ou que ficaram sem leitura.")
    transition(session, doc, Status.RECEBIDO, actor=user)
    session.commit()
    queue.enqueue_processing(doc.id)
    return _detail(session, doc)


def get_erp_client() -> ErpClient:
    return make_erp_client(get_settings().erp_url)


ErpDep = Annotated[ErpClient, Depends(get_erp_client)]


def _review_deps(erp: ErpClient) -> Deps:
    s = get_settings()
    return Deps(session_factory=None, erp=erp, company_cnpj=s.company_cnpj)  # type: ignore[arg-type]


@router.get("/{document_id}/paginas/{page}")
def page_image(document_id: UUID, page: int, user: CurrentUser, session: SessionDep) -> Response:
    doc = _get(session, document_id)
    if doc.doc_type not in PDF_TYPES or page < 0:
        raise HTTPException(404, "Página não encontrada.")
    cache = get_settings().upload_dir / "renders" / f"{doc.sha256}-{page}.png"
    if not cache.exists():
        try:
            png = render_page_png(read_original(doc.storage_path), page)
        except (IndexError, FileNotFoundError) as e:
            raise HTTPException(404, "Página não encontrada.") from e
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(png)
    return Response(cache.read_bytes(), media_type="image/png",
                    headers={"Cache-Control": "private, max-age=86400", "X-Content-Type-Options": "nosniff"})


@router.patch("/{document_id}/campos/{name}", response_model=DocumentDetail)
def patch_field(document_id: UUID, name: str, body: FieldIn, user: CurrentUser, session: SessionDep,
                erp: ErpDep) -> DocumentDetail:
    doc = _get(session, document_id, lock=True)
    try:
        correct_field(session, doc, name, body.valor, user, _review_deps(erp))
    except ReviewError as e:
        raise HTTPException(e.status, str(e)) from e
    session.commit()
    return _detail(session, doc)


@router.post("/{document_id}/aprovar", response_model=DocumentDetail)
def approve_document(document_id: UUID, user: CurrentUser, session: SessionDep, erp: ErpDep,
                     queue: EnqueuerDep) -> DocumentDetail:
    doc = _get(session, document_id, lock=True)
    try:
        approve(session, doc, user, _review_deps(erp))
    except ReviewError as e:
        session.commit()  # guarda a revalidação (motivos atualizados) mesmo quando recusa
        raise HTTPException(e.status, str(e)) from e
    session.commit()
    queue.enqueue_processing(doc.id)
    return _detail(session, doc)
