"""PostgreSQL repository implementations (SQLAlchemy Core). Vendor types stay in this module."""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import and_, delete, func, insert, literal, or_, select, text, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Connection, Row

from adapters.db import tables as t
from domain.errors import LeaseLost
from domain.models import (
    AuthorizedScope,
    ChunkDraft,
    EmbeddingProfile,
    ExtractedPage,
    ExtractionStatus,
    IndexStatus,
    Job,
    JobStatus,
    JobType,
    Lease,
    PageMethod,
    Passage,
)
from domain.permissions import Role
from domain.records import (
    ChatRunRecord,
    ChunkRecord,
    ConversationRecord,
    DocumentRecord,
    GrantRecord,
    KnowledgeBaseRecord,
    MembershipRecord,
    MessageRecord,
    MessageSourceRecord,
    PageRecord,
    RunTimingRecord,
    SessionRecord,
    UserRecord,
    VersionRecord,
    WorkspaceRecord,
)


def _now() -> datetime:
    return datetime.now(UTC)


def _uuids(values: Sequence[Any]) -> tuple[UUID, ...]:
    return tuple(UUID(str(v)) for v in values)


class _Repo:
    def __init__(self, conn: Connection) -> None:
        self.c = conn


# =========================================================================== identity


def _ws(row: Row[Any]) -> WorkspaceRecord:
    return WorkspaceRecord(
        id=row.id,
        name=row.name,
        auth_revision=row.auth_revision,
        active_embedding_profile_id=row.active_embedding_profile_id,
        storage_quota_bytes=row.storage_quota_bytes,
    )


class WorkspaceRepo(_Repo):
    def get(self, workspace_id: UUID) -> WorkspaceRecord | None:
        row = self.c.execute(select(t.workspaces).where(t.workspaces.c.id == workspace_id)).first()
        return _ws(row) if row else None

    def get_by_name(self, name: str) -> WorkspaceRecord | None:
        row = self.c.execute(select(t.workspaces).where(t.workspaces.c.name == name)).first()
        return _ws(row) if row else None

    def create(self, name: str, storage_quota_bytes: int) -> WorkspaceRecord:
        row = self.c.execute(
            insert(t.workspaces)
            .values(id=uuid.uuid4(), name=name, storage_quota_bytes=storage_quota_bytes, created_at=_now())
            .returning(t.workspaces)
        ).one()
        return _ws(row)

    def bump_revision(self, workspace_id: UUID) -> int:
        return int(
            self.c.execute(
                update(t.workspaces)
                .where(t.workspaces.c.id == workspace_id)
                .values(auth_revision=t.workspaces.c.auth_revision + 1)
                .returning(t.workspaces.c.auth_revision)
            ).scalar_one()
        )

    def set_active_profile(self, workspace_id: UUID, profile_id: UUID) -> None:
        self.c.execute(
            update(t.workspaces).where(t.workspaces.c.id == workspace_id).values(active_embedding_profile_id=profile_id)
        )

    def count(self) -> int:
        return int(self.c.execute(select(func.count()).select_from(t.workspaces)).scalar_one())

    def list_all(self) -> list[WorkspaceRecord]:
        return [_ws(r) for r in self.c.execute(select(t.workspaces).order_by(t.workspaces.c.created_at))]

    def storage_used_bytes(self, workspace_id: UUID) -> int:
        # Count each blob once (versions of a reindex share the same blob).
        q = text(
            "SELECT coalesce(sum(size_bytes), 0) FROM (SELECT DISTINCT blob_key, size_bytes "
            "FROM document_versions WHERE workspace_id = :ws) b"
        )
        return int(self.c.execute(q, {"ws": workspace_id}).scalar_one())


def _user(row: Row[Any]) -> UserRecord:
    return UserRecord(
        id=row.id,
        username=row.username,
        email=row.email,
        password_hash=row.password_hash,
        is_active=row.is_active,
        must_change_password=row.must_change_password,
        created_at=row.created_at,
    )


class UserRepo(_Repo):
    def get(self, user_id: UUID) -> UserRecord | None:
        row = self.c.execute(select(t.users).where(t.users.c.id == user_id)).first()
        return _user(row) if row else None

    def get_by_username(self, username: str) -> UserRecord | None:
        row = self.c.execute(select(t.users).where(func.lower(t.users.c.username) == username.strip().lower())).first()
        return _user(row) if row else None

    def create(self, username: str, email: str | None, password_hash: str, must_change_password: bool) -> UserRecord:
        now = _now()
        row = self.c.execute(
            insert(t.users)
            .values(
                id=uuid.uuid4(),
                username=username.strip(),
                email=email,
                password_hash=password_hash,
                is_active=True,
                must_change_password=must_change_password,
                created_at=now,
                updated_at=now,
            )
            .returning(t.users)
        ).one()
        return _user(row)

    def update(self, user_id: UUID, **fields: Any) -> None:
        allowed = {"password_hash", "is_active", "must_change_password", "email"}
        values = {k: v for k, v in fields.items() if k in allowed}
        if values:
            self.c.execute(update(t.users).where(t.users.c.id == user_id).values(**values, updated_at=_now()))

    def list_in_workspace(
        self, workspace_id: UUID, offset: int, limit: int
    ) -> list[tuple[UserRecord, MembershipRecord]]:
        m = t.workspace_memberships
        rows = self.c.execute(
            select(t.users, m.c.role)
            .join(m, m.c.user_id == t.users.c.id)
            .where(m.c.workspace_id == workspace_id)
            .order_by(func.lower(t.users.c.username))
            .offset(offset)
            .limit(limit)
        )
        return [(_user(r), MembershipRecord(workspace_id, r.id, Role(r.role))) for r in rows]


class MembershipRepo(_Repo):
    def get(self, workspace_id: UUID, user_id: UUID) -> MembershipRecord | None:
        m = t.workspace_memberships
        row = self.c.execute(select(m).where(m.c.workspace_id == workspace_id, m.c.user_id == user_id)).first()
        return MembershipRecord(row.workspace_id, row.user_id, Role(row.role)) if row else None

    def add(self, workspace_id: UUID, user_id: UUID, role: Role) -> MembershipRecord:
        self.c.execute(
            insert(t.workspace_memberships).values(
                workspace_id=workspace_id, user_id=user_id, role=role.value, created_at=_now()
            )
        )
        return MembershipRecord(workspace_id, user_id, role)

    def set_role(self, workspace_id: UUID, user_id: UUID, role: Role) -> None:
        m = t.workspace_memberships
        self.c.execute(
            update(m).where(m.c.workspace_id == workspace_id, m.c.user_id == user_id).values(role=role.value)
        )

    def list_for_user(self, user_id: UUID) -> list[MembershipRecord]:
        m = t.workspace_memberships
        rows = self.c.execute(select(m).where(m.c.user_id == user_id).order_by(m.c.created_at))
        return [MembershipRecord(r.workspace_id, r.user_id, Role(r.role)) for r in rows]


def _session(row: Row[Any]) -> SessionRecord:
    return SessionRecord(
        id=row.id,
        user_id=row.user_id,
        workspace_id=row.workspace_id,
        expires_at=row.expires_at,
        revoked_at=row.revoked_at,
        created_at=row.created_at,
    )


