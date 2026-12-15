from sqlalchemy.orm import Session

from lastro.models import ActorType, AuditEvent, Document, Status, User


def record(
    session: Session,
    *,
    event: str,
    document: Document | None = None,
    actor: User | None = None,
    from_status: Status | None = None,
    to_status: Status | None = None,
    data: dict | None = None,
) -> AuditEvent:
    ev = AuditEvent(
        document_id=document.id if document is not None else None,
        actor_type=ActorType.usuario if actor is not None else ActorType.sistema,
        actor_id=actor.id if actor is not None else None,
        event=event,
        from_status=from_status,
        to_status=to_status,
        data=data or {},
    )
    session.add(ev)
    session.flush()
    return ev
