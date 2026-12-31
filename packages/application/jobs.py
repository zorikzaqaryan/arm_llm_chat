"""Durable job execution: leases with fencing, staged ingestion, publication, cleanup, reconciliation.

Celery only transports job IDs. All state lives in PostgreSQL; every write that depends on
ownership of a job checks the lease token, so a duplicate or stale delivery cannot publish.
"""

from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from application.artifacts import dump_document, load_document, replace_page
from application.profiles import EmbeddingProfiles, chunk_id, point_id
from application.sparse import SparseEncoder
from domain.errors import (
    DomainError,
    JobCancelled,
    LeaseLost,
    PermanentJobError,
    ServiceUnavailable,
    TransientJobError,
    ValidationFailed,
)
from domain.models import (
    ExtractedDocument,
    ExtractionStatus,
    IndexStatus,
    Job,
    JobStatus,
    JobType,
    Lease,
    LexicalPoint,
    VectorPoint,
)
from domain.ports import (
    BlobStore,
    Chunker,
    EmbeddingClient,
    Extractor,
    JobQueue,
    LexicalStore,
    UnitOfWorkFactory,
    VectorIndex,
)
from domain.text import text_sha256

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class JobSettings:
    lease_seconds: int
    backoff_base_seconds: int
    embedding_batch_size: int
    requeue_after_seconds: int
    chat_run_stale_seconds: int
    deleted_retention_days: int
    orphan_blob_grace_seconds: int = 3600
    job_retention_days: int = 7
    session_retention_days: int = 30


PRUNABLE_JOB_TYPES = (JobType.RECONCILE, JobType.CLEANUP_VERSION, JobType.PURGE_DOCUMENT)
LEXICAL_BATCH = 256


class JobContext:
    def __init__(self, uow: UnitOfWorkFactory, lease: Lease, job: Job, settings: JobSettings) -> None:
        self.uow = uow
        self.lease = lease
        self.job = job
        self.settings = settings
        self._last_beat = time.monotonic()

    def checkpoint(self, stage: str, **progress: Any) -> None:
        """Persist progress, extend the lease, and honour cancellation between stages/batches."""
        with self.uow() as uow:
            if uow.jobs.is_cancel_requested(self.job.id):
                raise JobCancelled()
            self.lease = uow.jobs.heartbeat(self.lease, self.settings.lease_seconds)
            uow.jobs.set_stage(self.lease, stage, {"stage": stage, **progress})
            uow.commit()
        self._last_beat = time.monotonic()

    def cancelled(self) -> bool:
        if time.monotonic() - self._last_beat > 30:
            with self.uow() as uow:
                if uow.jobs.is_cancel_requested(self.job.id):
                    return True
                self.lease = uow.jobs.heartbeat(self.lease, self.settings.lease_seconds)
                uow.commit()
            self._last_beat = time.monotonic()
        return False


