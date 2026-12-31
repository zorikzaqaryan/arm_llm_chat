"""SQLAlchemy Core table definitions mirroring migrations/sql. Used for queries only;
the schema itself is created by Alembic migrations (tests compare both)."""

from __future__ import annotations

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Computed,
    DateTime,
    Integer,
    LargeBinary,
    MetaData,
    SmallInteger,
    Table,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR, UUID

metadata = MetaData()


def _ts(name: str, nullable: bool = True) -> Column:  # type: ignore[type-arg]
    return Column(name, DateTime(timezone=True), nullable=nullable)


embedding_profiles = Table(
    "embedding_profiles",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("fingerprint", Text, nullable=False),
    Column("model", Text, nullable=False),
    Column("revision", Text, nullable=False),
    Column("tokenizer_fingerprint", Text, nullable=False),
    Column("pooling", Text, nullable=False),
    Column("query_prefix", Text, nullable=False),
    Column("passage_prefix", Text, nullable=False),
    Column("dimensions", Integer, nullable=False),
    Column("normalized", Boolean, nullable=False),
    Column("distance", Text, nullable=False),
    Column("max_tokens", Integer, nullable=False),
    Column("collection_name", Text, nullable=False),
    _ts("created_at", False),
)

workspaces = Table(
    "workspaces",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("name", Text, nullable=False),
    Column("auth_revision", BigInteger, nullable=False),
    Column("active_embedding_profile_id", UUID(as_uuid=True)),
    Column("storage_quota_bytes", BigInteger, nullable=False),
    _ts("created_at", False),
)

users = Table(
    "users",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("username", Text, nullable=False),
    Column("email", Text),
    Column("password_hash", Text, nullable=False),
    Column("is_active", Boolean, nullable=False),
    Column("must_change_password", Boolean, nullable=False),
    _ts("created_at", False),
    _ts("updated_at", False),
)

workspace_memberships = Table(
    "workspace_memberships",
    metadata,
    Column("workspace_id", UUID(as_uuid=True), primary_key=True),
    Column("user_id", UUID(as_uuid=True), primary_key=True),
    Column("role", Text, nullable=False),
    _ts("created_at", False),
)

auth_sessions = Table(
    "auth_sessions",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("token_digest", LargeBinary, nullable=False),
    Column("user_id", UUID(as_uuid=True), nullable=False),
    Column("workspace_id", UUID(as_uuid=True), nullable=False),
    Column("client_context", Text, nullable=False),
    _ts("created_at", False),
    _ts("expires_at", False),
    _ts("revoked_at"),
)

knowledge_bases = Table(
    "knowledge_bases",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("workspace_id", UUID(as_uuid=True), nullable=False),
    Column("title", Text, nullable=False),
    Column("description", Text, nullable=False),
    Column("status", Text, nullable=False),
    _ts("created_at", False),
    _ts("updated_at", False),
)

kb_grants = Table(
    "kb_grants",
    metadata,
    Column("workspace_id", UUID(as_uuid=True), nullable=False),
    Column("knowledge_base_id", UUID(as_uuid=True), primary_key=True),
    Column("user_id", UUID(as_uuid=True), primary_key=True),
    Column("permission", Text, nullable=False),
    Column("granted_by", UUID(as_uuid=True)),
    _ts("created_at", False),
)

documents = Table(
    "documents",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("workspace_id", UUID(as_uuid=True), nullable=False),
    Column("knowledge_base_id", UUID(as_uuid=True), nullable=False),
    Column("display_name", Text, nullable=False),
    Column("current_version_id", UUID(as_uuid=True)),
    Column("latest_version_id", UUID(as_uuid=True)),
    Column("created_by", UUID(as_uuid=True)),
    _ts("created_at", False),
    _ts("updated_at", False),
    _ts("deleted_at"),
)

document_versions = Table(
    "document_versions",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("workspace_id", UUID(as_uuid=True), nullable=False),
    Column("document_id", UUID(as_uuid=True), nullable=False),
    Column("version_number", Integer, nullable=False),
    Column("checksum_sha256", Text, nullable=False),
    Column("blob_key", Text, nullable=False),
    Column("mime_type", Text, nullable=False),
    Column("size_bytes", BigInteger, nullable=False),
    Column("page_count", Integer),
    Column("extraction_status", Text, nullable=False),
    Column("index_status", Text, nullable=False),
    Column("processing_revision", Integer, nullable=False),
    Column("processing_fingerprint", Text, nullable=False),
    Column("needs_review", Boolean, nullable=False),
    Column("review_acknowledged_by", UUID(as_uuid=True)),
    _ts("review_acknowledged_at"),
    Column("artifact_key", Text),
    Column("error_code", Text),
    Column("error_message", Text),
    _ts("created_at", False),
    _ts("published_at"),
    _ts("superseded_at"),
    Column("normalized_text_sha256", Text),
    Column("duplicate_of_document_id", UUID(as_uuid=True)),
)

document_pages = Table(
    "document_pages",
    metadata,
    Column("version_id", UUID(as_uuid=True), primary_key=True),
    Column("page_number", Integer, primary_key=True),
    Column("printed_label", Text),
    Column("method", Text, nullable=False),
    Column("quality", JSONB, nullable=False),
    Column("warnings", JSONB, nullable=False),
    Column("needs_review", Boolean, nullable=False),
    Column("text", Text, nullable=False),
)

