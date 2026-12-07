import uuid
from contextlib import contextmanager
from types import SimpleNamespace

import application.jobs as jobs_module
from application.jobs import OutboxDispatcher
from domain.models import JobType


class _Clock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def monotonic(self) -> float:
        return self.now

    def time(self) -> float:
        return self.now


class _FakeStore:
    def __init__(self) -> None:
        self.created: list[dict] = []
        self.keys: set[str] = set()
        ws = SimpleNamespace(id=uuid.uuid4())
        self.workspaces = SimpleNamespace(list_all=lambda: [ws])
        self.jobs = SimpleNamespace(
            get_by_dedupe_key=lambda key: key if key in self.keys else None,
            create=self._create,
            due_retries=lambda _now: [],
            mark_queued=lambda _ids: None,
        )
        self.outbox = SimpleNamespace(
            add=lambda _job_id, _event: None, claim_pending=lambda _n: [], mark_published=lambda _ids: None
        )

    def _create(self, _ws, job_type, **kw):
        self.keys.add(kw["dedupe_key"])
        self.created.append({"type": job_type, **kw})
        return SimpleNamespace(id=uuid.uuid4())

    def commit(self) -> None:
        pass

    @contextmanager
    def __call__(self):
        yield self


def test_first_reconcile_is_deep_then_quick_until_deep_interval(monkeypatch):
    clock = _Clock()
    monkeypatch.setattr(jobs_module, "time", clock)
    store = _FakeStore()
    d = OutboxDispatcher(store, queue=None, reconcile_interval_seconds=300, deep_reconcile_interval_seconds=3600)

    for _ in range(14):  # 14 ticks, 5 minutes apart
        d.tick()
        clock.now += 300
    deep_flags = [j["payload"]["deep"] for j in store.created]
    assert all(j["type"] is JobType.RECONCILE for j in store.created)
    assert len(deep_flags) == 14
    assert deep_flags[0] is True
    assert deep_flags[1:12] == [False] * 11
    assert deep_flags[12] is True  # 3600 s after the first deep run


def test_schedule_reconcile_is_deduplicated_per_interval(monkeypatch):
    clock = _Clock()
    monkeypatch.setattr(jobs_module, "time", clock)
    store = _FakeStore()
    d = OutboxDispatcher(store, queue=None, reconcile_interval_seconds=300)
    assert d.schedule_reconcile() is True
    assert d.schedule_reconcile() is False
    assert store.created[0]["payload"] == {"deep": True}
