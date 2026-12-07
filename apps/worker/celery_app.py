"""Celery entrypoint. Tasks carry only job IDs; the runner loads scope/state from PostgreSQL.

Start (ingest/OCR queue):      celery -A worker.celery_app worker -Q ingest -c 1
Start (maintenance queue):     celery -A worker.celery_app worker -Q maintenance -c 1
"""

from __future__ import annotations

import os
from uuid import UUID

from celery.signals import worker_process_init

from adapters.celery_queue import TASK_NAME, make_celery
from adapters.logging_setup import configure_logging, job_id_var
from adapters.settings import get_settings
from adapters.wiring import Container

settings = get_settings()
app = make_celery(settings.redis_url.get_secret_value())
_container: Container | None = None
WITH_EXTRACTION = os.environ.get("WORKER_ROLE", "ingest") == "ingest"


@worker_process_init.connect
def _init(**_kwargs: object) -> None:
    global _container
    configure_logging(settings.log_level)
    _container = Container(settings)


def _runner() -> object:
    global _container
    if _container is None:
        configure_logging(settings.log_level)
        _container = Container(settings)
    return _container.job_runner(with_extraction=WITH_EXTRACTION)


@app.task(name=TASK_NAME, acks_late=True, reject_on_worker_lost=True, ignore_result=True)
def run_job(job_id: str) -> str | None:
    token = job_id_var.set(job_id)
    try:
        status = _runner().run(UUID(job_id))  # type: ignore[attr-defined]
        return status.value if status is not None else None
    finally:
        job_id_var.reset(token)
