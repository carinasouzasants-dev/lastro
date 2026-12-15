from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile

from lastro.auth.deps import CurrentUser, SessionDep
from lastro.config import get_settings
from lastro.ingestion import clean_filename, ingest
from lastro.models import Source
from lastro.pipeline.queue import Enqueuer, get_enqueuer

from .schemas import Accepted, Refused, UploadResult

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
