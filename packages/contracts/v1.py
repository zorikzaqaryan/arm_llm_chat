"""Public REST contracts, version 1. Shared by the API and the Streamlit client."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ErrorBody(Contract):
    code: str
    message: str
    request_id: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorResponse(Contract):
    error: ErrorBody


# ----------------------------------------------------------------------------- auth


class LoginRequest(Contract):
    username: str = Field(min_length=1, max_length=150)
    password: str = Field(min_length=1, max_length=1024)
    workspace_id: UUID | None = None


class LoginResponse(Contract):
    token: str
    expires_at: datetime
    must_change_password: bool


class ChangePasswordRequest(Contract):
    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=12, max_length=1024)


class MeResponse(Contract):
    user_id: UUID
    username: str
    workspace_id: UUID
    workspace_name: str
    role: str
    permissions: list[str]
    must_change_password: bool
    session_expires_at: datetime
    limits: dict[str, int]


# ----------------------------------------------------------------------------- users / KBs


class UserOut(Contract):
    id: UUID
    username: str
    email: str | None
    role: str
    is_active: bool
    must_change_password: bool
    created_at: datetime


class UserCreate(Contract):
    username: str = Field(min_length=3, max_length=150, pattern=r"^[A-Za-z0-9_.@-]+$")
    email: str | None = Field(default=None, max_length=320)
    role: Literal["manager", "client"] = "client"


class UserCreated(Contract):
    user: UserOut
    temporary_password: str  # shown once to the manager; never stored in plain text


class UserUpdate(Contract):
    is_active: bool | None = None
    role: Literal["manager", "client"] | None = None
    reset_password: bool = False


class UserUpdated(Contract):
    user: UserOut
    temporary_password: str | None = None


class KnowledgeBaseOut(Contract):
    id: UUID
    title: str
    description: str
    status: str
    created_at: datetime


class KnowledgeBaseCreate(Contract):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)


class KnowledgeBaseUpdate(Contract):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: Literal["active", "archived"] | None = None


class GrantOut(Contract):
    knowledge_base_id: UUID
    user_id: UUID
    permission: str
    created_at: datetime


class GrantRequest(Contract):
    permission: Literal["read"] = "read"


# ----------------------------------------------------------------------------- documents


class DocumentVersionOut(Contract):
    id: UUID
    version_number: int
    mime_type: str
    size_bytes: int
    page_count: int | None
    extraction_status: str
    index_status: str
    needs_review: bool
    review_acknowledged: bool
    error_code: str | None
    error_message: str | None
    created_at: datetime
    published_at: datetime | None
    duplicate_of_document_id: UUID | None = None


class DocumentOut(Contract):
    id: UUID
    knowledge_base_id: UUID
    display_name: str
    status: str  # queued | processing | review | ready | duplicate | failed
    current_version: DocumentVersionOut | None
    latest_version: DocumentVersionOut | None
    active_job_id: UUID | None = None
    created_at: datetime
    updated_at: datetime


class DocumentList(Contract):
    items: list[DocumentOut]
    total: int
    offset: int
    limit: int


class UploadAccepted(Contract):
    document_id: UUID
    version_id: UUID
    job_id: UUID
    duplicate: bool = False


class PageOut(Contract):
    page_number: int
    printed_label: str | None
    method: str
    quality: dict[str, float]
    warnings: list[str]
    needs_review: bool
    text: str


class OcrRetryRequest(Contract):
    dpi: int = Field(default=300, ge=150, le=600)
    languages: Literal["hye", "hye+eng", "hye+rus", "hye+eng+rus"] = "hye"


class JobOut(Contract):
    id: UUID
    type: str
    status: str
    stage: str
    attempt: int
    max_attempts: int
    document_id: UUID | None
    version_id: UUID | None
    progress: dict[str, Any]
    error_code: str | None
    error_message: str | None
    cancel_requested: bool
    created_at: datetime
    updated_at: datetime


# ----------------------------------------------------------------------------- chat


class ConversationCreate(Contract):
    knowledge_base_ids: list[UUID] = Field(min_length=1, max_length=50)
    title: str = Field(default="", max_length=200)


class ConversationOut(Contract):
    id: UUID
    title: str
    knowledge_base_ids: list[UUID]
    created_at: datetime
    updated_at: datetime


class SourceOut(Contract):
    marker: str
    document_id: UUID
    version_id: UUID
    title: str
    location: str
    pages: list[int]
    anchors: list[str]
    excerpt: str
    is_current_version: bool


class AnswerParagraphOut(Contract):
    text: str
    source_ids: list[str]


class StageTimingOut(Contract):
    stage: str
    ms: int
    calls: int


class LLMCallOut(Contract):
    purpose: str  # rewrite | generate | repair
    model: str
    duration_ms: int
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    load_ms: int | None = None
    prompt_eval_ms: int | None = None
    eval_ms: int | None = None
    tokens_per_second: float | None = None


class RunTimingsOut(Contract):
    """Wall-clock breakdown of one chat run. Time not covered by any stage is total_ms - sum(stages)."""

    total_ms: int
    stages: list[StageTimingOut]
    llm_calls: list[LLMCallOut] = Field(default_factory=list)


class MessageOut(Contract):
    id: UUID
    role: Literal["user", "assistant"]
    text: str
    answer_status: str | None
    paragraphs: list[AnswerParagraphOut] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    sources: list[SourceOut] = Field(default_factory=list)
    redacted: bool = False
    created_at: datetime
    run_id: UUID | None = None
    timings: RunTimingsOut | None = None


class ConversationDetail(Contract):
    conversation: ConversationOut
    messages: list[MessageOut]


class AskRequest(Contract):
    question: str = Field(min_length=1)
    idempotency_key: UUID
    document_ids: list[UUID] | None = Field(default=None, max_length=50)
    knowledge_base_ids: list[UUID] | None = Field(default=None, max_length=50)


class ChatEvent(Contract):
    """One NDJSON line of the progress stream."""

    seq: int
    type: Literal[
        "accepted", "queued", "retrieving", "generating", "validating", "answer", "error", "heartbeat", "done"
    ]
    run_id: UUID | None = None
    data: dict[str, Any] = Field(default_factory=dict)


class ChatRunOut(Contract):
    id: UUID
    conversation_id: UUID
    status: str
    error_code: str | None
    message: MessageOut | None
    created_at: datetime
    finished_at: datetime | None
    timings: RunTimingsOut | None = None


class StageLatencyOut(Contract):
    stage: str
    n: int
    p50_ms: int | None
    p95_ms: int | None
    max_ms: int | None
    share: float  # fraction of summed run time spent in this stage


class RecentRunTimingOut(Contract):
    run_id: UUID
    status: str
    error_code: str | None
    created_at: datetime
    timings: RunTimingsOut


class ChatLatencyOut(Contract):
    """Workspace latency summary over successful runs. Contains no questions, answers or user identities."""

    window_hours: int
    runs: int
    by_status: dict[str, int]
    total: StageLatencyOut
    stages: list[StageLatencyOut]
    recent: list[RecentRunTimingOut]


class FeedbackRequest(Contract):
    rating: Literal[-1, 1]
    category: Literal["wrong", "unsupported", "incomplete", "language", "good", "other"] | None = None
    comment: str | None = Field(default=None, max_length=2000)


class FeedbackOut(Contract):
    message_id: UUID
    rating: int
    category: str | None
    comment: str | None
    created_at: datetime


class HealthOut(Contract):
    status: Literal["ok", "degraded", "unavailable"]
    checks: dict[str, str] = Field(default_factory=dict)
