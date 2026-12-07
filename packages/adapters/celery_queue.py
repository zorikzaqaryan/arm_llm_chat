"""Celery transport for job IDs. Tasks carry only job IDs; workers load scope from PostgreSQL."""

from __future__ import annotations

from uuid import UUID

from celery import Celery

from domain.errors import TransientJobError
from domain.models import JobType

INGEST_QUEUE = "ingest"
MAINTENANCE_QUEUE = "maintenance"
TASK_NAME = "armchat.run_job"

QUEUE_FOR_TYPE = {
    JobType.INGEST_VERSION: INGEST_QUEUE,
    JobType.CLEANUP_VERSION: MAINTENANCE_QUEUE,
    JobType.PURGE_DOCUMENT: MAINTENANCE_QUEUE,
    JobType.RECONCILE: MAINTENANCE_QUEUE,
}


def make_celery(broker_url: str) -> Celery:
    app = Celery("armchat", broker=broker_url)
    app.conf.update(
        task_serializer="json",
        accept_content=["json"],
        result_backend=None,
        task_ignore_result=True,
        task_acks_late=True,  # tasks are idempotent (leases + deterministic upserts)
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,
        broker_connection_retry_on_startup=True,
        broker_transport_options={"visibility_timeout": 3600},
        task_default_queue=MAINTENANCE_QUEUE,
        worker_hijack_root_logger=False,
        worker_send_task_events=False,
    )
    return app


class CeleryJobQueue:
    def __init__(self, app: Celery) -> None:
        self.app = app

    def publish(self, job_id: UUID, job_type: JobType) -> None:
        try:
            self.app.send_task(TASK_NAME, args=[str(job_id)], queue=QUEUE_FOR_TYPE[job_type], retry=False)
        except Exception as exc:
            raise TransientJobError(f"queue publish failed: {type(exc).__name__}") from exc
