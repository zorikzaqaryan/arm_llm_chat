"""Resource authorization: computes readable knowledge bases and the immutable AuthorizedScope.

Policy (spec 5.1): managers read every *active* KB in their own workspace (explicit policy, not a
bypass); clients read only KBs explicitly granted to them. Nothing here is decided by the LLM.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from uuid import UUID

from domain.errors import Forbidden, NotFound
from domain.models import AuthorizedScope, Principal
from domain.permissions import Permission
from domain.ports import UnitOfWork, UnitOfWorkFactory
from domain.records import DocumentRecord


def readable_kb_ids(uow: UnitOfWork, principal: Principal) -> frozenset[UUID]:
    active = uow.kbs.active_ids(principal.workspace_id)
    if principal.can(Permission.KB_READ_ALL):
        return active
    if principal.can(Permission.KB_READ_GRANTED):
        return uow.grants.granted_kb_ids(principal.workspace_id, principal.user_id) & active
    return frozenset()


def require(principal: Principal, permission: Permission) -> None:
    if not principal.can(permission):
        raise Forbidden()


@dataclass(frozen=True, slots=True)
class SourceReadability:
    readable_documents: frozenset[UUID]
    current_versions: dict[UUID, UUID]


class PolicyAuthorizationService:
    def __init__(self, uow: UnitOfWorkFactory) -> None:
        self.uow = uow

    def resolve_scope(
        self,
        principal: Principal,
        requested_kb_ids: Sequence[UUID] | None = None,
        document_ids: Sequence[UUID] | None = None,
    ) -> AuthorizedScope:
        with self.uow() as uow:
            return self.resolve_scope_in(uow, principal, requested_kb_ids, document_ids)

    @staticmethod
    def resolve_scope_in(
        uow: UnitOfWork,
        principal: Principal,
        requested_kb_ids: Sequence[UUID] | None = None,
        document_ids: Sequence[UUID] | None = None,
    ) -> AuthorizedScope:
        workspace = uow.workspaces.get(principal.workspace_id)
        if workspace is None:
            raise NotFound()
        # Read the revision before the grants: a concurrent ACL change then shows up as a
        # revision mismatch at final release time.
        revision = workspace.auth_revision
        readable = readable_kb_ids(uow, principal)
        if requested_kb_ids is not None:
            requested = frozenset(requested_kb_ids)
            if not requested <= readable:
                raise NotFound("Գիտելիքների բազան չի գտնվել։", code="knowledge_base_not_found")
            kb_ids = requested
        else:
            kb_ids = readable
        docs: frozenset[UUID] | None = None
        if document_ids is not None:
            wanted = frozenset(document_ids)
            found = uow.documents.get_many(principal.workspace_id, list(wanted))
            ok = {d.id for d in found if d.deleted_at is None and d.knowledge_base_id in kb_ids}
            if ok != wanted:
                raise NotFound("Փաստաթուղթը չի գտնվել։", code="document_not_found")
            docs = wanted
        return AuthorizedScope(
            workspace_id=principal.workspace_id,
            user_id=principal.user_id,
            knowledge_base_ids=kb_ids,
            auth_revision=revision,
            document_ids=docs,
        )

    @staticmethod
    def readable_document(uow: UnitOfWork, principal: Principal, document_id: UUID) -> DocumentRecord:
        """Load a document only if readable; otherwise NotFound (no existence disclosure)."""
        doc = uow.documents.get(principal.workspace_id, document_id)
        if doc is None or doc.deleted_at is not None or doc.knowledge_base_id not in readable_kb_ids(uow, principal):
            raise NotFound("Փաստաթուղթը չի գտնվել։", code="document_not_found")
        return doc

    @staticmethod
    def source_readability(uow: UnitOfWork, principal: Principal, document_ids: Iterable[UUID]) -> SourceReadability:
        ids = list(dict.fromkeys(document_ids))
        readable = readable_kb_ids(uow, principal)
        docs = uow.documents.get_many(principal.workspace_id, ids)
        ok = frozenset(d.id for d in docs if d.deleted_at is None and d.knowledge_base_id in readable)
        current = {d.id: d.current_version_id for d in docs if d.current_version_id is not None}
        return SourceReadability(readable_documents=ok, current_versions=current)
