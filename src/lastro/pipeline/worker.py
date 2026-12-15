import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy.orm import Session

from lastro.erp_sim.client import ErpClient, ErpUnavailable, make_erp_client
from lastro.llm.provider import LlmProvider, LlmUnavailable
from lastro.llm.recorder import get_provider
from lastro.models import Document, Status
from lastro.pipeline import stages
from lastro.states import ALLOWED, transition

log = logging.getLogger(__name__)

UNEXPECTED = "Erro inesperado no processamento. Detalhes na auditoria."
ERP_GAVE_UP = "ERP indisponível depois de 3 tentativas."
LLM_GAVE_UP = "O modelo ficou indisponível depois de 3 tentativas."


@dataclass
class Deps:
    session_factory: Callable[[], AbstractContextManager[Session]]
    erp: ErpClient
    company_cnpj: str
    today: date | None = None
    llm: LlmProvider | None = None


def default_deps() -> Deps:
    from lastro.config import get_settings
    from lastro.db import SessionLocal

    s = get_settings()
    return Deps(session_factory=SessionLocal, erp=make_erp_client(s.erp_url), company_cnpj=s.company_cnpj,
                llm=get_provider(s))


def _load(session: Session, document_id: str) -> Document | None:
    try:
        uid = UUID(document_id)
    except ValueError:
        return None
    return session.get(Document, uid, with_for_update=True, populate_existing=True)


def process_document(document_id: str, *, deps: Deps | None = None) -> None:
    deps = deps or default_deps()
    with deps.session_factory() as session:
        doc = _load(session, document_id)
        if doc is None:
            log.warning("documento %s não existe; nada a fazer", document_id)
            return
        while (stage := stages.STAGES.get(doc.status)) is not None:
            # Cada etapa começa com o documento relido e travado: outro worker ou uma ação na tela
            # espera, em vez de agir sobre um estado velho.
            before = doc.status
            try:
                stage(session, doc, deps)
                session.commit()
            except (ErpUnavailable, LlmUnavailable):
                session.rollback()
                raise  # o RQ tenta de novo; o documento continua no estado em que estava
            except Exception as e:
                log.exception("falha ao processar %s em %s", document_id, before)
                session.rollback()
                doc = _load(session, document_id)
                if doc is not None and Status.FALHOU in ALLOWED[doc.status]:
                    transition(session, doc, Status.FALHOU, reason=UNEXPECTED,
                               data={"erro": type(e).__name__, "etapa": before.value})
                    session.commit()
                return
            if doc.status == before:  # proteção: etapa que não avançou não pode girar para sempre
                return
            doc = _load(session, document_id)
            if doc is None:
                return


def mark_failed_after_retries(document_id: str, exc: BaseException | None, *, deps: Deps | None = None) -> None:
    deps = deps or default_deps()
    with deps.session_factory() as session:
        doc = _load(session, document_id)
        if doc is None or Status.FALHOU not in ALLOWED[doc.status]:
            return
        if isinstance(exc, LlmUnavailable) and Status.EM_REVISAO in ALLOWED[doc.status]:
            # Uma pessoa ainda pode digitar os campos: revisão, não falha.
            transition(session, doc, Status.EM_REVISAO, reason=LLM_GAVE_UP)
            session.commit()
            return
        reason = ERP_GAVE_UP if isinstance(exc, ErpUnavailable) else UNEXPECTED
        transition(session, doc, Status.FALHOU, reason=reason,
                   data={"erro": type(exc).__name__ if exc else None})
        session.commit()


def on_failure(job, connection, exc_type, exc_value, traceback) -> None:
    """Chamado pelo RQ a cada falha. Só age quando não restam novas tentativas."""
    if job.retries_left:
        return
    mark_failed_after_retries(job.args[0], exc_value)