class JobRunner:
    def __init__(
        self,
        uow: UnitOfWorkFactory,
        *,
        blobs: BlobStore,
        extractor: Extractor | None,
        chunker_factory: Callable[[], Chunker] | None,
        embedder: EmbeddingClient,
        vectors: VectorIndex,
        queue: JobQueue,
        settings: JobSettings,
        lexical: LexicalStore | None = None,
        sparse_encoder: SparseEncoder | None = None,
    ) -> None:
        self.uow = uow
        self.blobs = blobs
        self.extractor = extractor
        self.chunker_factory = chunker_factory
        self.embedder = embedder
        self.vectors = vectors
        self.queue = queue
        self.settings = settings
        self.lexical = lexical
        self.sparse_encoder = sparse_encoder or SparseEncoder()
        self.profiles = EmbeddingProfiles(uow, embedder, vectors)

    # ================================================================== dispatch
    def run(self, job_id: UUID) -> JobStatus | None:
        with self.uow() as uow:
            lease = uow.jobs.claim(job_id, self.settings.lease_seconds)
            uow.commit()
            job = uow.jobs.get(job_id)
        if lease is None or job is None:
            log.info("job %s not claimable (duplicate delivery, finished, or cancelled)", job_id)
            return None
        ctx = JobContext(self.uow, lease, job, self.settings)
        handler = {
            JobType.INGEST_VERSION: self._ingest,
            JobType.CLEANUP_VERSION: self._cleanup_version,
            JobType.PURGE_DOCUMENT: self._purge_document,
            JobType.RECONCILE: self._reconcile,
        }[job.type]
        started = time.monotonic()
        try:
            status = handler(ctx)
            log.info(
                "job %s %s finished status=%s in %.1fs",
                job.id,
                job.type.value,
                status.value,
                time.monotonic() - started,
            )
            return status
        except LeaseLost:
            log.warning("job %s lost its lease; another worker owns it", job.id)
            return None
        except JobCancelled:
            self._on_cancel(ctx)
            return JobStatus.CANCELLED
        except (PermanentJobError, ValidationFailed) as exc:
            self._on_failure(ctx, exc.code, exc.message, permanent=True)
            return JobStatus.FAILED
        except (TransientJobError, ServiceUnavailable) as exc:
            return self._on_failure(ctx, exc.code, exc.message, permanent=False)
        except DomainError as exc:
            self._on_failure(ctx, exc.code, exc.message, permanent=True)
            return JobStatus.FAILED
        except Exception as exc:
            log.exception("job %s failed unexpectedly", job.id)
            return self._on_failure(ctx, "internal_error", type(exc).__name__, permanent=False)

    def _on_failure(self, ctx: JobContext, code: str, message: str, *, permanent: bool) -> JobStatus:
        job = ctx.job
        with self.uow() as uow:
            try:
                if not permanent:
                    delay = self.settings.backoff_base_seconds * (2 ** max(job.attempt, 0))
                    delay = int(delay * random.uniform(0.8, 1.2))  # jitter
                    if uow.jobs.release_for_retry(
                        ctx.lease, error_code=code, error_message=message, delay_seconds=delay
                    ):
                        uow.commit()
                        log.warning("job %s transient failure %s; retry in %ss", job.id, code, delay)
                        return JobStatus.PENDING
                else:
                    uow.jobs.finish(ctx.lease, JobStatus.FAILED, error_code=code, error_message=message)
                if job.version_id is not None and job.type is JobType.INGEST_VERSION:
                    uow.versions.update(
                        job.version_id, index_status=IndexStatus.FAILED, error_code=code, error_message=message[:1000]
                    )
                    self._enqueue(uow, job.workspace_id, JobType.CLEANUP_VERSION, job.document_id, job.version_id)
                    self._release_duplicates(uow, job)
                uow.commit()
            except LeaseLost:
                return JobStatus.FAILED
        log.error("job %s failed permanently: %s", job.id, code)
        return JobStatus.FAILED

    def _on_cancel(self, ctx: JobContext) -> None:
        job = ctx.job
        with self.uow() as uow:
            try:
                uow.jobs.finish(ctx.lease, JobStatus.CANCELLED, error_code="cancelled")
            except LeaseLost:
                return
            if job.version_id is not None and job.type is JobType.INGEST_VERSION:
                ver = uow.versions.get(job.version_id)
                if ver is not None and ver.index_status is not IndexStatus.PUBLISHED:
                    uow.versions.update(job.version_id, index_status=IndexStatus.CANCELLED)
                    self._enqueue(uow, job.workspace_id, JobType.CLEANUP_VERSION, job.document_id, job.version_id)
                    self._release_duplicates(uow, job)
            uow.commit()

    def _release_duplicates(self, uow: Any, job: Job) -> None:
        """The original no longer provides this text (failed, cancelled or replaced): process its duplicates."""
        if job.document_id is None:
            return
        for dup in uow.versions.duplicates_of(job.document_id):
            uow.versions.update(dup.id, index_status=IndexStatus.PENDING, duplicate_of_document_id=None)
            self._enqueue(uow, job.workspace_id, JobType.INGEST_VERSION, dup.document_id, dup.id)

    @staticmethod
    def _enqueue(
        uow: Any,
        workspace_id: UUID,
        job_type: JobType,
        document_id: UUID | None,
        version_id: UUID | None,
        payload: dict[str, Any] | None = None,
    ) -> Job:
        job: Job = uow.jobs.create(
            workspace_id,
            job_type,
            document_id=document_id,
            version_id=version_id,
            payload=payload or {},
            max_attempts=5,
        )
        uow.outbox.add(job.id, job_type.value)
        return job

    # ================================================================== ingestion
    def _load_targets(self, ctx: JobContext) -> tuple[Any, Any]:
        job = ctx.job
        assert job.document_id and job.version_id
        with self.uow() as uow:
            doc = uow.documents.get(job.workspace_id, job.document_id)
            ver = uow.versions.get(job.version_id)
        if doc is None or ver is None or doc.deleted_at is not None:
            raise JobCancelled()  # tombstoned: never (re)create a deleted document
        if ver.index_status in (IndexStatus.SUPERSEDED, IndexStatus.CANCELLED, IndexStatus.PUBLISHED):
            raise JobCancelled()
        return doc, ver

    def _ingest(self, ctx: JobContext) -> JobStatus:
        if self.extractor is None or self.chunker_factory is None:
            raise TransientJobError("this process cannot run ingestion", code="wrong_queue")
        job = ctx.job
        payload = self._payload(job.id)
        doc, ver = self._load_targets(ctx)
        ctx.checkpoint("extracting")
        with self.uow() as uow:
            uow.versions.update(
                ver.id,
                extraction_status=ExtractionStatus.RUNNING
                if ver.extraction_status is ExtractionStatus.PENDING
                else ver.extraction_status,
                index_status=IndexStatus.INDEXING,
                error_code=None,
                error_message=None,
            )
            uow.commit()

        extracted = self._extract_or_resume(ctx, ver, payload)
        doc, ver = self._load_targets(ctx)

        if extracted.needs_review and not ver.review_acknowledged:
            with self.uow() as uow:
                uow.jobs.assert_lease(ctx.lease)
                uow.versions.update(
                    ver.id,
                    extraction_status=ExtractionStatus.NEEDS_REVIEW,
                    needs_review=True,
                    index_status=IndexStatus.PENDING,
                )
                uow.jobs.finish(
                    ctx.lease,
                    JobStatus.NEEDS_REVIEW,
                    error_code="needs_review",
                    error_message="Some pages need manual review before indexing.",
                )
                uow.commit()
            return JobStatus.NEEDS_REVIEW

        # ---- same text as another document of this knowledge base: keep the file, do not index it twice
        text_hash = text_sha256(p.text for p in extracted.pages)
        if text_hash is not None:
            with self.uow() as uow:
                uow.jobs.assert_lease(ctx.lease)
                original = uow.versions.claim_text(ver.id, text_hash)
                if original is not None and doc.current_version_id is None:
                    uow.versions.update(ver.id, index_status=IndexStatus.DUPLICATE, duplicate_of_document_id=original)
                    uow.jobs.finish(ctx.lease, JobStatus.SUCCEEDED)
                    uow.audit.add(
                        "document.duplicate_text",
                        "ok",
                        workspace_id=job.workspace_id,
                        object_type="version",
                        object_id=ver.id,
                        details={"duplicate_of": str(original)},
                    )
                    uow.commit()
                    return JobStatus.SUCCEEDED
                uow.commit()

        # ---- chunking
        ctx.checkpoint("chunking", pages=len(extracted.pages))
        chunker = self.chunker_factory()
        drafts = chunker.split(extracted, title=doc.display_name)
        if not drafts:
            raise PermanentJobError("Փաստաթղթում ինդեքսավորվող տեքստ չկա։", code="no_text")
        ids = [chunk_id(ver.id, ver.processing_revision, chunker.fingerprint, d.ordinal) for d in drafts]
        with self.uow() as uow:
            uow.jobs.assert_lease(ctx.lease)
            uow.chunks.insert_many(
                job.workspace_id, doc.knowledge_base_id, doc.id, ver.id, ver.processing_revision, ids, drafts
            )
            uow.commit()
            stored = uow.chunks.count_for_version(ver.id)
        if stored != len(drafts):
            raise PermanentJobError(
                f"chunk count mismatch: expected {len(drafts)}, stored {stored}", code="chunk_mismatch"
            )

        # ---- embedding + vector index (idempotent: deterministic point IDs, skip already indexed)
        profile = self.profiles.ensure_active(job.workspace_id)
        if max(d.token_count for d in drafts) > profile.max_tokens:
            raise PermanentJobError("chunk exceeds embedding limit", code="chunk_over_limit")
        with self.uow() as uow:
            done = uow.chunk_embeddings.indexed_chunk_ids(profile.id, ver.id)
            texts = uow.chunks.retrieval_texts(ids)
        todo = [cid for cid in ids if cid not in done]
        batch = self.settings.embedding_batch_size
        for start in range(0, len(todo), batch):
            ctx.checkpoint("embedding", done=len(ids) - len(todo) + start, total=len(ids))
            part = todo[start : start + batch]
            result = self.embedder.embed_passages([texts[c] for c in part])
            if result.fingerprint != profile.fingerprint or result.dimensions != profile.dimensions:
                raise ServiceUnavailable("embedding profile changed", code="embedding_profile_mismatch")
            points = [
                VectorPoint(
                    point_id=point_id(job.workspace_id, cid, profile.fingerprint),
                    vector=vec,
                    workspace_id=job.workspace_id,
                    knowledge_base_id=doc.knowledge_base_id,
                    document_id=doc.id,
                    document_version_id=ver.id,
                    chunk_id=cid,
                    embedding_profile_id=profile.id,
                    processing_revision=ver.processing_revision,
                )
                for cid, vec in zip(part, result.vectors, strict=True)
            ]
            with self.uow() as uow:
                uow.jobs.assert_lease(ctx.lease)
                uow.chunk_embeddings.upsert_pending(profile.id, [(p.chunk_id, p.point_id) for p in points])
                uow.commit()
            self.vectors.upsert(profile, points)
            with self.uow() as uow:
                uow.chunk_embeddings.mark_indexed(profile.id, part)
                uow.commit()

        # ---- keyword index (idempotent: point id = chunk id; text from the canonical store)
        if self.lexical is not None:
            ctx.checkpoint("lexical_indexing", total=len(ids))
            self.lexical.ensure_collection()
            with self.uow() as uow:
                lexical_texts = uow.chunks.lexical_texts(ids)
            for start in range(0, len(ids), LEXICAL_BATCH):
                self.lexical.upsert(
                    [
                        LexicalPoint(
                            chunk_id=cid,
                            vector=self.sparse_encoder.encode_document(lexical_texts[cid], doc.display_name),
                            workspace_id=job.workspace_id,
                            knowledge_base_id=doc.knowledge_base_id,
                            document_id=doc.id,
                            document_version_id=ver.id,
                            processing_revision=ver.processing_revision,
                        )
                        for cid in ids[start : start + LEXICAL_BATCH]
                    ]
                )

        # ---- verification
        ctx.checkpoint("verifying", total=len(ids))
        with self.uow() as uow:
            indexed = uow.chunk_embeddings.indexed_chunk_ids(profile.id, ver.id)
        if indexed != set(ids):
            raise TransientJobError("not all chunks indexed", code="index_incomplete")
        in_vector_store = self.vectors.count_version(profile, job.workspace_id, ver.id)
        if in_vector_store != len(ids):
            raise TransientJobError(
                f"vector count {in_vector_store} != chunk count {len(ids)}", code="index_incomplete"
            )
        if self.lexical is not None:
            in_lexical = self.lexical.count_version(job.workspace_id, ver.id)
            if in_lexical != len(ids):
                raise TransientJobError(
                    f"keyword index count {in_lexical} != chunk count {len(ids)}", code="index_incomplete"
                )

        # ---- atomic publication
        with self.uow() as uow:
            uow.jobs.assert_lease(ctx.lease)  # fencing: a stale worker cannot publish
            if uow.jobs.is_cancel_requested(job.id):
                raise JobCancelled()
            locked = uow.documents.get(job.workspace_id, doc.id, for_update=True)
            if locked is None or locked.deleted_at is not None:
                raise JobCancelled()
            if locked.latest_version_id != ver.id:
                raise JobCancelled()  # a newer version was uploaded meanwhile; it will publish instead
            previous = locked.current_version_id
            now = datetime.now(UTC)
            if previous is not None and previous != ver.id:
                uow.versions.update(previous, index_status=IndexStatus.SUPERSEDED, superseded_at=now)
            uow.versions.update(
                ver.id,
                index_status=IndexStatus.PUBLISHED,
                published_at=now,
                extraction_status=ExtractionStatus.SUCCEEDED
                if not extracted.needs_review
                else ExtractionStatus.NEEDS_REVIEW,
            )
            uow.documents.set_current_version(doc.id, ver.id)
            uow.jobs.finish(ctx.lease, JobStatus.SUCCEEDED)
            if previous is not None and previous != ver.id:
                self._enqueue(uow, job.workspace_id, JobType.CLEANUP_VERSION, doc.id, previous)
                self._release_duplicates(uow, job)
            uow.audit.add(
                "document.publish",
                "ok",
                workspace_id=job.workspace_id,
                object_type="version",
                object_id=ver.id,
                details={"chunks": len(ids)},
            )
            uow.commit()
        return JobStatus.SUCCEEDED

    def _payload(self, job_id: UUID) -> dict[str, Any]:
        with self.uow() as uow:
            return uow.jobs.payload(job_id)

    def _extract_or_resume(self, ctx: JobContext, ver: Any, payload: dict[str, Any]) -> ExtractedDocument:
        assert self.extractor is not None
        artifact_key = f"artifacts/{ver.id}/extraction.json"
        rerun = payload.get("rerun_ocr")
        if ver.artifact_key and self.blobs.exists(ver.artifact_key):
            with self.blobs.open(ver.artifact_key) as fh:
                existing = load_document(fh.read())
            if not rerun:
                return existing  # resume: extraction already persisted (idempotent retry)
            page_no = int(rerun["page"])
            ctx.checkpoint("ocr_retry", page=page_no)
            page, blocks = self.extractor.ocr_page_with_blocks(  # type: ignore[attr-defined]
                self.blobs.local_path(ver.blob_key), page_no, dpi=int(rerun["dpi"]), languages=str(rerun["languages"])
            )
            extracted = replace_page(existing, page, list(blocks))
        else:
            started = time.monotonic()
            extracted = self.extractor.extract(
                self.blobs.local_path(ver.blob_key), ver.mime_type, should_cancel=ctx.cancelled
            )
            log.info(
                "extracted version %s: %d pages, %d blocks in %.1fs",
                ver.id,
                len(extracted.pages),
                len(extracted.blocks),
                time.monotonic() - started,
            )
        self.blobs.put_bytes(artifact_key, dump_document(extracted))
        status = ExtractionStatus.NEEDS_REVIEW if extracted.needs_review else ExtractionStatus.SUCCEEDED
        with self.uow() as uow:
            uow.jobs.assert_lease(ctx.lease)
            uow.pages.replace(ver.id, extracted.pages)
            uow.versions.update(
                ver.id,
                artifact_key=artifact_key,
                extraction_status=status,
                needs_review=extracted.needs_review,
                page_count=len(extracted.pages) if ver.mime_type == "application/pdf" else None,
            )
            if rerun:
                uow.versions.update(ver.id, review_acknowledged_at=None, review_acknowledged_by=None)
            uow.commit()
        return extracted

    # ================================================================== cleanup / purge
    def _cleanup_version(self, ctx: JobContext) -> JobStatus:
        """Remove vectors of a superseded/failed/cancelled version (chunks stay for historic citations)."""
        job = ctx.job
        assert job.version_id is not None
        with self.uow() as uow:
            doc = uow.documents.get(job.workspace_id, job.document_id) if job.document_id else None
            if doc is not None and doc.current_version_id == job.version_id and doc.deleted_at is None:
                uow.jobs.finish(ctx.lease, JobStatus.SUCCEEDED)
                uow.commit()
                return JobStatus.SUCCEEDED  # version became current again; nothing to remove
            profiles = uow.profiles.list()
        for profile in profiles:
            self.vectors.delete_version(profile, job.workspace_id, job.version_id)
            with self.uow() as uow:
                uow.chunk_embeddings.mark_deleted_for_version(profile.id, job.version_id)
                uow.commit()
        if self.lexical is not None:
            self.lexical.delete_version(job.workspace_id, job.version_id)
        with self.uow() as uow:
            uow.jobs.finish(ctx.lease, JobStatus.SUCCEEDED)
            uow.commit()
        return JobStatus.SUCCEEDED

    def _purge_document(self, ctx: JobContext) -> JobStatus:
        job = ctx.job
        assert job.document_id is not None
        with self.uow() as uow:
            doc = uow.documents.get(job.workspace_id, job.document_id)
            profiles = uow.profiles.list()
        if doc is None:
            with self.uow() as uow:
                uow.jobs.finish(ctx.lease, JobStatus.SUCCEEDED)
                uow.commit()
            return JobStatus.SUCCEEDED
        if doc.deleted_at is None:
            raise PermanentJobError("document is not deleted", code="not_deleted")
        for profile in profiles:  # vectors first: they must never outlive the tombstone
            self.vectors.delete_document(profile, job.workspace_id, doc.id)
        if self.lexical is not None:
            self.lexical.delete_document(job.workspace_id, doc.id)
        retention = timedelta(days=self.settings.deleted_retention_days)
        if datetime.now(UTC) - doc.deleted_at < retention:
            with self.uow() as uow:
                uow.jobs.finish(ctx.lease, JobStatus.SUCCEEDED)
                uow.commit()
            return JobStatus.SUCCEEDED  # bytes kept until retention expires; reconciliation purges later
        with self.uow() as uow:
            versions = uow.versions.list_for_document(doc.id)
            uow.jobs.assert_lease(ctx.lease)
            uow.documents.hard_delete(doc.id)  # cascades versions, pages, chunks, embeddings state
            uow.jobs.finish(ctx.lease, JobStatus.SUCCEEDED)
            uow.audit.add(
                "document.purge", "ok", workspace_id=job.workspace_id, object_type="document", object_id=doc.id
            )
            uow.commit()
        with self.uow() as uow:
            for ver in versions:
                if uow.versions.count_blob_references(ver.blob_key) == 0:
                    self.blobs.delete(ver.blob_key)
                if ver.artifact_key:
                    self.blobs.delete(ver.artifact_key)
                self.blobs.delete(f"artifacts/{ver.id}")
        return JobStatus.SUCCEEDED

    # ================================================================== reconciliation
    def _reconcile(self, ctx: JobContext) -> JobStatus:
        """Frequent part: leases, lost messages, stale chat runs, due purges. Deep part (payload
        ``deep``, scheduled rarely): full scans for orphan vectors/blobs, staging and retention."""
        now = datetime.now(UTC)
        deep = bool(self._payload(ctx.job.id).get("deep", True))
        report: dict[str, int] = {"deep": int(deep)}
        with self.uow() as uow:
            recovered = uow.jobs.recover_expired_leases(now)
            for jid in recovered:
                uow.outbox.add(jid, "recovered")
            stale = uow.jobs.stale_queued(now - timedelta(seconds=self.settings.requeue_after_seconds))
            for jid in stale:
                uow.outbox.add(jid, "requeue")  # Redis may have lost the message; delivery is idempotent
            report["recovered_leases"] = len(recovered)
            report["requeued"] = len(stale)
            report["stale_chat_runs"] = uow.runs.fail_stale_running(
                now - timedelta(seconds=self.settings.chat_run_stale_seconds)
            )
            uow.commit()
        if deep:
            ctx.checkpoint("orphan_vectors", **report)
            report["orphan_vector_versions"] = self._remove_orphan_vectors()
            if self.lexical is not None:
                report["orphan_lexical_versions"] = self._remove_orphan_lexical()
            ctx.checkpoint("orphan_blobs", **report)
            report["orphan_blobs"] = self._remove_orphan_blobs(now)
            report["staging_removed"] = self.blobs.cleanup_staging(older_than_seconds=86400)
            ctx.checkpoint("retention", **report)
            report.update(self._prune(now))
        with self.uow() as uow:
            expired = uow.documents.list_deleted(now - timedelta(days=self.settings.deleted_retention_days))
            for doc in expired:
                self._enqueue(uow, doc.workspace_id, JobType.PURGE_DOCUMENT, doc.id, None)
            report["purges_enqueued"] = len(expired)
            uow.jobs.set_stage(ctx.lease, "done", report)
            uow.jobs.finish(ctx.lease, JobStatus.SUCCEEDED)
            uow.commit()
        log.info("reconciliation report %s", report)
        return JobStatus.SUCCEEDED

    def _prune(self, now: datetime) -> dict[str, int]:
        job_cutoff = now - timedelta(days=self.settings.job_retention_days)
        with self.uow() as uow:
            counts = {
                "pruned_jobs": uow.jobs.prune_finished(PRUNABLE_JOB_TYPES, job_cutoff),
                "pruned_outbox_events": uow.outbox.prune_published(job_cutoff),
                "pruned_sessions": uow.sessions.prune_ended(now - timedelta(days=self.settings.session_retention_days)),
            }
            uow.commit()
        return counts

    def _remove_orphan_vectors(self) -> int:
        removed = 0
        with self.uow() as uow:
            profiles = uow.profiles.list()
            workspaces = uow.workspaces.list_all()
        for profile in profiles:
            for ws in workspaces:
                version_ids = list(self.vectors.iter_version_ids(profile, ws.id))
                with self.uow() as uow:
                    bad = uow.versions.non_current_version_ids(ws.id, version_ids)
                for vid in bad:
                    self.vectors.delete_version(profile, ws.id, vid)
                    removed += 1
        return removed

    def _remove_orphan_lexical(self) -> int:
        assert self.lexical is not None
        removed = 0
        with self.uow() as uow:
            workspaces = uow.workspaces.list_all()
        for ws in workspaces:
            version_ids = list(self.lexical.iter_version_ids(ws.id))
            with self.uow() as uow:
                bad = uow.versions.non_current_version_ids(ws.id, version_ids)
            for vid in bad:
                self.lexical.delete_version(ws.id, vid)
                removed += 1
        return removed

    def _remove_orphan_blobs(self, now: datetime) -> int:
        with self.uow() as uow:
            referenced = uow.versions.all_blob_keys()
        removed = 0
        for key, mtime in list(self.blobs.iter_keys("ws/")):
            if key not in referenced and (now - mtime).total_seconds() > self.settings.orphan_blob_grace_seconds:
                self.blobs.delete(key)
                removed += 1
        for key, mtime in list(self.blobs.iter_keys("artifacts/")):
            if key not in referenced and (now - mtime).total_seconds() > self.settings.orphan_blob_grace_seconds:
                self.blobs.delete(key)
                removed += 1
        return removed


