"""Project-owned domain records. No framework or vendor types may appear here."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from domain.permissions import Permission, Role

# --------------------------------------------------------------------------- identity


@dataclass(frozen=True, slots=True)
class Principal:
    user_id: UUID
    username: str
    workspace_id: UUID
    role: Role
    permissions: frozenset[Permission]
    session_id: UUID
    must_change_password: bool = False

    def can(self, permission: Permission) -> bool:
        return permission in self.permissions


@dataclass(frozen=True, slots=True)
class AuthorizedScope:
    """Immutable, server-computed search scope. Only AuthorizationService constructs it.

    An empty ``knowledge_base_ids`` set means *no documents*, never "unfiltered".
    ``document_ids`` is an optional further narrowing inside the readable KBs.
    """

    workspace_id: UUID
    user_id: UUID
    knowledge_base_ids: frozenset[UUID]
    auth_revision: int
    document_ids: frozenset[UUID] | None = None

    @property
    def is_empty(self) -> bool:
        return not self.knowledge_base_ids or (self.document_ids is not None and not self.document_ids)

    def narrowed_to(self, document_ids: Iterable[UUID]) -> AuthorizedScope:
        """The same scope limited further to these documents. It can only shrink."""
        wanted = frozenset(document_ids)
        return replace(self, document_ids=wanted if self.document_ids is None else self.document_ids & wanted)


# --------------------------------------------------------------------------- documents


class ExtractionStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"


class IndexStatus(StrEnum):
    PENDING = "pending"
    INDEXING = "indexing"
    PUBLISHED = "published"
    SUPERSEDED = "superseded"
    FAILED = "failed"
    CANCELLED = "cancelled"
    DUPLICATE = "duplicate"  # same text as another document of the knowledge base; stored, not indexed


class PageMethod(StrEnum):
    NATIVE = "native"
    OCR = "ocr"
    EMPTY = "empty"
    DOCX = "docx"


class BlockKind(StrEnum):
    HEADING = "heading"
    PARAGRAPH = "paragraph"
    LIST_ITEM = "list_item"
    TABLE = "table"
    CAPTION = "caption"


@dataclass(frozen=True, slots=True)
class BlobRef:
    key: str
    size_bytes: int
    sha256: str


@dataclass(frozen=True, slots=True)
class ExtractedBlock:
    kind: BlockKind
    text: str
    page: int | None  # 1-based physical page; None for DOCX
    anchor: str  # stable location label, e.g. "p3.b12" or "docx.para.41"
    section_path: tuple[str, ...] = ()
    heading_level: int | None = None
    bbox: tuple[float, float, float, float] | None = None
    table: Mapping[str, Any] | None = None  # {"header": [...], "rows": [[...]], "caption": str}


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    page_number: int
    method: PageMethod
    text: str
    printed_label: str | None = None
    quality: Mapping[str, float] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()
    needs_review: bool = False


@dataclass(frozen=True, slots=True)
class ExtractedDocument:
    mime_type: str
    pages: tuple[ExtractedPage, ...]
    blocks: tuple[ExtractedBlock, ...]
    engine: Mapping[str, str]
    warnings: tuple[str, ...] = ()

    @property
    def needs_review(self) -> bool:
        return any(p.needs_review for p in self.pages)


@dataclass(frozen=True, slots=True)
class ChunkDraft:
    ordinal: int
    section_path: tuple[str, ...]
    parent_key: str
    raw_text: str  # source wording for quotation (NFC, otherwise unmodified)
    retrieval_text: str  # what is embedded (title/section context + normalized text)
    lexical_text: str  # normalized text for lexical search
    pages: tuple[int, ...]
    anchors: tuple[str, ...]
    token_count: int  # embedding tokens of retrieval_text incl. prefix and special tokens
    overlap_chars: int  # leading characters duplicated from previous chunk
    content_hash: str
    has_table: bool = False


@dataclass(frozen=True, slots=True)
class EmbeddingProfile:
    id: UUID
    fingerprint: str
    model: str
    revision: str
    tokenizer_fingerprint: str
    pooling: str
    query_prefix: str
    passage_prefix: str
    dimensions: int
    normalized: bool
    distance: str
    max_tokens: int
    collection_name: str


@dataclass(frozen=True, slots=True)
class EmbeddingServiceInfo:
    model: str
    revision: str
    fingerprint: str
    tokenizer_fingerprint: str
    dimensions: int
    normalized: bool
    pooling: str
    query_prefix: str
    passage_prefix: str
    max_tokens: int


@dataclass(frozen=True, slots=True)
class EmbeddingBatch:
    vectors: tuple[tuple[float, ...], ...]
    token_counts: tuple[int, ...]
    fingerprint: str
    dimensions: int


@dataclass(frozen=True, slots=True)
class VectorPoint:
    point_id: UUID
    vector: tuple[float, ...]
    workspace_id: UUID
    knowledge_base_id: UUID
    document_id: UUID
    document_version_id: UUID
    chunk_id: UUID
    embedding_profile_id: UUID
    processing_revision: int


@dataclass(frozen=True, slots=True)
class SparseVector:
    indices: tuple[int, ...]  # unique uint32 token ids, ascending
    values: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class LexicalPoint:
    """Keyword-index entry of one chunk; the point id is the chunk id."""

    chunk_id: UUID
    vector: SparseVector
    workspace_id: UUID
    knowledge_base_id: UUID
    document_id: UUID
    document_version_id: UUID
    processing_revision: int


# --------------------------------------------------------------------------- retrieval


@dataclass(frozen=True, slots=True)
class SearchHit:
    chunk_id: UUID
    rank: int  # 1-based
    score: float
    branch: str


@dataclass(frozen=True, slots=True)
class FusedHit:
    chunk_id: UUID
    rrf_score: float
    branch_ranks: Mapping[str, int]


@dataclass(frozen=True, slots=True)
class Passage:
    """Text of an authorized, active chunk loaded from the canonical store."""

    chunk_id: UUID
    workspace_id: UUID
    knowledge_base_id: UUID
    document_id: UUID
    document_version_id: UUID
    title: str
    ordinal: int
    parent_key: str
    section_path: tuple[str, ...]
    pages: tuple[int, ...]
    anchors: tuple[str, ...]
    text: str
    overlap_chars: int
    token_count: int
    mime_type: str


@dataclass(frozen=True, slots=True)
class RankedPassage:
    passage: Passage
    score: float
    fused_rank: int
    rerank_score: float | None = None


@dataclass(frozen=True, slots=True)
class Evidence:
    marker: str  # server-assigned S1, S2, ...
    chunk_ids: tuple[UUID, ...]
    document_id: UUID
    document_version_id: UUID
    knowledge_base_id: UUID
    title: str
    location: str  # human-readable page/section label
    pages: tuple[int, ...]
    anchors: tuple[str, ...]
    text: str
    reduced: bool = False


class AnswerStatus(StrEnum):
    ANSWERED = "answered"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    NEEDS_CLARIFICATION = "needs_clarification"


@dataclass(frozen=True, slots=True)
class AnswerParagraph:
    text: str
    source_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Answer:
    status: AnswerStatus
    paragraphs: tuple[AnswerParagraph, ...]
    limitations: tuple[str, ...]
    evidence: tuple[Evidence, ...]  # only evidence actually cited (or all supplied for abstentions: empty)
    degraded: tuple[str, ...] = ()
    diagnostics: Mapping[str, Any] = field(default_factory=dict)


# --------------------------------------------------------------------------- LLM


@dataclass(frozen=True, slots=True)
class LLMMessage:
    role: str  # system | user | assistant
    content: str


@dataclass(frozen=True, slots=True)
class GenerationOptions:
    max_output_tokens: int
    temperature: float
    timeout_seconds: float
    context_tokens: int
    json_schema: Mapping[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class GenerationResult:
    text: str
    model: str
    prompt_tokens: int | None
    completion_tokens: int | None
    finish_reason: str | None
    duration_ms: int
    # Server-reported split of duration_ms, when the backend provides it (Ollama does).
    load_ms: int | None = None
    prompt_eval_ms: int | None = None
    eval_ms: int | None = None


@dataclass(frozen=True, slots=True)
class ModelCapabilities:
    model: str
    structured_output: bool
    thinking_control: bool
    context_override: bool
    context_length: int | None
    digest: str | None = None
    quantization: str | None = None
    family: str | None = None
    raw: Mapping[str, Any] = field(default_factory=dict)


# --------------------------------------------------------------------------- jobs


class JobType(StrEnum):
    INGEST_VERSION = "ingest_version"
    CLEANUP_VERSION = "cleanup_version"
    PURGE_DOCUMENT = "purge_document"
    RECONCILE = "reconcile"


class JobStatus(StrEnum):
    PENDING = "pending"
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"
    CANCELLED = "cancelled"


TERMINAL_JOB_STATUSES = frozenset({JobStatus.SUCCEEDED, JobStatus.NEEDS_REVIEW, JobStatus.FAILED, JobStatus.CANCELLED})


@dataclass(frozen=True, slots=True)
class Job:
    id: UUID
    workspace_id: UUID
    type: JobType
    status: JobStatus
    stage: str
    attempt: int
    max_attempts: int
    document_id: UUID | None
    version_id: UUID | None
    cancel_requested: bool
    progress: Mapping[str, Any]
    error_code: str | None
    error_message: str | None
    lease_token: UUID | None
    lease_expires_at: datetime | None
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class Lease:
    job_id: UUID
    token: UUID
    expires_at: datetime
