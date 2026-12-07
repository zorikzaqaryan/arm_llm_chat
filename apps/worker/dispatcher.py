"""Outbox dispatcher: publishes pending job events and schedules reconciliation.

Run: python -m worker.dispatcher
"""

from __future__ import annotations

import logging
import signal
import time

from adapters.logging_setup import configure_logging
from adapters.wiring import Container
from application.jobs import OutboxDispatcher

log = logging.getLogger("dispatcher")
_running = True


def _stop(_signum: int, _frame: object) -> None:
    global _running
    _running = False


def main() -> int:
    c = Container()
    configure_logging(c.settings.log_level)
    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)
    dispatcher = OutboxDispatcher(
        c.uow,
        c.job_queue,
        reconcile_interval_seconds=c.settings.reconcile_interval_seconds,
        deep_reconcile_interval_seconds=c.settings.reconcile_deep_interval_seconds,
    )
    log.info("dispatcher started")
    backoff = c.settings.dispatcher_poll_seconds
    while _running:
        try:
            published = dispatcher.tick()
            backoff = c.settings.dispatcher_poll_seconds
            if published:
                log.info("published %d job events", published)
        except Exception:
            log.exception("dispatcher tick failed")
            backoff = min(backoff * 2, 30.0)
        slept = 0.0
        while _running and slept < backoff:
            time.sleep(0.2)
            slept += 0.2
    log.info("dispatcher stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
