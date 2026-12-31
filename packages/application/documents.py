"""Document use cases: upload admission, versions, reindex, deletion, review, source access."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import BinaryIO, Protocol
from uuid import UUID

from application.authorization import PolicyAuthorizationService, readable_kb_ids, require
from application.processing import ProcessingConfig
from domain.errors import Conflict, NotFound, PayloadTooLarge, RateLimited, ValidationFailed
from domain.models import ExtractionStatus, IndexStatus, Job, JobStatus, JobType, Principal
from domain.permissions import Permission
from domain.ports import BlobStore, RateLimiter, StagedBlob, UnitOfWork, UnitOfWorkFactory
from domain.records import DocumentRecord, PageRecord, VersionRecord

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
SUPPORTED_EXTENSIONS = {".pdf": PDF_MIME, ".docx": DOCX_MIME}


@dataclass(frozen=True, slots=True)
class FileInfo:
    mime_type: str
    page_count: int | None


class FileInspector(Protocol):
    def inspect(self, path: str, head: bytes, declared_extension: str, *, max_pages: int) -> FileInfo: ...


class PageRenderer(Protocol):
    def render_png(self, path: str, page_number: int, *, max_pixels: int) -> bytes: ...


@dataclass(frozen=True, slots=True)
class UploadResult:
    document_id: UUID
    version_id: UUID
    job_id: UUID
    duplicate: bool


@dataclass(frozen=True, slots=True)
class DocumentView:
    document: DocumentRecord
    current: VersionRecord | None
    latest: VersionRecord | None
    status: str
    active_job_id: UUID | None


_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def sanitize_display_name(filename: str) -> str:
    name = unicodedata.normalize("NFC", filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    name = _CONTROL.sub("", name).strip().strip(".")
    if not name:
        raise ValidationFailed("Ֆայլի անունը դատարկ է։", code="invalid_filename")
    if len(name) > 255:  # file-system limit; official titles of Central Bank decisions exceed 200
        raise ValidationFailed("Ֆայլի անունը չափազանց երկար է (առավելագույնը 255 նիշ)։", code="invalid_filename")
    return name


def extension_of(name: str) -> str:
    dot = name.rfind(".")
    return name[dot:].lower() if dot >= 0 else ""


def derive_status(current: VersionRecord | None, latest: VersionRecord | None, job: Job | None) -> str:
    target = latest or current
    if target is None:
        return "queued"
    if target.index_status is IndexStatus.PUBLISHED:
        return "ready"
    if (
        target.needs_review
        and not target.review_acknowledged
        and target.extraction_status is ExtractionStatus.NEEDS_REVIEW
    ):
        return "review"
    if target.index_status is IndexStatus.DUPLICATE:
        return "duplicate"
    if (
        target.index_status in (IndexStatus.FAILED, IndexStatus.CANCELLED)
        or target.extraction_status is ExtractionStatus.FAILED
    ):
        return "failed"
    if job is not None and job.status in (JobStatus.PENDING, JobStatus.QUEUED):
        return "queued"
    return "processing"


class DocumentService:
    def __init__(
        self,
        uow: UnitOfWorkFactory,
        blobs: BlobStore,
        inspector: FileInspector,
        renderer: PageRenderer,
        limiter: RateLimiter,
        processing: ProcessingConfig,
        *,
        max_upload_bytes: int,
        max_pages: int,
        uploads_per_minute: int,
        job_max_attempts: int,
        preview_max_pixels: int = 2_500_000,
    ) -> None:
        self.uow = uow
        self.blobs = blobs
        self.inspector = inspector
        self.renderer = renderer
        self.limiter = limiter
        self.processing = processing
        self.max_upload_bytes = max_upload_bytes
        self.max_pages = max_pages
        self.uploads_per_minute = uploads_per_minute
        self.job_max_attempts = job_max_attempts
        self.preview_max_pixels = preview_max_pixels

    # ------------------------------------------------------------------ helpers
    def _writable_kb(self, uow: UnitOfWork, principal: Principal, kb_id: UUID) -> None:
        require(principal, Permission.DOCUMENT_WRITE)
        kb = uow.kbs.get(principal.workspace_id, kb_id)
        if kb is None:
            raise NotFound("Գիտելիքների բազան չի գտնվել։", code="knowledge_base_not_found")
        if kb.status != "active":
            raise Conflict("Արխիվացված բազայում չի կարելի վերբեռնել։", code="knowledge_base_archived")

    def _stage_and_inspect(
        self, principal: Principal, stream: BinaryIO, filename: str
    ) -> tuple[StagedBlob, FileInfo, str]:
        if not self.limiter.hit(f"upload:{principal.user_id}", limit=self.uploads_per_minute, window_seconds=60):
            raise RateLimited()
        display_name = sanitize_display_name(filename)
        ext = extension_of(display_name)
        if ext not in SUPPORTED_EXTENSIONS:
            raise ValidationFailed("Աջակցվում են միայն PDF և DOCX ֆայլեր։", code="unsupported_file_type")
        try:
            staged = self.blobs.stage(stream, max_bytes=self.max_upload_bytes)
        except PayloadTooLarge as exc:
            raise PayloadTooLarge(
                f"Ֆայլը գերազանցում է {self.max_upload_bytes // (1024 * 1024)} ՄԲ սահմանաչափը։", code="file_too_large"
            ) from exc
        if staged.size_bytes == 0:
            self.blobs.discard(staged)
            raise ValidationFailed("Ֆայլը դատարկ է։", code="empty_file")
        try:
            info = self.inspector.inspect(staged.path, staged.head, ext, max_pages=self.max_pages)
        except BaseException:
            self.blobs.discard(staged)
            raise
        return staged, info, display_name

    def _enqueue(
        self,
        uow: UnitOfWork,
        workspace_id: UUID,
        job_type: JobType,
        *,
        document_id: UUID | None,
        version_id: UUID | None,
        payload: dict[str, object] | None = None,
    ) -> Job:
        job = uow.jobs.create(
            workspace_id,
            job_type,
            document_id=document_id,
            version_id=version_id,
            payload=payload or {},
            max_attempts=self.job_max_attempts,
        )
        uow.outbox.add(job.id, job_type.value)
        return job

    def _commit_blob(self, principal: Principal, staged: StagedBlob) -> str:
        key = f"ws/{principal.workspace_id}/{staged.sha256}"
        self.blobs.commit(staged, key)
        return key

    def _release_orphan(self, key: str) -> None:
        with self.uow() as uow:
            if uow.versions.count_blob_references(key) == 0:
                self.blobs.delete(key)

    def _check_quota(self, uow: UnitOfWork, principal: Principal, size: int) -> None:
        ws = uow.workspaces.get(principal.workspace_id)
        assert ws is not None
        if uow.workspaces.storage_used_bytes(ws.id) + size > ws.storage_quota_bytes:
            raise PayloadTooLarge("Աշխատատարածքի պահեստի սահմանաչափը սպառված է։", code="quota_exceeded")

    # ------------------------------------------------------------------ upload
    def upload(self, principal: Principal, kb_id: UUID, filename: str, stream: BinaryIO) -> UploadResult:
        with self.uow() as uow:
            self._writable_kb(uow, principal, kb_id)
        staged, info, display_name = self._stage_and_inspect(principal, stream, filename)
        fingerprint = self.processing.fingerprint
        with self.uow() as uow:
            # Same bytes in the same KB are one document; new processing settings are applied via reindex.
            dup = uow.documents.find_duplicate(principal.workspace_id, kb_id, staged.sha256, None)
            if dup is not None:
                self.blobs.discard(staged)
                doc, ver = dup
                jobs = uow.jobs.active_for_version(ver.id)
                job_id = jobs[0].id if jobs else self._latest_job_id(uow, ver.id)
                return UploadResult(doc.id, ver.id, job_id, duplicate=True)
            self._check_quota(uow, principal, staged.size_bytes)
        key = self._commit_blob(principal, staged)
        try:
            with self.uow() as uow:
                self._writable_kb(uow, principal, kb_id)
                doc = uow.documents.create(principal.workspace_id, kb_id, display_name, principal.user_id)
                ver = uow.versions.create(
                    principal.workspace_id,
                    doc.id,
                    staged.sha256,
                    key,
                    info.mime_type,
                    staged.size_bytes,
                    processing_revision=1,
                    processing_fingerprint=fingerprint,
                )
                if info.page_count is not None:
                    uow.versions.update(ver.id, page_count=info.page_count)
                uow.documents.set_latest_version(doc.id, ver.id)
                job = self._enqueue(
                    uow, principal.workspace_id, JobType.INGEST_VERSION, document_id=doc.id, version_id=ver.id
                )
                uow.audit.add(
                    "document.upload",
                    "ok",
                    workspace_id=principal.workspace_id,
                    actor_id=principal.user_id,
                    object_type="document",
                    object_id=doc.id,
                    details={"size": staged.size_bytes, "mime": info.mime_type},
                )
                uow.commit()
        except BaseException:
            self._release_orphan(key)
            raise
        return UploadResult(doc.id, ver.id, job.id, duplicate=False)

    @staticmethod
    def _latest_job_id(uow: UnitOfWork, version_id: UUID) -> UUID:
        job = uow.jobs.latest_for_version(version_id)
        if job is None:
            raise Conflict("Այս ֆայլն արդեն վերբեռնված է։", code="duplicate_document")
        return job.id

    def upload_new_version(
        self, principal: Principal, document_id: UUID, filename: str, stream: BinaryIO
    ) -> UploadResult:
        with self.uow() as uow:
            doc = self._writable_document(uow, principal, document_id)
        staged, info, _display = self._stage_and_inspect(principal, stream, filename)
        fingerprint = self.processing.fingerprint
        with self.uow() as uow:
            for ver in uow.versions.list_for_document(document_id):
                same = ver.checksum_sha256 == staged.sha256 and ver.processing_fingerprint == fingerprint
                if same and ver.index_status in (IndexStatus.PENDING, IndexStatus.INDEXING, IndexStatus.PUBLISHED):
                    self.blobs.discard(staged)
                    jobs = uow.jobs.active_for_version(ver.id)
                    if jobs:
                        return UploadResult(doc.id, ver.id, jobs[0].id, duplicate=True)
                    raise Conflict("Այս տարբերակն արդեն մշակված է։", code="duplicate_version")
            self._check_quota(uow, principal, staged.size_bytes)
        key = self._commit_blob(principal, staged)
        try:
            with self.uow() as uow:
                doc = self._writable_document(uow, principal, document_id, for_update=True)
                ver = uow.versions.create(
                    principal.workspace_id,
                    doc.id,
                    staged.sha256,
                    key,
                    info.mime_type,
                    staged.size_bytes,
                    processing_revision=1,
                    processing_fingerprint=fingerprint,
                )
                if info.page_count is not None:
                    uow.versions.update(ver.id, page_count=info.page_count)
                uow.documents.set_latest_version(doc.id, ver.id)
                job = self._enqueue(
                    uow, principal.workspace_id, JobType.INGEST_VERSION, document_id=doc.id, version_id=ver.id
                )
                uow.audit.add(
                    "document.version",
                    "ok",
                    workspace_id=principal.workspace_id,
                    actor_id=principal.user_id,
                    object_type="document",
                    object_id=doc.id,
                )
                uow.commit()
        except BaseException:
            self._release_orphan(key)
            raise
        return UploadResult(doc.id, ver.id, job.id, duplicate=False)

    def _writable_document(
        self, uow: UnitOfWork, principal: Principal, document_id: UUID, *, for_update: bool = False
    ) -> DocumentRecord:
        require(principal, Permission.DOCUMENT_WRITE)
        doc = uow.documents.get(principal.workspace_id, document_id, for_update=for_update)
        if doc is None or doc.deleted_at is not None:
            raise NotFound("Փաստաթուղթը չի գտնվել։", code="document_not_found")
        self._writable_kb(uow, principal, doc.knowledge_base_id)
        return doc

    def reindex(self, principal: Principal, document_id: UUID) -> UploadResult:
        """New processing revision from the same original bytes; the current version stays live."""
        with self.uow() as uow:
            doc = self._writable_document(uow, principal, document_id, for_update=True)
            versions = uow.versions.list_for_document(doc.id)
            base = next((v for v in versions if v.id == doc.current_version_id), None) or (
                versions[-1] if versions else None
            )
            if base is None:
                raise Conflict("Փաստաթուղթը տարբերակ չունի։", code="no_version")
            in_progress = [v for v in versions if v.index_status in (IndexStatus.PENDING, IndexStatus.INDEXING)]
            if in_progress:
                raise Conflict("Փաստաթուղթն արդեն մշակվում է։", code="already_processing")
            ver = uow.versions.create(
                principal.workspace_id,
                doc.id,
                base.checksum_sha256,
                base.blob_key,
                base.mime_type,
                base.size_bytes,
                processing_revision=max(v.processing_revision for v in versions) + 1,
                processing_fingerprint=self.processing.fingerprint,
            )
            uow.versions.update(ver.id, page_count=base.page_count)
            uow.documents.set_latest_version(doc.id, ver.id)
            job = self._enqueue(
                uow, principal.workspace_id, JobType.INGEST_VERSION, document_id=doc.id, version_id=ver.id
            )
            uow.audit.add(
                "document.reindex",
                "ok",
                workspace_id=principal.workspace_id,
                actor_id=principal.user_id,
                object_type="document",
                object_id=doc.id,
            )
            uow.commit()
            return UploadResult(doc.id, ver.id, job.id, duplicate=False)

    def delete(self, principal: Principal, document_id: UUID) -> UUID:
        with self.uow() as uow:
            doc = self._writable_document(uow, principal, document_id, for_update=True)
            uow.documents.tombstone(doc.id)  # immediately hidden from every retrieval/source path
            for ver in uow.versions.list_for_document(doc.id):
                for job in uow.jobs.active_for_version(ver.id):
                    uow.jobs.request_cancel(job.id)
            uow.workspaces.bump_revision(principal.workspace_id)
            for dup in uow.versions.duplicates_of(doc.id):  # their text is no longer indexed: process them again
                uow.versions.update(dup.id, index_status=IndexStatus.PENDING, duplicate_of_document_id=None)
                self._enqueue(
                    uow,
                    principal.workspace_id,
                    JobType.INGEST_VERSION,
                    document_id=dup.document_id,
                    version_id=dup.id,
                )
            job = self._enqueue(
                uow, principal.workspace_id, JobType.PURGE_DOCUMENT, document_id=doc.id, version_id=None
            )
            uow.audit.add(
                "document.delete",
                "ok",
                workspace_id=principal.workspace_id,
                actor_id=principal.user_id,
                object_type="document",
                object_id=doc.id,
            )
            uow.commit()
            return job.id

    def acknowledge_review(self, principal: Principal, document_id: UUID, version_id: UUID) -> UUID:
        require(principal, Permission.DOCUMENT_REVIEW)
        with self.uow() as uow:
            doc = self._writable_document(uow, principal, document_id, for_update=True)
            ver = uow.versions.get(version_id)
            if ver is None or ver.document_id != doc.id:
                raise NotFound()
            if ver.extraction_status is not ExtractionStatus.NEEDS_REVIEW:
                raise Conflict("Այս տարբերակը վերանայման կարիք չունի։", code="review_not_required")
            uow.versions.update(
                ver.id,
                review_acknowledged_by=principal.user_id,
                review_acknowledged_at=datetime.now(UTC),
                index_status=IndexStatus.PENDING,
            )
            job = self._enqueue(
                uow,
                principal.workspace_id,
                JobType.INGEST_VERSION,
                document_id=doc.id,
                version_id=ver.id,
                payload={"resume_after_review": True},
            )
            uow.audit.add(
                "document.review_ack",
                "ok",
                workspace_id=principal.workspace_id,
                actor_id=principal.user_id,
                object_type="version",
                object_id=ver.id,
            )
            uow.commit()
            return job.id

    def retry_ocr(
        self, principal: Principal, document_id: UUID, version_id: UUID, page: int, *, dpi: int, languages: str
    ) -> UUID:
        require(principal, Permission.DOCUMENT_REVIEW)
        with self.uow() as uow:
            doc = self._writable_document(uow, principal, document_id, for_update=True)
            ver = uow.versions.get(version_id)
            if ver is None or ver.document_id != doc.id or ver.mime_type != PDF_MIME:
                raise NotFound()
            if ver.page_count is not None and not 1 <= page <= ver.page_count:
                raise NotFound("Էջը չի գտնվել։")
            if uow.jobs.active_for_version(ver.id):
                raise Conflict("Տարբերակն արդեն մշակվում է։", code="already_processing")
            uow.versions.update(ver.id, index_status=IndexStatus.PENDING)
            job = self._enqueue(
                uow,
                principal.workspace_id,
                JobType.INGEST_VERSION,
                document_id=doc.id,
                version_id=ver.id,
                payload={"rerun_ocr": {"page": page, "dpi": dpi, "languages": languages}},
            )
            uow.commit()
            return job.id

    # ------------------------------------------------------------------ reads
    def _view(self, uow: UnitOfWork, doc: DocumentRecord) -> DocumentView:
        versions = {v.id: v for v in uow.versions.list_for_document(doc.id)}
        current = versions.get(doc.current_version_id) if doc.current_version_id else None
        latest = versions.get(doc.latest_version_id) if doc.latest_version_id else None
        job = None
        if latest is not None:
            active = uow.jobs.active_for_version(latest.id)
            job = active[0] if active else None
        return DocumentView(doc, current, latest, derive_status(current, latest, job), job.id if job else None)

    def list_documents(
        self, principal: Principal, kb_ids: Sequence[UUID] | None, offset: int, limit: int
    ) -> tuple[list[DocumentView], int]:
        with self.uow() as uow:
            readable = readable_kb_ids(uow, principal)
            wanted = readable if kb_ids is None else frozenset(kb_ids) & readable
            docs, total = uow.documents.list(principal.workspace_id, wanted, offset, min(limit, 200))
            views = [self._view(uow, d) for d in docs]
            if not principal.can(Permission.DOCUMENT_WRITE):
                views = [v for v in views if v.current is not None]  # clients see searchable documents only
            return views, total

    def get(self, principal: Principal, document_id: UUID) -> DocumentView:
        with self.uow() as uow:
            doc = PolicyAuthorizationService.readable_document(uow, principal, document_id)
            view = self._view(uow, doc)
            if view.current is None and not principal.can(Permission.DOCUMENT_WRITE):
                raise NotFound("Փաստաթուղթը չի գտնվել։", code="document_not_found")
            return view

    def _readable_version(
        self, uow: UnitOfWork, principal: Principal, document_id: UUID, version_id: UUID
    ) -> VersionRecord:
        doc = PolicyAuthorizationService.readable_document(uow, principal, document_id)
        ver = uow.versions.get(version_id)
        if ver is None or ver.document_id != doc.id:
            raise NotFound()
        if ver.id != doc.current_version_id and not principal.can(Permission.SOURCE_READ_HISTORIC):
            raise NotFound()
        return ver

    def open_source(self, principal: Principal, document_id: UUID, version_id: UUID) -> tuple[BinaryIO, str, str, int]:
        with self.uow() as uow:
            ver = self._readable_version(uow, principal, document_id, version_id)
            doc = uow.documents.get(principal.workspace_id, document_id)
            assert doc is not None
            uow.audit.add(
                "source.download",
                "ok",
                workspace_id=principal.workspace_id,
                actor_id=principal.user_id,
                object_type="version",
                object_id=ver.id,
            )
            uow.commit()
        return self.blobs.open(ver.blob_key), doc.display_name, ver.mime_type, ver.size_bytes

    def render_page(self, principal: Principal, document_id: UUID, version_id: UUID, page: int) -> bytes:
        with self.uow() as uow:
            ver = self._readable_version(uow, principal, document_id, version_id)
        if ver.mime_type != PDF_MIME:
            raise NotFound("Էջի նախադիտումը հասանելի չէ Word ֆայլերի համար։", code="preview_unavailable")
        if ver.page_count is None or not 1 <= page <= ver.page_count:
            raise NotFound("Էջը չի գտնվել։")
        return self.renderer.render_png(self.blobs.local_path(ver.blob_key), page, max_pixels=self.preview_max_pixels)

    def list_pages(self, principal: Principal, document_id: UUID, version_id: UUID) -> list[PageRecord]:
        require(principal, Permission.DOCUMENT_REVIEW)
        with self.uow() as uow:
            self._readable_version(uow, principal, document_id, version_id)
            return uow.pages.list(version_id)

    def versions(self, principal: Principal, document_id: UUID) -> list[VersionRecord]:
        require(principal, Permission.DOCUMENT_WRITE)
        with self.uow() as uow:
            doc = PolicyAuthorizationService.readable_document(uow, principal, document_id)
            return uow.versions.list_for_document(doc.id)

    # ------------------------------------------------------------------ jobs
    def get_job(self, principal: Principal, job_id: UUID) -> Job:
        require(principal, Permission.JOB_READ)
        with self.uow() as uow:
            job = uow.jobs.get(job_id)
            if job is None or job.workspace_id != principal.workspace_id:
                raise NotFound("Առաջադրանքը չի գտնվել։")
            return job

    def cancel_job(self, principal: Principal, job_id: UUID) -> Job:
        require(principal, Permission.DOCUMENT_WRITE)
        with self.uow() as uow:
            job = uow.jobs.get(job_id)
            if job is None or job.workspace_id != principal.workspace_id:
                raise NotFound("Առաջադրանքը չի գտնվել։")
            if job.type is not JobType.INGEST_VERSION:
                raise Conflict("Այս առաջադրանքը չի կարող չեղարկվել։", code="not_cancellable")
            uow.jobs.request_cancel(job_id)
            uow.audit.add(
                "job.cancel",
                "ok",
                workspace_id=principal.workspace_id,
                actor_id=principal.user_id,
                object_type="job",
                object_id=job_id,
            )
            uow.commit()
            updated = uow.jobs.get(job_id)
            assert updated is not None
            return updated
