"""Map application views to public contracts."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from application.chat import MessageView
from application.documents import DocumentView
from contracts.v1 import (
    AnswerParagraphOut,
    DocumentOut,
    DocumentVersionOut,
    JobOut,
    KnowledgeBaseOut,
    MessageOut,
    RunTimingsOut,
    SourceOut,
    UserOut,
)
from domain.models import Job
from domain.permissions import Role
from domain.records import KnowledgeBaseRecord, UserRecord, VersionRecord


def version_out(v: VersionRecord | None) -> DocumentVersionOut | None:
    if v is None:
        return None
    return DocumentVersionOut(
        id=v.id,
        version_number=v.version_number,
        mime_type=v.mime_type,
        size_bytes=v.size_bytes,
        page_count=v.page_count,
        extraction_status=v.extraction_status.value,
        index_status=v.index_status.value,
        needs_review=v.needs_review,
        review_acknowledged=v.review_acknowledged,
        error_code=v.error_code,
        error_message=v.error_message,
        created_at=v.created_at,
        published_at=v.published_at,
        duplicate_of_document_id=v.duplicate_of_document_id,
    )


def document_out(view: DocumentView) -> DocumentOut:
    d = view.document
    return DocumentOut(
        id=d.id,
        knowledge_base_id=d.knowledge_base_id,
        display_name=d.display_name,
        status=view.status,
        current_version=version_out(view.current),
        latest_version=version_out(view.latest),
        active_job_id=view.active_job_id,
        created_at=d.created_at,
        updated_at=d.updated_at,
    )


def kb_out(k: KnowledgeBaseRecord) -> KnowledgeBaseOut:
    return KnowledgeBaseOut(id=k.id, title=k.title, description=k.description, status=k.status, created_at=k.created_at)


def user_out(u: UserRecord, role: Role) -> UserOut:
    return UserOut(
        id=u.id,
        username=u.username,
        email=u.email,
        role=role.value,
        is_active=u.is_active,
        must_change_password=u.must_change_password,
        created_at=u.created_at,
    )


def job_out(j: Job) -> JobOut:
    return JobOut(
        id=j.id,
        type=j.type.value,
        status=j.status.value,
        stage=j.stage,
        attempt=j.attempt,
        max_attempts=j.max_attempts,
        document_id=j.document_id,
        version_id=j.version_id,
        progress=dict(j.progress),
        error_code=j.error_code,
        error_message=j.error_message,
        cancel_requested=j.cancel_requested,
        created_at=j.created_at,
        updated_at=j.updated_at,
    )


def message_out(m: MessageView) -> MessageOut:
    return MessageOut(
        id=m.id,
        role=m.role,  # type: ignore[arg-type]
        text=m.text,
        answer_status=m.answer_status,
        paragraphs=[AnswerParagraphOut(text=p["text"], source_ids=list(p.get("source_ids", []))) for p in m.paragraphs],
        limitations=list(m.limitations),
        sources=[
            SourceOut(
                marker=s.marker,
                document_id=s.document_id,
                version_id=s.version_id,
                title=s.title,
                location=s.location,
                pages=list(s.pages),
                anchors=list(s.anchors),
                excerpt=s.excerpt,
                is_current_version=s.is_current_version,
            )
            for s in m.sources
        ],
        redacted=m.redacted,
        created_at=m.created_at,
        run_id=m.run_id,
        timings=timings_out(m.timings),
    )


def timings_out(t: Mapping[str, Any] | None) -> RunTimingsOut | None:
    return RunTimingsOut.model_validate(t) if t else None