class SessionRepo(_Repo):
    def create(
        self, user_id: UUID, workspace_id: UUID, token_digest: bytes, expires_at: datetime, client_context: str
    ) -> SessionRecord:
        row = self.c.execute(
            insert(t.auth_sessions)
            .values(
                id=uuid.uuid4(),
                token_digest=token_digest,
                user_id=user_id,
                workspace_id=workspace_id,
                client_context=client_context[:200],
                created_at=_now(),
                expires_at=expires_at,
            )
            .returning(t.auth_sessions)
        ).one()
        return _session(row)

    def get_by_digest(self, token_digest: bytes) -> SessionRecord | None:
        row = self.c.execute(select(t.auth_sessions).where(t.auth_sessions.c.token_digest == token_digest)).first()
        return _session(row) if row else None

    def revoke(self, session_id: UUID) -> None:
        s = t.auth_sessions
        self.c.execute(update(s).where(s.c.id == session_id, s.c.revoked_at.is_(None)).values(revoked_at=_now()))

    def revoke_all_for_user(self, user_id: UUID) -> int:
        s = t.auth_sessions
        res = self.c.execute(
            update(s).where(s.c.user_id == user_id, s.c.revoked_at.is_(None)).values(revoked_at=_now())
        )
        return int(res.rowcount or 0)

    def prune_ended(self, ended_before: datetime) -> int:
        """Delete sessions that expired or were revoked before the cutoff (they can never authenticate)."""
        s = t.auth_sessions
        res = self.c.execute(delete(s).where(or_(s.c.expires_at < ended_before, s.c.revoked_at < ended_before)))
        return int(res.rowcount or 0)


# =========================================================================== KBs and grants


def _kb(row: Row[Any]) -> KnowledgeBaseRecord:
    return KnowledgeBaseRecord(
        id=row.id,
        workspace_id=row.workspace_id,
        title=row.title,
        description=row.description,
        status=row.status,
        created_at=row.created_at,
    )


class KnowledgeBaseRepo(_Repo):
    def get(self, workspace_id: UUID, kb_id: UUID) -> KnowledgeBaseRecord | None:
        k = t.knowledge_bases
        row = self.c.execute(select(k).where(k.c.workspace_id == workspace_id, k.c.id == kb_id)).first()
        return _kb(row) if row else None

    def list(self, workspace_id: UUID, kb_ids: frozenset[UUID] | None) -> list[KnowledgeBaseRecord]:
        k = t.knowledge_bases
        q = select(k).where(k.c.workspace_id == workspace_id)
        if kb_ids is not None:
            if not kb_ids:
                return []
            q = q.where(k.c.id.in_(list(kb_ids)))
        return [_kb(r) for r in self.c.execute(q.order_by(k.c.title))]

    def active_ids(self, workspace_id: UUID) -> frozenset[UUID]:
        k = t.knowledge_bases
        rows = self.c.execute(select(k.c.id).where(k.c.workspace_id == workspace_id, k.c.status == "active"))
        return frozenset(r.id for r in rows)

    def create(self, workspace_id: UUID, title: str, description: str) -> KnowledgeBaseRecord:
        now = _now()
        row = self.c.execute(
            insert(t.knowledge_bases)
            .values(
                id=uuid.uuid4(),
                workspace_id=workspace_id,
                title=title.strip(),
                description=description,
                status="active",
                created_at=now,
                updated_at=now,
            )
            .returning(t.knowledge_bases)
        ).one()
        return _kb(row)

    def update(self, workspace_id: UUID, kb_id: UUID, **fields: Any) -> None:
        allowed = {"title", "description", "status"}
        values = {k: v for k, v in fields.items() if k in allowed and v is not None}
        if values:
            k = t.knowledge_bases
            self.c.execute(
                update(k).where(k.c.workspace_id == workspace_id, k.c.id == kb_id).values(**values, updated_at=_now())
            )


class GrantRepo(_Repo):
    def granted_kb_ids(self, workspace_id: UUID, user_id: UUID) -> frozenset[UUID]:
        g = t.kb_grants
        rows = self.c.execute(
            select(g.c.knowledge_base_id).where(
                g.c.workspace_id == workspace_id, g.c.user_id == user_id, g.c.permission == "read"
            )
        )
        return frozenset(r.knowledge_base_id for r in rows)

    def list_for_kb(self, workspace_id: UUID, kb_id: UUID) -> list[GrantRecord]:
        g = t.kb_grants
        rows = self.c.execute(select(g).where(g.c.workspace_id == workspace_id, g.c.knowledge_base_id == kb_id))
        return [GrantRecord(r.knowledge_base_id, r.user_id, r.permission, r.created_at) for r in rows]

    def list_for_user(self, workspace_id: UUID, user_id: UUID) -> list[GrantRecord]:
        g = t.kb_grants
        rows = self.c.execute(select(g).where(g.c.workspace_id == workspace_id, g.c.user_id == user_id))
        return [GrantRecord(r.knowledge_base_id, r.user_id, r.permission, r.created_at) for r in rows]

    def upsert(self, workspace_id: UUID, kb_id: UUID, user_id: UUID, permission: str, granted_by: UUID) -> bool:
        stmt = (
            pg_insert(t.kb_grants)
            .values(
                workspace_id=workspace_id,
                knowledge_base_id=kb_id,
                user_id=user_id,
                permission=permission,
                granted_by=granted_by,
                created_at=_now(),
            )
            .on_conflict_do_nothing(index_elements=["knowledge_base_id", "user_id"])
        )
        return bool(self.c.execute(stmt).rowcount)

    def delete(self, workspace_id: UUID, kb_id: UUID, user_id: UUID) -> bool:
        g = t.kb_grants
        res = self.c.execute(
            delete(g).where(g.c.workspace_id == workspace_id, g.c.knowledge_base_id == kb_id, g.c.user_id == user_id)
        )
        return bool(res.rowcount)


# =========================================================================== documents