class OutboxDispatcher:
    """Publishes pending outbox events (at-least-once) and schedules reconciliation."""

    def __init__(
        self,
        uow: UnitOfWorkFactory,
        queue: JobQueue,
        *,
        reconcile_interval_seconds: int,
        deep_reconcile_interval_seconds: int = 86400,
    ) -> None:
        self.uow = uow
        self.queue = queue
        self.reconcile_interval = reconcile_interval_seconds
        self.deep_interval = deep_reconcile_interval_seconds
        self._last_reconcile = 0.0
        self._last_deep: float | None = None  # first reconciliation after start is deep

    def tick(self) -> int:
        published = 0
        with self.uow() as uow:
            for jid in uow.jobs.due_retries(datetime.now(UTC)):
                uow.outbox.add(jid, "retry")
            uow.commit()
        with self.uow() as uow:
            events = uow.outbox.claim_pending(100)
            ok: list[int] = []
            queued: list[UUID] = []
            for event_id, job_id, _event_type in events:
                job = uow.jobs.get(job_id)
                if job is None:
                    ok.append(event_id)
                    continue
                try:
                    self.queue.publish(job_id, job.type)
                except TransientJobError as exc:
                    uow.outbox.mark_failed(event_id, exc.message)
                    continue
                ok.append(event_id)
                queued.append(job_id)
            uow.outbox.mark_published(ok)
            uow.jobs.mark_queued(queued)
            uow.commit()
            published = len(queued)
        now = time.monotonic()
        if now - self._last_reconcile >= self.reconcile_interval:
            deep = self._last_deep is None or now - self._last_deep >= self.deep_interval
            if self.schedule_reconcile(deep=deep) and deep:
                self._last_deep = now
            self._last_reconcile = now
        return published

    def schedule_reconcile(self, *, deep: bool = True) -> bool:
        """Create this interval's reconciliation job; False if it already exists or there is no workspace."""
        with self.uow() as uow:
            workspaces = uow.workspaces.list_all()
            if not workspaces:
                return False
            # Reconciliation is deployment-wide; the job row is attached to the first workspace.
            bucket = int(time.time() // max(self.reconcile_interval, 1))
            if uow.jobs.get_by_dedupe_key(f"reconcile:{bucket}") is not None:
                return False
            job = uow.jobs.create(
                workspaces[0].id,
                JobType.RECONCILE,
                document_id=None,
                version_id=None,
                payload={"deep": deep},
                max_attempts=1,
                dedupe_key=f"reconcile:{bucket}",
            )
            uow.outbox.add(job.id, "reconcile")
            uow.commit()
            return True
