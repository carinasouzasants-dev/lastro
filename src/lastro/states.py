from sqlalchemy.orm import Session

from lastro.audit import record
from lastro.models import Document, Status, User

S = Status

_FLOW: dict[Status, set[Status]] = {
    S.RECEBIDO: {S.LIDO},
    S.LIDO: {S.CLASSIFICADO},
    S.CLASSIFICADO: {S.EXTRAIDO, S.EM_REVISAO},
    S.EXTRAIDO: {S.VALIDADO},
    S.VALIDADO: {S.CONFERIDO},
    S.CONFERIDO: {S.PRONTO, S.EM_REVISAO, S.AGUARDANDO_APROVACAO},
    S.EM_REVISAO: {S.APROVADO, S.AGUARDANDO_APROVACAO, S.RECEBIDO},
    S.AGUARDANDO_APROVACAO: {S.APROVADO, S.EM_REVISAO},
    S.PRONTO: {S.LANCADO},
    S.APROVADO: {S.LANCADO},
    S.FALHOU: {S.RECEBIDO},
}
_FINAL = {S.LANCADO, S.DESCARTADO}

ALLOWED: dict[Status, frozenset[Status]] = {}
for _st in Status:
    nexts = set(_FLOW.get(_st, set()))
    if _st not in _FINAL:
        nexts |= {S.DESCARTADO}
        if _st is not S.FALHOU:
            nexts |= {S.FALHOU}
    ALLOWED[_st] = frozenset(nexts)


class InvalidTransition(Exception):
    pass


def transition(
    session: Session,
    document: Document,
    to: Status,
    *,
    actor: User | None = None,
    reason: str | None = None,
    data: dict | None = None,
) -> None:
    current = document.status
    if to not in ALLOWED[current]:
        raise InvalidTransition(f"{current} não pode ir para {to}")
    document.status = to
    document.status_reason = reason
    payload = dict(data or {})
    if reason:
        payload["motivo"] = reason
    record(session, event="transicao", document=document, actor=actor,
           from_status=current, to_status=to, data=payload)