def _doc(row: Row[Any]) -> DocumentRecord:
    return DocumentRecord(
        id=row.id,
        workspace_id=row.workspace_id,
        knowledge_base_id=row.knowledge_base_id,
        display_name=row.display_name,
        current_version_id=row.current_version_id,
        latest_version_id=row.latest_version_id,
        deleted_at=row.deleted_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _version(row: Row[Any]) -> VersionRecord:
    return VersionRecord(
        id=row.id,
        workspace_id=row.workspace_id,
        document_id=row.document_id,
        version_number=row.version_number,
        checksum_sha256=row.checksum_sha256,
        blob_key=row.blob_key,
        mime_type=row.mime_type,
        size_bytes=row.size_bytes,
        page_count=row.page_count,
        extraction_status=ExtractionStatus(row.extraction_status),
        index_status=IndexStatus(row.index_status),
        processing_revision=row.processing_revision,
        processing_fingerprint=row.processing_fingerprint,
        needs_review=row.needs_review,
        review_acknowledged=row.review_acknowledged_at is not None,
        artifact_key=row.artifact_key,
        error_code=row.error_code,
        error_message=row.error_message,
        created_at=row.created_at,
        published_at=row.published_at,
        normalized_text_sha256=row.normalized_text_sha256,
        duplicate_of_document_id=row.duplicate_of_document_id,
    )


class DocumentRepo(_Repo):
    def create(self, workspace_id: UUID, kb_id: UUID, display_name: str, created_by: UUID) -> DocumentRecord:
        now = _now()
        row = self.c.execute(
            insert(t.documents)
            .values(
                id=uuid.uuid4(),
                workspace_id=workspace_id,
                knowledge_base_id=kb_id,
                display_name=display_name,
                created_by=created_by,
                created_at=now,
                updated_at=now,
            )
            .returning(t.documents)
        ).one()
        return _doc(row)

    def get(self, workspace_id: UUID, document_id: UUID, *, for_update: bool = False) -> DocumentRecord | None:
        d = t.documents
        q = select(d).where(d.c.workspace_id == workspace_id, d.c.id == document_id)
        if for_update:
            q = q.with_for_update()
        row = self.c.execute(q).first()
        return _doc(row) if row else None

    def get_many(self, workspace_id: UUID, document_ids: Sequence[UUID]) -> list[DocumentRecord]:
        if not document_ids:
            return []
        d = t.documents
        rows = self.c.execute(select(d).where(d.c.workspace_id == workspace_id, d.c.id.in_(list(document_ids))))
        return [_doc(r) for r in rows]

    def list(
        self, workspace_id: UUID, kb_ids: frozenset[UUID], offset: int, limit: int
    ) -> tuple[list[DocumentRecord], int]:
        if not kb_ids:
            return [], 0
        d = t.documents
        cond = and_(d.c.workspace_id == workspace_id, d.c.knowledge_base_id.in_(list(kb_ids)), d.c.deleted_at.is_(None))
        total = int(self.c.execute(select(func.count()).select_from(d).where(cond)).scalar_one())
        rows = self.c.execute(select(d).where(cond).order_by(d.c.updated_at.desc()).offset(offset).limit(limit))
        return [_doc(r) for r in rows], total

    def set_current_version(self, document_id: UUID, version_id: UUID) -> None:
        d = t.documents
        self.c.execute(update(d).where(d.c.id == document_id).values(current_version_id=version_id, updated_at=_now()))

    def set_latest_version(self, document_id: UUID, version_id: UUID) -> None:
        d = t.documents
        self.c.execute(update(d).where(d.c.id == document_id).values(latest_version_id=version_id, updated_at=_now()))

    def tombstone(self, document_id: UUID) -> None:
        d = t.documents
        self.c.execute(
            update(d)
            .where(d.c.id == document_id, d.c.deleted_at.is_(None))
            .values(deleted_at=_now(), updated_at=_now())
        )

    def hard_delete(self, document_id: UUID) -> None:
        d = t.documents
        self.c.execute(update(d).where(d.c.id == document_id).values(current_version_id=None, latest_version_id=None))
        self.c.execute(delete(d).where(d.c.id == document_id, d.c.deleted_at.is_not(None)))

    def find_duplicate(
        self, workspace_id: UUID, kb_id: UUID, checksum: str, fingerprint: str | None
    ) -> tuple[DocumentRecord, VersionRecord] | None:
        d, v = t.documents, t.document_versions
        row = self.c.execute(
            select(d.c.id.label("doc_id"), v.c.id.label("ver_id"))
            .join(v, v.c.document_id == d.c.id)
            .where(
                d.c.workspace_id == workspace_id,
                d.c.knowledge_base_id == kb_id,
                d.c.deleted_at.is_(None),
                v.c.checksum_sha256 == checksum,
                v.c.processing_fingerprint == fingerprint if fingerprint is not None else True,
                v.c.index_status.in_(["pending", "indexing", "published", "duplicate"]),
                v.c.extraction_status != "failed",
            )
            .order_by(v.c.created_at.desc())
            .limit(1)
        ).first()
        if not row:
            return None
        doc = self.get(workspace_id, row.doc_id)
        ver = VersionRepo(self.c).get(row.ver_id)
        return (doc, ver) if doc and ver else None

    def list_deleted(self, older_than: datetime) -> list[DocumentRecord]:
        d = t.documents
        rows = self.c.execute(select(d).where(d.c.deleted_at.is_not(None), d.c.deleted_at <= older_than))
        return [_doc(r) for r in rows]


class VersionRepo(_Repo):
    def create(
        self,
        workspace_id: UUID,
        document_id: UUID,
        checksum: str,
        blob_key: str,
        mime_type: str,
        size_bytes: int,
        processing_revision: int,
        processing_fingerprint: str,
    ) -> VersionRecord:
        v = t.document_versions
        number = int(
            self.c.execute(
                select(func.coalesce(func.max(v.c.version_number), 0) + 1).where(v.c.document_id == document_id)
            ).scalar_one()
        )
        row = self.c.execute(
            insert(v)
            .values(
                id=uuid.uuid4(),
                workspace_id=workspace_id,
                document_id=document_id,
                version_number=number,
                checksum_sha256=checksum,
                blob_key=blob_key,
                mime_type=mime_type,
                size_bytes=size_bytes,
                extraction_status="pending",
                index_status="pending",
                processing_revision=processing_revision,
                processing_fingerprint=processing_fingerprint,
                needs_review=False,
                created_at=_now(),
            )
            .returning(v)
        ).one()
        return _version(row)

    def get(self, version_id: UUID) -> VersionRecord | None:
        row = self.c.execute(select(t.document_versions).where(t.document_versions.c.id == version_id)).first()
        return _version(row) if row else None

    def list_for_document(self, document_id: UUID) -> list[VersionRecord]:
        v = t.document_versions
        rows = self.c.execute(select(v).where(v.c.document_id == document_id).order_by(v.c.version_number))
        return [_version(r) for r in rows]

    def update(self, version_id: UUID, **fields: Any) -> None:
        allowed = {
            "page_count",
            "extraction_status",
            "index_status",
            "needs_review",
            "review_acknowledged_by",
            "review_acknowledged_at",
            "artifact_key",
            "error_code",
            "error_message",
            "published_at",
            "superseded_at",
            "duplicate_of_document_id",
        }
        values = {k: (v.value if hasattr(v, "value") else v) for k, v in fields.items() if k in allowed}
        if values:
            self.c.execute(update(t.document_versions).where(t.document_versions.c.id == version_id).values(**values))

    def claim_text(self, version_id: UUID, text_sha256: str) -> UUID | None:
        """Record the version's text hash. Returns the document that already holds this text in the same
        knowledge base, or None if this version is now its holder.

        The advisory lock serializes workers that finish identical texts at the same time: the first one
        to commit is the original."""
        self.c.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:h, 0))"), {"h": text_sha256})
        v = t.document_versions
        self.c.execute(update(v).where(v.c.id == version_id).values(normalized_text_sha256=text_sha256))
        row = self.c.execute(
            text(
                "SELECT d.id FROM document_versions own JOIN documents od ON od.id = own.document_id "
                "JOIN documents d ON d.knowledge_base_id = od.knowledge_base_id AND d.id <> od.id "
                "AND d.deleted_at IS NULL "
                "JOIN document_versions v ON v.document_id = d.id AND v.normalized_text_sha256 = :h "
                "WHERE own.id = :id AND (d.current_version_id = v.id OR v.index_status = 'indexing') "
                "ORDER BY v.created_at LIMIT 1"
            ),
            {"h": text_sha256, "id": version_id},
        ).first()
        return row.id if row else None

    def duplicates_of(self, document_id: UUID) -> list[VersionRecord]:
        v, d = t.document_versions, t.documents
        rows = self.c.execute(
            select(v)
            .join(d, d.c.id == v.c.document_id)
            .where(
                v.c.duplicate_of_document_id == document_id,
                v.c.index_status == "duplicate",
                d.c.deleted_at.is_(None),
            )
            .order_by(v.c.created_at)
        )
        return [_version(r) for r in rows]

    def count_blob_references(self, blob_key: str) -> int:
        v = t.document_versions
        return int(self.c.execute(select(func.count()).where(v.c.blob_key == blob_key)).scalar_one())

    def all_blob_keys(self) -> set[str]:
        v = t.document_versions
        keys = {r.blob_key for r in self.c.execute(select(v.c.blob_key))}
        keys |= {r.artifact_key for r in self.c.execute(select(v.c.artifact_key)) if r.artifact_key}
        return keys

    def non_current_version_ids(self, workspace_id: UUID, version_ids: Sequence[UUID]) -> set[UUID]:
        """Of the given version IDs, those that must not be retrievable (not the published current version)."""
        if not version_ids:
            return set()
        q = text(
            "SELECT x.id FROM unnest(CAST(:ids AS uuid[])) AS x(id) "
            "LEFT JOIN document_versions v ON v.id = x.id AND v.workspace_id = :ws "
            "LEFT JOIN documents d ON d.id = v.document_id "
            "WHERE v.id IS NULL OR d.id IS NULL OR d.deleted_at IS NOT NULL "
            "OR d.current_version_id IS DISTINCT FROM v.id"
        )
        # Versions still being indexed are expected to have points; keep them.
        staged = text(
            "SELECT id FROM document_versions WHERE id = ANY(CAST(:ids AS uuid[])) "
            "AND index_status IN ('pending', 'indexing')"
        )
        ids = [str(i) for i in version_ids]
        bad = {r.id for r in self.c.execute(q, {"ids": ids, "ws": workspace_id})}
        in_progress = {r.id for r in self.c.execute(staged, {"ids": ids})}
        return bad - in_progress


