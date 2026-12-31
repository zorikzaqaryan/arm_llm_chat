"""Canonical persisted records as returned by repositories (project-owned, framework-free)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from domain.models import ExtractionStatus, IndexStatus, PageMethod
from domain.permissions import Role


@dataclass(frozen=True, slots=True)
class WorkspaceRecord:
    id: UUID
    name: str
    auth_revision: int
    active_embedding_profile_id: UUID | None
    storage_quota_bytes: int


@dataclass(frozen=True, slots=True)
class UserRecord:
    id: UUID
    username: str
    email: str | None
    password_hash: str
    is_active: bool
    must_change_password: bool
    created_at: datetime


@dataclass(frozen=True, slots=True)
class MembershipRecord:
    workspace_id: UUID
    user_id: UUID
    role: Role


@dataclass(frozen=True, slots=True)
class SessionRecord:
    id: UUID
    user_id: UUID
    workspace_id: UUID
    expires_at: datetime
    revoked_at: datetime | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class KnowledgeBaseRecord:
    id: UUID
    workspace_id: UUID
    title: str
    description: str
    status: str  # active | archived
    created_at: datetime


@dataclass(frozen=True, slots=True)
class GrantRecord:
    knowledge_base_id: UUID
    user_id: UUID
    permission: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class DocumentRecord:
    id: UUID
    workspace_id: UUID
    knowledge_base_id: UUID
    display_name: str
    current_version_id: UUID | None
    latest_version_id: UUID | None
    deleted_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class VersionRecord:
    id: UUID
    workspace_id: UUID
    document_id: UUID
    version_number: int
    checksum_sha256: str
    blob_key: str
    mime_type: str
    size_bytes: int
    page_count: int | None
    extraction_status: ExtractionStatus
    index_status: IndexStatus
    processing_revision: int
    processing_fingerprint: str
    needs_review: bool
    review_acknowledged: bool
    artifact_key: str | None
    error_code: str | None
    error_message: str | None
    created_at: datetime
    published_at: datetime | None
    normalized_text_sha256: str | None = None
    duplicate_of_document_id: UUID | None = None


@dataclass(frozen=True, slots=True)
class PageRecord:
    version_id: UUID
    page_number: int
    printed_label: str | None
    method: PageMethod
    quality: Mapping[str, float]
    warnings: tuple[str, ...]
    text: str
    needs_review: bool


@dataclass(frozen=True, slots=True)
class ChunkRecord:
    id: UUID
    version_id: UUID
    ordinal: int
    parent_key: str
    section_path: tuple[str, ...]
    raw_text: str
    pages: tuple[int, ...]
    anchors: tuple[str, ...]
    token_count: int
    overlap_chars: int


@dataclass(frozen=True, slots=True)
class ConversationRecord:
    id: UUID
    workspace_id: UUID
    owner_id: UUID
    title: str
    knowledge_base_ids: tuple[UUID, ...]
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class ChatRunRecord:
    id: UUID
    conversation_id: UUID
    owner_id: UUID
    workspace_id: UUID
    idempotency_key: UUID
    status: str  # running | succeeded | failed | discarded
    question: str
    scope_revision: int
    error_code: str | None
    assistant_message_id: UUID | None
    created_at: datetime
    finished_at: datetime | None


@dataclass(frozen=True, slots=True)
class RunTimingRecord:
    run_id: UUID
    status: str
    error_code: str | None
    created_at: datetime
    timings: Mapping[str, Any]  # application.timing.RunTimer.snapshot() shape; empty if not recorded


@dataclass(frozen=True, slots=True)
class MessageSourceRecord:
    message_id: UUID
    marker: str
    chunk_id: UUID | None
    document_id: UUID
    version_id: UUID


@dataclass(frozen=True, slots=True)
class MessageRecord:
    id: UUID
    conversation_id: UUID
    run_id: UUID | None
    role: str
    text: str
    answer_status: str | None
    payload: Mapping[str, Any]
    created_at: datetime
    sources: tuple[MessageSourceRecord, ...] = field(default_factory=tuple)