chunks = Table(
    "chunks",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("workspace_id", UUID(as_uuid=True), nullable=False),
    Column("knowledge_base_id", UUID(as_uuid=True), nullable=False),
    Column("document_id", UUID(as_uuid=True), nullable=False),
    Column("version_id", UUID(as_uuid=True), nullable=False),
    Column("processing_revision", Integer, nullable=False),
    Column("ordinal", Integer, nullable=False),
    Column("parent_key", Text, nullable=False),
    Column("section_path", JSONB, nullable=False),
    Column("raw_text", Text, nullable=False),
    Column("retrieval_text", Text, nullable=False),
    Column("lexical_text", Text, nullable=False),
    Column("tsv", TSVECTOR, Computed("to_tsvector('simple'::regconfig, lexical_text)", persisted=True)),
    Column("pages", JSONB, nullable=False),
    Column("anchors", JSONB, nullable=False),
    Column("token_count", Integer, nullable=False),
    Column("overlap_chars", Integer, nullable=False),
    Column("has_table", Boolean, nullable=False),
    Column("content_hash", Text, nullable=False),
    _ts("created_at", False),
)

chunk_embeddings = Table(
    "chunk_embeddings",
    metadata,
    Column("chunk_id", UUID(as_uuid=True), primary_key=True),
    Column("profile_id", UUID(as_uuid=True), primary_key=True),
    Column("point_id", UUID(as_uuid=True), nullable=False),
    Column("state", Text, nullable=False),
    _ts("updated_at", False),
)

jobs = Table(
    "jobs",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("workspace_id", UUID(as_uuid=True), nullable=False),
    Column("type", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("stage", Text, nullable=False),
    Column("attempt", Integer, nullable=False),
    Column("max_attempts", Integer, nullable=False),
    Column("document_id", UUID(as_uuid=True)),
    Column("version_id", UUID(as_uuid=True)),
    Column("payload", JSONB, nullable=False),
    Column("progress", JSONB, nullable=False),
    Column("lease_token", UUID(as_uuid=True)),
    _ts("lease_expires_at"),
    _ts("next_attempt_at"),
    _ts("queued_at"),
    Column("cancel_requested", Boolean, nullable=False),
    Column("error_code", Text),
    Column("error_message", Text),
    Column("dedupe_key", Text),
    _ts("created_at", False),
    _ts("updated_at", False),
    _ts("started_at"),
    _ts("finished_at"),
)

outbox_events = Table(
    "outbox_events",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("job_id", UUID(as_uuid=True), nullable=False),
    Column("event_type", Text, nullable=False),
    _ts("created_at", False),
    _ts("published_at"),
    Column("attempts", Integer, nullable=False),
    Column("last_error", Text),
)

conversations = Table(
    "conversations",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("workspace_id", UUID(as_uuid=True), nullable=False),
    Column("owner_id", UUID(as_uuid=True), nullable=False),
    Column("title", Text, nullable=False),
    Column("knowledge_base_ids", JSONB, nullable=False),
    _ts("created_at", False),
    _ts("updated_at", False),
)

chat_runs = Table(
    "chat_runs",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("conversation_id", UUID(as_uuid=True), nullable=False),
    Column("workspace_id", UUID(as_uuid=True), nullable=False),
    Column("owner_id", UUID(as_uuid=True), nullable=False),
    Column("idempotency_key", UUID(as_uuid=True), nullable=False),
    Column("status", Text, nullable=False),
    Column("question", Text, nullable=False),
    Column("scope_revision", BigInteger, nullable=False),
    Column("settings", JSONB, nullable=False),
    Column("details", JSONB, nullable=False),
    Column("error_code", Text),
    Column("assistant_message_id", UUID(as_uuid=True)),
    _ts("created_at", False),
    _ts("finished_at"),
)

messages = Table(
    "messages",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("conversation_id", UUID(as_uuid=True), nullable=False),
    Column("run_id", UUID(as_uuid=True)),
    Column("role", Text, nullable=False),
    Column("text", Text, nullable=False),
    Column("answer_status", Text),
    Column("payload", JSONB, nullable=False),
    _ts("created_at", False),
)

message_sources = Table(
    "message_sources",
    metadata,
    Column("message_id", UUID(as_uuid=True), primary_key=True),
    Column("marker", Text, primary_key=True),
    Column("chunk_id", UUID(as_uuid=True)),
    Column("document_id", UUID(as_uuid=True), nullable=False),
    Column("version_id", UUID(as_uuid=True), nullable=False),
    Column("ordinal", Integer, primary_key=True),
)

feedback = Table(
    "feedback",
    metadata,
    Column("message_id", UUID(as_uuid=True), primary_key=True),
    Column("owner_id", UUID(as_uuid=True), primary_key=True),
    Column("rating", SmallInteger, nullable=False),
    Column("category", Text),
    Column("comment", Text),
    _ts("created_at", False),
)

audit_events = Table(
    "audit_events",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("workspace_id", UUID(as_uuid=True)),
    Column("actor_id", UUID(as_uuid=True)),
    Column("action", Text, nullable=False),
    Column("object_type", Text),
    Column("object_id", UUID(as_uuid=True)),
    Column("outcome", Text, nullable=False),
    Column("details", JSONB, nullable=False),
    _ts("created_at", False),
)