def _page(row: Row[Any]) -> PageRecord:
    return PageRecord(
        version_id=row.version_id,
        page_number=row.page_number,
        printed_label=row.printed_label,
        method=PageMethod(row.method),
        quality=row.quality or {},
        warnings=tuple(row.warnings or ()),
        text=row.text,
        needs_review=row.needs_review,
    )


class PageRepo(_Repo):
    def replace(self, version_id: UUID, pages: Sequence[ExtractedPage]) -> None:
        p = t.document_pages
        self.c.execute(delete(p).where(p.c.version_id == version_id))
        if pages:
            self.c.execute(
                insert(p),
                [
                    {
                        "version_id": version_id,
                        "page_number": pg.page_number,
                        "printed_label": pg.printed_label,
                        "method": pg.method.value,
                        "quality": dict(pg.quality),
                        "warnings": list(pg.warnings),
                        "needs_review": pg.needs_review,
                        "text": pg.text,
                    }
                    for pg in pages
                ],
            )

    def get(self, version_id: UUID, page_number: int) -> PageRecord | None:
        p = t.document_pages
        row = self.c.execute(select(p).where(p.c.version_id == version_id, p.c.page_number == page_number)).first()
        return _page(row) if row else None

    def list(self, version_id: UUID) -> list[PageRecord]:
        p = t.document_pages
        return [
            _page(r) for r in self.c.execute(select(p).where(p.c.version_id == version_id).order_by(p.c.page_number))
        ]

    def update_page(self, version_id: UUID, page: ExtractedPage) -> None:
        p = t.document_pages
        self.c.execute(
            update(p)
            .where(p.c.version_id == version_id, p.c.page_number == page.page_number)
            .values(
                method=page.method.value,
                quality=dict(page.quality),
                warnings=list(page.warnings),
                needs_review=page.needs_review,
                text=page.text,
            )
        )


# =========================================================================== chunks


_PASSAGE_SQL = """
SELECT c.id, c.workspace_id, c.knowledge_base_id, c.document_id, c.version_id, c.ordinal, c.parent_key,
       c.section_path, c.pages, c.anchors, c.raw_text, c.overlap_chars, c.token_count,
       d.display_name, v.mime_type
FROM chunks c
JOIN documents d ON d.id = c.document_id AND d.workspace_id = c.workspace_id
JOIN document_versions v ON v.id = c.version_id AND v.workspace_id = c.workspace_id
JOIN knowledge_bases k ON k.id = c.knowledge_base_id AND k.workspace_id = c.workspace_id
WHERE c.workspace_id = :ws
  AND c.knowledge_base_id = ANY(CAST(:kbs AS uuid[]))
  AND d.deleted_at IS NULL
  AND d.current_version_id = c.version_id
  AND v.index_status = 'published'
  AND c.processing_revision = v.processing_revision
  AND k.status = 'active'
"""


def _passage(row: Row[Any]) -> Passage:
    return Passage(
        chunk_id=row.id,
        workspace_id=row.workspace_id,
        knowledge_base_id=row.knowledge_base_id,
        document_id=row.document_id,
        document_version_id=row.version_id,
        title=row.display_name,
        ordinal=row.ordinal,
        parent_key=row.parent_key,
        section_path=tuple(row.section_path or ()),
        pages=tuple(row.pages or ()),
        anchors=tuple(row.anchors or ()),
        text=row.raw_text,
        overlap_chars=row.overlap_chars,
        token_count=row.token_count,
        mime_type=row.mime_type,
    )


def _scope_params(scope: AuthorizedScope) -> tuple[str, dict[str, Any]]:
    params: dict[str, Any] = {"ws": scope.workspace_id, "kbs": [str(k) for k in scope.knowledge_base_ids]}
    extra = ""
    if scope.document_ids is not None:
        extra = " AND c.document_id = ANY(CAST(:docs AS uuid[]))"
        params["docs"] = [str(d) for d in scope.document_ids]
    return extra, params


