"""Helpers shared by integration, security and e2e tests."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from adapters.wiring import Container
from application.jobs import OutboxDispatcher
from domain.models import Principal
from domain.permissions import Role

PASSWORD = "correct-horse-battery-1"


def bootstrap(c: Container, workspace: str = "WS") -> tuple[uuid.UUID, Principal]:
    ws_id, _ = c.admin.bootstrap_manager(
        workspace_name=workspace,
        username=f"mgr-{workspace.lower()}",
        password=PASSWORD,
        storage_quota_bytes=10 * 1024**3,
    )
    return ws_id, login(c, f"mgr-{workspace.lower()}")


def login(c: Container, username: str, password: str = PASSWORD) -> Principal:
    issued = c.auth.login(username, password, workspace_id=None, client_key="test")
    return c.auth.authenticate(issued.token)


def add_user(c: Container, manager: Principal, username: str, role: Role = Role.CLIENT) -> Principal:
    _created, temp = c.admin.create_user(manager, username, None, role)
    principal = login(c, username, temp)
    c.auth.change_password(principal, temp, PASSWORD)
    return login(c, username)


def add_workspace_manager(c: Container, workspace: str) -> Principal:
    """Second workspace + manager created directly (bootstrap only works once)."""
    with c.uow() as uow:
        ws = uow.workspaces.create(workspace, 10 * 1024**3)
        user = uow.users.create(f"mgr-{workspace.lower()}", None, c.hasher.hash(PASSWORD), False)
        uow.memberships.add(ws.id, user.id, Role.MANAGER)
        uow.commit()
    return login(c, f"mgr-{workspace.lower()}")


def drain_jobs(c: Container, max_rounds: int = 20) -> list[Any]:
    """Dispatch outbox events and execute jobs synchronously with the real runner."""
    dispatcher = OutboxDispatcher(c.uow, c.job_queue, reconcile_interval_seconds=10**9)
    dispatcher._last_reconcile = float("inf")  # reconciliation is triggered explicitly by tests
    runner = c.job_runner(with_extraction=True)
    statuses: list[Any] = []
    for _ in range(max_rounds):
        dispatcher.tick()
        pending = list(c.job_queue.published)
        c.job_queue.published.clear()
        if not pending:
            break
        for job_id, _type in pending:
            statuses.append(runner.run(job_id))
    return statuses


def upload(c: Container, principal: Principal, kb_id: uuid.UUID, path: Path, name: str | None = None) -> Any:
    with path.open("rb") as fh:
        return c.documents.upload(principal, kb_id, name or path.name, fh)


def ask(
    c: Container,
    principal: Principal,
    conversation_id: uuid.UUID,
    question: str,
    key: uuid.UUID | None = None,
    **kw: Any,
) -> list[tuple[str, dict[str, Any]]]:
    events: list[tuple[str, dict[str, Any]]] = []
    c.chat.ask(
        principal,
        conversation_id,
        question,
        key or uuid.uuid4(),
        kb_ids=kw.get("kb_ids"),
        document_ids=kw.get("document_ids"),
        emit=lambda t, d: events.append((t, dict(d))),
    )
    return events


def answer_of(events: list[tuple[str, dict[str, Any]]]) -> Any:
    return next(d["message"] for t, d in events if t == "answer")
