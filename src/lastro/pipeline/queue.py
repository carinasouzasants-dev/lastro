from typing import Protocol
from uuid import UUID

from redis import Redis
from rq import Callback, Queue, Retry

from lastro.config import get_settings

QUEUE_NAME = "documentos"


class Enqueuer(Protocol):
    def enqueue_processing(self, document_id: UUID) -> None: ...


class RqEnqueuer:
    def __init__(self, redis_url: str) -> None:
        self.queue = Queue(QUEUE_NAME, connection=Redis.from_url(redis_url))

    def enqueue_processing(self, document_id: UUID) -> None:
        self.queue.enqueue(
            "lastro.pipeline.worker.process_document", str(document_id),
            retry=Retry(max=3, interval=[10, 30, 60]),
            on_failure=Callback("lastro.pipeline.worker.on_failure"),
            job_timeout=300,
        )


_enqueuer: RqEnqueuer | None = None


def get_enqueuer() -> Enqueuer:
    global _enqueuer
    if _enqueuer is None:
        _enqueuer = RqEnqueuer(get_settings().redis_url)
    return _enqueuer


def enqueue_processing(document_id: UUID) -> None:
    get_enqueuer().enqueue_processing(document_id)