class ChunkRepo(_Repo):
    def insert_many(
        self,
        workspace_id: UUID,
        kb_id: UUID,
        document_id: UUID,
        version_id: UUID,
        processing_revision: int,
        chunk_ids: Sequence[UUID],
        drafts: Sequence[ChunkDraft],
    ) -> int:
        if not drafts:
            return 0
        now = _now()
        rows = [
            {
                "id": cid,
                "workspace_id": workspace_id,
                "knowledge_base_id": kb_id,
                "document_id": document_id,
                "version_id": version_id,
                "processing_revision": processing_revision,
                "ordinal": d.ordinal,
                "parent_key": d.parent_key,
                "section_path": list(d.section_path),
                "raw_text": d.raw_text,
                "retrieval_text": d.retrieval_text,
                "lexical_text": d.lexical_text,
                "pages": list(d.pages),
                "anchors": list(d.anchors),
                "token_count": d.token_count,
                "overlap_chars": d.overlap_chars,
                "has_table": d.has_table,
                "content_hash": d.content_hash,
                "created_at": now,
            }
            for cid, d in zip(chunk_ids, drafts, strict=True)
        ]
        res = self.c.execute(pg_insert(t.chunks).on_conflict_do_nothing(index_elements=["id"]), rows)
        return int(res.rowcount or 0)

    def list_for_version(self, version_id: UUID) -> list[ChunkRecord]:
        c = t.chunks
        rows = self.c.execute(select(c).where(c.c.version_id == version_id).order_by(c.c.ordinal))
        return [_chunk(r) for r in rows]

    def retrieval_texts(self, chunk_ids: Sequence[UUID]) -> dict[UUID, str]:
        if not chunk_ids:
            return {}
        c = t.chunks
        rows = self.c.execute(select(c.c.id, c.c.retrieval_text).where(c.c.id.in_(list(chunk_ids))))
        return {r.id: r.retrieval_text for r in rows}

    def lexical_texts(self, chunk_ids: Sequence[UUID]) -> dict[UUID, str]:
        if not chunk_ids:
            return {}
        c = t.chunks
        rows = self.c.execute(select(c.c.id, c.c.lexical_text).where(c.c.id.in_(list(chunk_ids))))
        return {r.id: r.lexical_text for r in rows}

    def count_for_version(self, version_id: UUID) -> int:
        c = t.chunks
        return int(self.c.execute(select(func.count()).where(c.c.version_id == version_id)).scalar_one())

    def delete_for_version(self, version_id: UUID) -> int:
        c = t.chunks
        return int(self.c.execute(delete(c).where(c.c.version_id == version_id)).rowcount or 0)

    def load_authorized_passages(self, scope: AuthorizedScope, chunk_ids: Sequence[UUID]) -> list[Passage]:
        if scope.is_empty or not chunk_ids:
            return []
        extra, params = _scope_params(scope)
        params["ids"] = [str(i) for i in chunk_ids]
        rows = self.c.execute(text(_PASSAGE_SQL + " AND c.id = ANY(CAST(:ids AS uuid[]))" + extra), params)
        return [_passage(r) for r in rows]

    def load_neighbors(self, scope: AuthorizedScope, version_id: UUID, ordinals: Sequence[int]) -> list[Passage]:
        if scope.is_empty or not ordinals:
            return []
        extra, params = _scope_params(scope)
        params.update({"ver": version_id, "ords": list(ordinals)})
        sql = _PASSAGE_SQL + " AND c.version_id = :ver AND c.ordinal = ANY(CAST(:ords AS int[]))" + extra
        return [_passage(r) for r in self.c.execute(text(sql + " ORDER BY c.ordinal"), params)]

    def document_titles(self, scope: AuthorizedScope, containing: str) -> list[tuple[UUID, str]]:
        """Titles of readable, published documents that contain a literal string."""
        if scope.is_empty:
            return []
        extra, params = _scope_params(scope)
        params["part"] = containing
        first_chunk = " AND c.ordinal = 0 AND position(:part in d.display_name) > 0"
        rows = self.c.execute(text(_PASSAGE_SQL + first_chunk + extra + " ORDER BY d.display_name"), params)
        return [(r.document_id, r.display_name) for r in rows]

    def document_openings(self, scope: AuthorizedScope) -> list[tuple[UUID, str, str]]:
        """Readable published documents: id, title, and first-page text. Decision numbers sit on page 1,
        often above the first chunk."""
        if scope.is_empty:
            return []
        params: dict[str, Any] = {
            "ws": scope.workspace_id,
            "kbs": [str(k) for k in scope.knowledge_base_ids],
            "docs": None if scope.document_ids is None else [str(d) for d in scope.document_ids],
        }
        rows = self.c.execute(
            text(
                "SELECT d.id, d.display_name, p.text "
                "FROM documents d "
                "JOIN document_versions v ON v.id = d.current_version_id AND v.workspace_id = d.workspace_id "
                "JOIN document_pages p ON p.version_id = v.id AND p.page_number = 1 "
                "JOIN knowledge_bases k ON k.id = d.knowledge_base_id AND k.workspace_id = d.workspace_id "
                "WHERE d.workspace_id = :ws AND d.knowledge_base_id = ANY(CAST(:kbs AS uuid[])) "
                "AND d.deleted_at IS NULL AND v.index_status = 'published' AND k.status = 'active' "
                "AND (CAST(:docs AS uuid[]) IS NULL OR d.id = ANY(CAST(:docs AS uuid[]))) "
                "ORDER BY d.display_name"
            ),
            params,
        )
        return [(r.id, r.display_name, r.text) for r in rows]

    def document_page_chunks(self, scope: AuthorizedScope, version_id: UUID, page: int) -> list[Passage]:
        """Authorized chunks of one version that include this page number."""
        if scope.is_empty:
            return []
        extra, params = _scope_params(scope)
        params.update({"ver": version_id, "page": page})
        sql = (
            _PASSAGE_SQL
            + " AND c.version_id = :ver AND c.pages @> CAST(:page_json AS jsonb)"
            + extra
            + " ORDER BY c.ordinal"
        )
        params["page_json"] = f"[{int(page)}]"
        return [_passage(r) for r in self.c.execute(text(sql), params)]

    def document_ends(self, scope: AuthorizedScope, version_id: UUID) -> list[Passage]:
        """First chunk and the last two authorized chunks of one version.

        A case conclusion often spans the final two chunks, so the last chunk alone can miss it.
        Empty when the version is outside the scope.
        """
        if scope.is_empty:
            return []
        extra, params = _scope_params(scope)
        params["ver"] = version_id
        first = self.c.execute(
            text(_PASSAGE_SQL + " AND c.version_id = :ver" + extra + " ORDER BY c.ordinal ASC LIMIT 1"),
            params,
        )
        last = self.c.execute(
            text(_PASSAGE_SQL + " AND c.version_id = :ver" + extra + " ORDER BY c.ordinal DESC LIMIT 2"),
            params,
        )
        ends: list[Passage] = []
        seen: set[UUID] = set()
        for row in (*first, *reversed(list(last))):
            passage = _passage(row)
            if passage.chunk_id not in seen:
                seen.add(passage.chunk_id)
                ends.append(passage)
        return ends

    def load_message_excerpts(self, chunk_ids: Sequence[UUID]) -> dict[UUID, ChunkRecord]:
        if not chunk_ids:
            return {}
        c = t.chunks
        rows = self.c.execute(select(c).where(c.c.id.in_(list(chunk_ids))))
        return {r.id: _chunk(r) for r in rows}


def _chunk(row: Row[Any]) -> ChunkRecord:
    return ChunkRecord(
        id=row.id,
        version_id=row.version_id,
        ordinal=row.ordinal,
        parent_key=row.parent_key,
        section_path=tuple(row.section_path or ()),
        raw_text=row.raw_text,
        pages=tuple(row.pages or ()),
        anchors=tuple(row.anchors or ()),
        token_count=row.token_count,
        overlap_chars=row.overlap_chars,
    )


class ChunkEmbeddingRepo(_Repo):
    def upsert_pending(self, profile_id: UUID, pairs: Sequence[tuple[UUID, UUID]]) -> None:
        if not pairs:
            return
        stmt = pg_insert(t.chunk_embeddings).on_conflict_do_nothing(index_elements=["chunk_id", "profile_id"])
        self.c.execute(
            stmt,
            [
                {"chunk_id": c, "profile_id": profile_id, "point_id": p, "state": "pending", "updated_at": _now()}
                for c, p in pairs
            ],
        )

    def mark_indexed(self, profile_id: UUID, chunk_ids: Sequence[UUID]) -> None:
        if not chunk_ids:
            return
        e = t.chunk_embeddings
        self.c.execute(
            update(e)
            .where(e.c.profile_id == profile_id, e.c.chunk_id.in_(list(chunk_ids)))
            .values(state="indexed", updated_at=_now())
        )

    def indexed_chunk_ids(self, profile_id: UUID, version_id: UUID) -> set[UUID]:
        e, c = t.chunk_embeddings, t.chunks
        rows = self.c.execute(
            select(e.c.chunk_id)
            .join(c, c.c.id == e.c.chunk_id)
            .where(e.c.profile_id == profile_id, c.c.version_id == version_id, e.c.state == "indexed")
        )
        return {r.chunk_id for r in rows}

    def mark_deleted_for_version(self, profile_id: UUID, version_id: UUID) -> None:
        e, c = t.chunk_embeddings, t.chunks
        self.c.execute(
            update(e)
            .where(e.c.profile_id == profile_id, e.c.chunk_id.in_(select(c.c.id).where(c.c.version_id == version_id)))
            .values(state="deleted", updated_at=_now())
        )


def _profile(row: Row[Any]) -> EmbeddingProfile:
    return EmbeddingProfile(
        id=row.id,
        fingerprint=row.fingerprint,
        model=row.model,
        revision=row.revision,
        tokenizer_fingerprint=row.tokenizer_fingerprint,
        pooling=row.pooling,
        query_prefix=row.query_prefix,
        passage_prefix=row.passage_prefix,
        dimensions=row.dimensions,
        normalized=row.normalized,
        distance=row.distance,
        max_tokens=row.max_tokens,
        collection_name=row.collection_name,
    )


class EmbeddingProfileRepo(_Repo):
    def get(self, profile_id: UUID) -> EmbeddingProfile | None:
        row = self.c.execute(select(t.embedding_profiles).where(t.embedding_profiles.c.id == profile_id)).first()
        return _profile(row) if row else None

    def get_by_fingerprint(self, fingerprint: str) -> EmbeddingProfile | None:
        p = t.embedding_profiles
        row = self.c.execute(select(p).where(p.c.fingerprint == fingerprint)).first()
        return _profile(row) if row else None

    def create(self, profile: EmbeddingProfile) -> EmbeddingProfile:
        stmt = (
            pg_insert(t.embedding_profiles)
            .values(
                id=profile.id,
                fingerprint=profile.fingerprint,
                model=profile.model,
                revision=profile.revision,
                tokenizer_fingerprint=profile.tokenizer_fingerprint,
                pooling=profile.pooling,
                query_prefix=profile.query_prefix,
                passage_prefix=profile.passage_prefix,
                dimensions=profile.dimensions,
                normalized=profile.normalized,
                distance=profile.distance,
                max_tokens=profile.max_tokens,
                collection_name=profile.collection_name,
                created_at=_now(),
            )
            .on_conflict_do_nothing(index_elements=["fingerprint"])
        )
        self.c.execute(stmt)
        existing = self.get_by_fingerprint(profile.fingerprint)
        assert existing is not None
        return existing

    def list(self) -> list[EmbeddingProfile]:
        return [_profile(r) for r in self.c.execute(select(t.embedding_profiles))]


# =========================================================================== jobs and outbox


def _job(row: Row[Any]) -> Job:
    return Job(
        id=row.id,
        workspace_id=row.workspace_id,
        type=JobType(row.type),
        status=JobStatus(row.status),
        stage=row.stage,
        attempt=row.attempt,
        max_attempts=row.max_attempts,
        document_id=row.document_id,
        version_id=row.version_id,
        cancel_requested=row.cancel_requested,
        progress=row.progress or {},
        error_code=row.error_code,
        error_message=row.error_message,
        lease_token=row.lease_token,
        lease_expires_at=row.lease_expires_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class JobRepo(_Repo):
    def create(
        self,
        workspace_id: UUID,
        job_type: JobType,
        *,
        document_id: UUID | None,
        version_id: UUID | None,
        payload: Mapping[str, Any],
        max_attempts: int,
        dedupe_key: str | None = None,
    ) -> Job:
        now = _now()
        row = self.c.execute(
            insert(t.jobs)
            .values(
                id=uuid.uuid4(),
                workspace_id=workspace_id,
                type=job_type.value,
                status="pending",
                stage="created",
                attempt=0,
                max_attempts=max_attempts,
                document_id=document_id,
                version_id=version_id,
                payload=dict(payload),
                progress={},
                cancel_requested=False,
                dedupe_key=dedupe_key,
                created_at=now,
                updated_at=now,
            )
            .returning(t.jobs)
        ).one()
        return _job(row)

    def get(self, job_id: UUID) -> Job | None:
        row = self.c.execute(select(t.jobs).where(t.jobs.c.id == job_id)).first()
        return _job(row) if row else None

    def get_by_dedupe_key(self, dedupe_key: str) -> Job | None:
        row = self.c.execute(select(t.jobs).where(t.jobs.c.dedupe_key == dedupe_key)).first()
        return _job(row) if row else None

    def payload(self, job_id: UUID) -> dict[str, Any]:
        return dict(self.c.execute(select(t.jobs.c.payload).where(t.jobs.c.id == job_id)).scalar_one() or {})

    def claim(self, job_id: UUID, lease_seconds: int) -> Lease | None:
        j = t.jobs
        now = _now()
        # Cancelled before start: finish without running.
        self.c.execute(
            update(j)
            .where(j.c.id == job_id, j.c.status.in_(["pending", "queued"]), j.c.cancel_requested.is_(True))
            .values(status="cancelled", stage="cancelled", finished_at=now, updated_at=now, lease_token=None)
        )
        token = uuid.uuid4()
        expires = now + timedelta(seconds=lease_seconds)
        row = self.c.execute(
            update(j)
            .where(
                j.c.id == job_id,
                j.c.cancel_requested.is_(False),
                j.c.attempt < j.c.max_attempts,
                or_(
                    and_(
                        j.c.status.in_(["pending", "queued"]),
                        or_(j.c.next_attempt_at.is_(None), j.c.next_attempt_at <= now),
                    ),
                    and_(j.c.status == "running", j.c.lease_expires_at < now),
                ),
            )
            .values(
                status="running",
                attempt=j.c.attempt + 1,
                lease_token=token,
                lease_expires_at=expires,
                started_at=func.coalesce(j.c.started_at, now),
                updated_at=now,
                next_attempt_at=None,
            )
            .returning(j.c.id)
        ).first()
        return Lease(job_id=job_id, token=token, expires_at=expires) if row else None

    def assert_lease(self, lease: Lease) -> None:
        """Lock the job row and verify the lease is still held (fencing check)."""
        j = t.jobs
        row = self.c.execute(
            select(j.c.id)
            .where(
                j.c.id == lease.job_id,
                j.c.lease_token == lease.token,
                j.c.status == "running",
                j.c.lease_expires_at > _now(),
            )
            .with_for_update()
        ).first()
        if not row:
            raise LeaseLost("job lease no longer held")

    def heartbeat(self, lease: Lease, lease_seconds: int) -> Lease:
        j = t.jobs
        expires = _now() + timedelta(seconds=lease_seconds)
        res = self.c.execute(
            update(j)
            .where(j.c.id == lease.job_id, j.c.lease_token == lease.token, j.c.status == "running")
            .values(lease_expires_at=expires, updated_at=_now())
        )
        if not res.rowcount:
            raise LeaseLost("job lease no longer held")
        return Lease(lease.job_id, lease.token, expires)

    def set_stage(self, lease: Lease, stage: str, progress: Mapping[str, Any]) -> None:
        j = t.jobs
        res = self.c.execute(
            update(j)
            .where(j.c.id == lease.job_id, j.c.lease_token == lease.token, j.c.status == "running")
            .values(stage=stage, progress=dict(progress), updated_at=_now())
        )
        if not res.rowcount:
            raise LeaseLost("job lease no longer held")

    def finish(
        self, lease: Lease, status: JobStatus, *, error_code: str | None = None, error_message: str | None = None
    ) -> None:
        j = t.jobs
        res = self.c.execute(
            update(j)
            .where(j.c.id == lease.job_id, j.c.lease_token == lease.token, j.c.status == "running")
            .values(
                status=status.value,
                stage=status.value if status is not JobStatus.SUCCEEDED else "done",
                error_code=error_code,
                error_message=(error_message or "")[:2000] or None,
                lease_token=None,
                lease_expires_at=None,
                finished_at=_now(),
                updated_at=_now(),
            )
        )
        if not res.rowcount:
            raise LeaseLost("job lease no longer held")

    def release_for_retry(self, lease: Lease, *, error_code: str, error_message: str, delay_seconds: int) -> bool:
        j = t.jobs
        row = self.c.execute(
            select(j.c.attempt, j.c.max_attempts).where(j.c.id == lease.job_id, j.c.lease_token == lease.token)
        ).first()
        if not row:
            raise LeaseLost("job lease no longer held")
        if row.attempt >= row.max_attempts:
            self.finish(lease, JobStatus.FAILED, error_code=error_code, error_message=error_message)
            return False
        self.c.execute(
            update(j)
            .where(j.c.id == lease.job_id, j.c.lease_token == lease.token)
            .values(
                status="pending",
                stage="retry_wait",
                lease_token=None,
                lease_expires_at=None,
                next_attempt_at=_now() + timedelta(seconds=delay_seconds),
                error_code=error_code,
                error_message=error_message[:2000],
                updated_at=_now(),
            )
        )
        return True

    def mark_queued(self, job_ids: Sequence[UUID]) -> None:
        if not job_ids:
            return
        j = t.jobs
        self.c.execute(
            update(j)
            .where(j.c.id.in_(list(job_ids)), j.c.status.in_(["pending", "queued"]))
            .values(status="queued", queued_at=_now(), updated_at=_now())
        )

    def request_cancel(self, job_id: UUID) -> None:
        j = t.jobs
        self.c.execute(
            update(j)
            .where(j.c.id == job_id, j.c.status.in_(["pending", "queued", "running"]))
            .values(cancel_requested=True, updated_at=_now())
        )
        self.c.execute(
            update(j)
            .where(j.c.id == job_id, j.c.status.in_(["pending", "queued"]))
            .values(status="cancelled", stage="cancelled", finished_at=_now())
        )

    def is_cancel_requested(self, job_id: UUID) -> bool:
        return bool(self.c.execute(select(t.jobs.c.cancel_requested).where(t.jobs.c.id == job_id)).scalar_one())

    def recover_expired_leases(self, now: datetime) -> list[UUID]:
        j = t.jobs
        self.c.execute(
            update(j)
            .where(j.c.status == "running", j.c.lease_expires_at < now, j.c.attempt >= j.c.max_attempts)
            .values(
                status="failed",
                stage="failed",
                error_code="lease_expired",
                error_message="Worker stopped repeatedly during processing.",
                lease_token=None,
                finished_at=now,
                updated_at=now,
            )
        )
        rows = self.c.execute(
            update(j)
            .where(j.c.status == "running", j.c.lease_expires_at < now, j.c.attempt < j.c.max_attempts)
            .values(
                status="pending",
                stage="recovered",
                lease_token=None,
                lease_expires_at=None,
                next_attempt_at=None,
                updated_at=now,
            )
            .returning(j.c.id)
        )
        return [r.id for r in rows]

    def stale_queued(self, older_than: datetime) -> list[UUID]:
        j = t.jobs
        rows = self.c.execute(
            update(j)
            .where(j.c.status == "queued", j.c.queued_at < older_than)
            .values(queued_at=_now())
            .returning(j.c.id)
        )
        return [r.id for r in rows]

    def due_retries(self, now: datetime) -> list[UUID]:
        j = t.jobs
        rows = self.c.execute(
            update(j)
            .where(j.c.status == "pending", j.c.next_attempt_at.is_not(None), j.c.next_attempt_at <= now)
            .values(next_attempt_at=None, updated_at=now)
            .returning(j.c.id)
        )
        return [r.id for r in rows]

    def active_for_version(self, version_id: UUID) -> list[Job]:
        j = t.jobs
        rows = self.c.execute(
            select(j).where(j.c.version_id == version_id, j.c.status.in_(["pending", "queued", "running"]))
        )
        return [_job(r) for r in rows]

    def latest_for_version(self, version_id: UUID) -> Job | None:
        j = t.jobs
        row = self.c.execute(
            select(j).where(j.c.version_id == version_id).order_by(j.c.created_at.desc()).limit(1)
        ).first()
        return _job(row) if row else None

    def prune_finished(self, job_types: Sequence[JobType], finished_before: datetime) -> int:
        """Delete finished jobs of the given types (their outbox events cascade)."""
        if not job_types:
            return 0
        j = t.jobs
        res = self.c.execute(
            delete(j).where(
                j.c.type.in_([jt.value for jt in job_types]),
                j.c.status.in_(["succeeded", "failed", "cancelled"]),
                j.c.finished_at < finished_before,
            )
        )
        return int(res.rowcount or 0)


class OutboxRepo(_Repo):
    def add(self, job_id: UUID, event_type: str) -> None:
        self.c.execute(
            insert(t.outbox_events).values(job_id=job_id, event_type=event_type, created_at=_now(), attempts=0)
        )

    def claim_pending(self, limit: int) -> list[tuple[int, UUID, str]]:
        o = t.outbox_events
        rows = self.c.execute(
            select(o.c.id, o.c.job_id, o.c.event_type)
            .where(o.c.published_at.is_(None))
            .order_by(o.c.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        return [(r.id, r.job_id, r.event_type) for r in rows]

    def mark_published(self, event_ids: Sequence[int]) -> None:
        if event_ids:
            o = t.outbox_events
            self.c.execute(update(o).where(o.c.id.in_(list(event_ids))).values(published_at=_now()))

    def mark_failed(self, event_id: int, error: str) -> None:
        o = t.outbox_events
        self.c.execute(update(o).where(o.c.id == event_id).values(attempts=o.c.attempts + 1, last_error=error[:500]))

    def count_pending(self) -> int:
        o = t.outbox_events
        return int(self.c.execute(select(func.count()).where(o.c.published_at.is_(None))).scalar_one())

    def prune_published(self, published_before: datetime) -> int:
        o = t.outbox_events
        res = self.c.execute(delete(o).where(o.c.published_at < published_before))
        return int(res.rowcount or 0)


# =========================================================================== chat


def _conv(row: Row[Any]) -> ConversationRecord:
    return ConversationRecord(
        id=row.id,
        workspace_id=row.workspace_id,
        owner_id=row.owner_id,
        title=row.title,
        knowledge_base_ids=_uuids(row.knowledge_base_ids or []),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class ConversationRepo(_Repo):
    def create(self, workspace_id: UUID, owner_id: UUID, title: str, kb_ids: Sequence[UUID]) -> ConversationRecord:
        now = _now()
        row = self.c.execute(
            insert(t.conversations)
            .values(
                id=uuid.uuid4(),
                workspace_id=workspace_id,
                owner_id=owner_id,
                title=title,
                knowledge_base_ids=[str(k) for k in kb_ids],
                created_at=now,
                updated_at=now,
            )
            .returning(t.conversations)
        ).one()
        return _conv(row)

    def get_owned(self, workspace_id: UUID, owner_id: UUID, conversation_id: UUID) -> ConversationRecord | None:
        cv = t.conversations
        row = self.c.execute(
            select(cv).where(cv.c.id == conversation_id, cv.c.workspace_id == workspace_id, cv.c.owner_id == owner_id)
        ).first()
        return _conv(row) if row else None

    def list_owned(self, workspace_id: UUID, owner_id: UUID, offset: int, limit: int) -> list[ConversationRecord]:
        cv = t.conversations
        rows = self.c.execute(
            select(cv)
            .where(cv.c.workspace_id == workspace_id, cv.c.owner_id == owner_id)
            .order_by(cv.c.updated_at.desc())
            .offset(offset)
            .limit(limit)
        )
        return [_conv(r) for r in rows]

    def delete(self, conversation_id: UUID) -> None:
        self.c.execute(delete(t.conversations).where(t.conversations.c.id == conversation_id))

    def touch(self, conversation_id: UUID, title: str | None = None) -> None:
        values: dict[str, Any] = {"updated_at": _now()}
        if title is not None:
            values["title"] = title
        self.c.execute(update(t.conversations).where(t.conversations.c.id == conversation_id).values(**values))

    def set_kb_ids(self, conversation_id: UUID, kb_ids: Sequence[UUID]) -> None:
        self.c.execute(
            update(t.conversations)
            .where(t.conversations.c.id == conversation_id)
            .values(knowledge_base_ids=[str(k) for k in kb_ids], updated_at=_now())
        )


def _run(row: Row[Any]) -> ChatRunRecord:
    return ChatRunRecord(
        id=row.id,
        conversation_id=row.conversation_id,
        owner_id=row.owner_id,
        workspace_id=row.workspace_id,
        idempotency_key=row.idempotency_key,
        status=row.status,
        question=row.question,
        scope_revision=row.scope_revision,
        error_code=row.error_code,
        assistant_message_id=row.assistant_message_id,
        created_at=row.created_at,
        finished_at=row.finished_at,
    )


class ChatRunRepo(_Repo):
    def get_by_key(self, conversation_id: UUID, owner_id: UUID, key: UUID) -> ChatRunRecord | None:
        r = t.chat_runs
        row = self.c.execute(
            select(r).where(
                r.c.conversation_id == conversation_id, r.c.owner_id == owner_id, r.c.idempotency_key == key
            )
        ).first()
        return _run(row) if row else None

    def get_owned(self, workspace_id: UUID, owner_id: UUID, run_id: UUID) -> ChatRunRecord | None:
        r = t.chat_runs
        row = self.c.execute(
            select(r).where(r.c.id == run_id, r.c.workspace_id == workspace_id, r.c.owner_id == owner_id)
        ).first()
        return _run(row) if row else None

    def create(
        self,
        conversation_id: UUID,
        owner_id: UUID,
        workspace_id: UUID,
        key: UUID,
        question: str,
        scope_revision: int,
        settings: Mapping[str, Any],
    ) -> ChatRunRecord | None:
        stmt = (
            pg_insert(t.chat_runs)
            .values(
                id=uuid.uuid4(),
                conversation_id=conversation_id,
                workspace_id=workspace_id,
                owner_id=owner_id,
                idempotency_key=key,
                status="running",
                question=question,
                scope_revision=scope_revision,
                settings=dict(settings),
                details={},
                created_at=_now(),
            )
            .on_conflict_do_nothing(index_elements=["conversation_id", "owner_id", "idempotency_key"])
            .returning(t.chat_runs)
        )
        row = self.c.execute(stmt).first()
        return _run(row) if row else None

    def finish(
        self,
        run_id: UUID,
        status: str,
        *,
        error_code: str | None = None,
        assistant_message_id: UUID | None = None,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        r = t.chat_runs
        self.c.execute(
            update(r)
            .where(r.c.id == run_id, r.c.status == "running")
            .values(
                status=status,
                error_code=error_code,
                assistant_message_id=assistant_message_id,
                details=dict(details or {}),
                finished_at=_now(),
            )
        )

    def fail_stale_running(self, older_than: datetime) -> int:
        r = t.chat_runs
        res = self.c.execute(
            update(r)
            .where(r.c.status == "running", r.c.created_at < older_than)
            .values(status="failed", error_code="interrupted", finished_at=_now())
        )
        return int(res.rowcount or 0)

    def record_timings(self, run_id: UUID, timings: Mapping[str, Any]) -> None:
        r = t.chat_runs
        patch = literal({"timings": dict(timings)}, JSONB)
        self.c.execute(update(r).where(r.c.id == run_id).values(details=r.c.details.op("||")(patch)))

    def timings_for(self, run_ids: Sequence[UUID]) -> dict[UUID, Mapping[str, Any]]:
        if not run_ids:
            return {}
        r = t.chat_runs
        rows = self.c.execute(select(r.c.id, r.c.details["timings"]).where(r.c.id.in_(list(run_ids))))
        return {row[0]: row[1] for row in rows if row[1]}

    def timings_since(self, workspace_id: UUID, since: datetime, limit: int = 2000) -> list[RunTimingRecord]:
        r = t.chat_runs
        rows = self.c.execute(
            select(r.c.id, r.c.status, r.c.error_code, r.c.created_at, r.c.details["timings"])
            .where(r.c.workspace_id == workspace_id, r.c.created_at >= since, r.c.status != "running")
            .order_by(r.c.created_at.desc())
            .limit(limit)
        )
        return [RunTimingRecord(row[0], row[1], row[2], row[3], row[4] or {}) for row in rows]


def _message(row: Row[Any], sources: tuple[MessageSourceRecord, ...] = ()) -> MessageRecord:
    return MessageRecord(
        id=row.id,
        conversation_id=row.conversation_id,
        run_id=row.run_id,
        role=row.role,
        text=row.text,
        answer_status=row.answer_status,
        payload=row.payload or {},
        created_at=row.created_at,
        sources=sources,
    )


class MessageRepo(_Repo):
    def add(
        self,
        conversation_id: UUID,
        run_id: UUID | None,
        role: str,
        text: str,
        answer_status: str | None,
        payload: Mapping[str, Any],
    ) -> MessageRecord:
        row = self.c.execute(
            insert(t.messages)
            .values(
                id=uuid.uuid4(),
                conversation_id=conversation_id,
                run_id=run_id,
                role=role,
                text=text,
                answer_status=answer_status,
                payload=dict(payload),
                created_at=func.clock_timestamp(),
            )
            .returning(t.messages)
        ).one()
        return _message(row)

    def add_sources(self, message_id: UUID, sources: Sequence[MessageSourceRecord]) -> None:
        if not sources:
            return
        self.c.execute(
            insert(t.message_sources),
            [
                {
                    "message_id": message_id,
                    "marker": s.marker,
                    "chunk_id": s.chunk_id,
                    "document_id": s.document_id,
                    "version_id": s.version_id,
                    "ordinal": i,
                }
                for i, s in enumerate(sources)
            ],
        )

    def _with_sources(self, rows: list[Row[Any]]) -> list[MessageRecord]:
        ids = [r.id for r in rows]
        by_msg: dict[UUID, list[MessageSourceRecord]] = {}
        if ids:
            s = t.message_sources
            for r in self.c.execute(select(s).where(s.c.message_id.in_(ids)).order_by(s.c.ordinal)):
                by_msg.setdefault(r.message_id, []).append(
                    MessageSourceRecord(r.message_id, r.marker, r.chunk_id, r.document_id, r.version_id)
                )
        return [_message(r, tuple(by_msg.get(r.id, ()))) for r in rows]

    def list_for_conversation(self, conversation_id: UUID, limit: int) -> list[MessageRecord]:
        m = t.messages
        rows = list(
            self.c.execute(
                select(m).where(m.c.conversation_id == conversation_id).order_by(m.c.created_at.desc()).limit(limit)
            )
        )
        rows.reverse()
        return self._with_sources(rows)

    def get_in_conversation(self, conversation_id: UUID, message_id: UUID) -> MessageRecord | None:
        m = t.messages
        rows = list(self.c.execute(select(m).where(m.c.id == message_id, m.c.conversation_id == conversation_id)))
        found = self._with_sources(rows)
        return found[0] if found else None

    def get_owned(self, owner_id: UUID, message_id: UUID) -> MessageRecord | None:
        m, cv = t.messages, t.conversations
        rows = list(
            self.c.execute(
                select(m)
                .join(cv, cv.c.id == m.c.conversation_id)
                .where(m.c.id == message_id, cv.c.owner_id == owner_id)
            )
        )
        found = self._with_sources(rows)
        return found[0] if found else None


class FeedbackRepo(_Repo):
    def upsert(self, message_id: UUID, owner_id: UUID, rating: int, category: str | None, comment: str | None) -> None:
        stmt = pg_insert(t.feedback).values(
            message_id=message_id,
            owner_id=owner_id,
            rating=rating,
            category=category,
            comment=comment,
            created_at=_now(),
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["message_id", "owner_id"],
            set_={
                "rating": stmt.excluded.rating,
                "category": stmt.excluded.category,
                "comment": stmt.excluded.comment,
                "created_at": stmt.excluded.created_at,
            },
        )
        self.c.execute(stmt)

    def list_own(self, owner_id: UUID, offset: int, limit: int) -> list[dict[str, Any]]:
        f = t.feedback
        rows = self.c.execute(
            select(f).where(f.c.owner_id == owner_id).order_by(f.c.created_at.desc()).offset(offset).limit(limit)
        )
        return [
            {
                "message_id": r.message_id,
                "rating": r.rating,
                "category": r.category,
                "comment": r.comment,
                "created_at": r.created_at,
            }
            for r in rows
        ]


class AuditRepo(_Repo):
    def add(
        self,
        action: str,
        outcome: str,
        *,
        workspace_id: UUID | None = None,
        actor_id: UUID | None = None,
        object_type: str | None = None,
        object_id: UUID | None = None,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        self.c.execute(
            insert(t.audit_events).values(
                workspace_id=workspace_id,
                actor_id=actor_id,
                action=action,
                object_type=object_type,
                object_id=object_id,
                outcome=outcome,
                details=dict(details or {}),
                created_at=_now(),
            )
        )
