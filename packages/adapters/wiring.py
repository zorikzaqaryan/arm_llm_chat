"""Dependency wiring shared by the API, worker, dispatcher and CLI. Components are built lazily."""

from __future__ import annotations

import os
import threading
from functools import cached_property
from pathlib import Path
from typing import Any

from adapters.settings import Settings, get_settings

os.environ.setdefault("HAYSTACK_TELEMETRY_ENABLED", "False")
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")


def prompts_dir() -> Path:
    env = os.environ.get("PROMPTS_DIR")
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "prompts").is_dir():
            return parent / "prompts"
    return Path("/app/prompts")


class Container:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ infrastructure
    @cached_property
    def engine(self) -> Any:
        from adapters.db.uow import make_engine

        return make_engine(self.settings)

    @cached_property
    def uow(self) -> Any:
        from adapters.db.uow import UnitOfWorkFactory

        return UnitOfWorkFactory(self.engine)

    @cached_property
    def redis(self) -> Any:
        from adapters.redis_limits import redis_client

        return redis_client(self.settings.redis_url.get_secret_value())

    @cached_property
    def rate_limiter(self) -> Any:
        from adapters.redis_limits import RedisRateLimiter

        return RedisRateLimiter(self.redis)

    @cached_property
    def generation_limiter(self) -> Any:
        from adapters.redis_limits import RedisConcurrencyLimiter

        return RedisConcurrencyLimiter(
            self.redis,
            name="generation",
            limit=self.settings.llm_max_concurrency,
            per_user_limit=self.settings.chat_max_concurrency_per_user,
            lease_seconds=int(self.settings.llm_timeout_seconds * 3 + 60),
        )

    @cached_property
    def hasher(self) -> Any:
        from adapters.passwords import Argon2PasswordHasher

        return Argon2PasswordHasher()

    @cached_property
    def blobs(self) -> Any:
        from adapters.blobstore_fs import FilesystemBlobStore

        return FilesystemBlobStore(self.settings.blob_root)

    @cached_property
    def celery(self) -> Any:
        from adapters.celery_queue import make_celery

        return make_celery(self.settings.redis_url.get_secret_value())

    @cached_property
    def job_queue(self) -> Any:
        from adapters.celery_queue import CeleryJobQueue

        return CeleryJobQueue(self.celery)

    @cached_property
    def embedder(self) -> Any:
        from adapters.embedding_http import HttpEmbeddingClient

        s = self.settings
        return HttpEmbeddingClient(
            s.embedding_base_url,
            timeout_seconds=s.embedding_timeout_seconds,
            batch_size=s.embedding_batch_size,
            expected_dimensions=s.embedding_expected_dimensions,
        )

    @cached_property
    def vectors(self) -> Any:
        from adapters.qdrant_index import QdrantVectorIndex

        s = self.settings
        key = s.qdrant_api_key.get_secret_value() if s.qdrant_api_key else None
        return QdrantVectorIndex(s.qdrant_url, api_key=key, timeout=s.qdrant_timeout_seconds)

    @cached_property
    def sparse_encoder(self) -> Any:
        from application.sparse import SparseEncoder

        return SparseEncoder()

    @cached_property
    def qdrant_lexical(self) -> Any:
        """The Qdrant keyword index regardless of LEXICAL_PROVIDER (backfill before switching, evaluation)."""
        from adapters.qdrant_lexical import QdrantLexicalIndex

        s = self.settings
        key = s.qdrant_api_key.get_secret_value() if s.qdrant_api_key else None
        return QdrantLexicalIndex(s.qdrant_url, self.sparse_encoder, api_key=key, timeout=s.qdrant_timeout_seconds)

    @cached_property
    def lexical_store(self) -> Any:
        """Keyword index kept in sync by ingestion; None while LEXICAL_PROVIDER=postgres."""
        return self.qdrant_lexical if self.settings.lexical_provider == "qdrant" else None

    @cached_property
    def lexical(self) -> Any:
        from adapters.db.lexical import PostgresLexicalIndex
        from adapters.qdrant_lexical import ReferenceAndSparseIndex

        trigram_words = 6 if self.settings.lexical_trigram_enabled else 0
        if self.lexical_store is None:
            return PostgresLexicalIndex(self.engine, trigram_words=trigram_words)
        references = PostgresLexicalIndex(self.engine, trigram_words=trigram_words, fts=False, min_ref_len=3)
        return ReferenceAndSparseIndex(self.lexical_store, references)

    @cached_property
    def processing(self) -> Any:
        from application.processing import ProcessingConfig

        s = self.settings
        return ProcessingConfig(
            pdf_extractor=s.pdf_extractor,
            ocr_languages=s.ocr_languages,
            ocr_dpi=s.ocr_dpi,
            chunk_target_tokens=s.chunk_target_tokens,
            chunk_overlap_tokens=s.chunk_overlap_tokens,
            embedding_model=s.embedding_model,
            embedding_revision=s.embedding_model_revision,
        )

    # ------------------------------------------------------------------ application services
    @cached_property
    def auth(self) -> Any:
        from application.auth import LocalSessionAuth

        s = self.settings
        return LocalSessionAuth(
            self.uow,
            self.hasher,
            self.rate_limiter,
            session_ttl_seconds=s.auth_session_ttl_seconds,
            rate_per_account=s.login_rate_per_account_per_minute,
            rate_per_client=s.login_rate_per_client_per_minute,
        )

    @cached_property
    def authz(self) -> Any:
        from application.authorization import PolicyAuthorizationService

        return PolicyAuthorizationService(self.uow)

    @cached_property
    def admin(self) -> Any:
        from application.admin import AdminService

        return AdminService(self.uow, self.hasher)

    @cached_property
    def documents(self) -> Any:
        from adapters.file_inspect import PdfiumPageRenderer, UploadInspector
        from application.documents import DocumentService

        s = self.settings
        return DocumentService(
            self.uow,
            self.blobs,
            UploadInspector(),
            PdfiumPageRenderer(),
            self.rate_limiter,
            self.processing,
            max_upload_bytes=s.max_upload_bytes,
            max_pages=s.max_document_pages,
            uploads_per_minute=s.uploads_per_user_per_minute,
            job_max_attempts=s.job_max_attempts,
        )

    @cached_property
    def profiles(self) -> Any:
        from application.profiles import EmbeddingProfiles

        return EmbeddingProfiles(self.uow, self.embedder, self.vectors)

    @cached_property
    def generator_counter(self) -> Any:
        from adapters.hf_tokenizers import HFChatTemplateCounter

        s = self.settings
        return HFChatTemplateCounter(
            s.llm_tokenizer_repo,
            s.llm_tokenizer_revision,
            subfolder=s.llm_tokenizer_subfolder,
            local_files_only=True,
        )

    @cached_property
    def chat_model(self) -> Any:
        from adapters.llm import OllamaChatModel, OpenAICompatibleChatModel

        s = self.settings
        if s.llm_provider == "ollama":
            return OllamaChatModel(
                s.llm_base_url, s.llm_model, timeout_seconds=s.llm_timeout_seconds, num_threads=s.llm_num_threads
            )
        return OpenAICompatibleChatModel(
            s.llm_base_url,
            s.llm_model,
            timeout_seconds=s.llm_timeout_seconds,
            api_key=s.llm_api_key.get_secret_value() if s.llm_api_key else None,
            supports_json_schema=s.llm_openai_supports_json_schema,
            extra_body=s.llm_openai_extra_body,
        )

    @cached_property
    def reranker(self) -> Any:
        from adapters.reranker import HttpReranker, NoopReranker

        s = self.settings
        if s.reranker_enabled:
            return HttpReranker(s.reranker_base_url, timeout_seconds=s.reranker_timeout_seconds)
        return NoopReranker()

    @cached_property
    def prompts(self) -> Any:
        from application.rag import PromptSet

        return PromptSet.load(prompts_dir(), self.settings.rag_prompt_version)

    @cached_property
    def rag(self) -> Any:
        from adapters.haystack_rag import HaystackRagEngine, RagSettings

        s = self.settings
        return HaystackRagEngine(
            uow=self.uow,
            embedder=self.embedder,
            vectors=self.vectors,
            lexical=self.lexical,
            reranker=self.reranker,
            model=self.chat_model,
            counter=self.generator_counter,
            prompts=self.prompts,
            settings=RagSettings(
                dense_top_k=s.dense_top_k,
                lexical_top_k=s.lexical_top_k,
                retry_limits=tuple(s.retrieval_retry_limits),
                rrf_k=s.rrf_k,
                rrf_lexical_weight=s.rrf_lexical_weight,
                rerank_top_k=s.rerank_top_k,
                evidence_target=s.evidence_target_chunks,
                evidence_max=s.evidence_max_chunks,
                evidence_per_document=s.evidence_max_per_document,
                expand_below_tokens=s.expand_short_hits_below_tokens,
                context_tokens=s.llm_context_tokens,
                max_output_tokens=s.llm_max_output_tokens,
                available_input_tokens=s.available_input_tokens,
                temperature=s.llm_temperature,
                timeout_seconds=s.llm_timeout_seconds,
                query_rewrite=s.rag_query_rewrite_enabled,
                query_terms=s.rag_query_terms_enabled,
                armenian_query=s.rag_armenian_query_enabled,
                named_precedents=s.rag_named_precedents_enabled,
                named_acts=s.rag_named_acts_enabled,
                complete_document_max_chunks=s.evidence_complete_document_max_chunks,
            ),
        )

    @cached_property
    def chat(self) -> Any:
        from application.chat import ChatService, ChatSettings

        s = self.settings
        return ChatService(
            self.uow,
            self.rag,
            self.embedder,
            self.profiles,
            self.generation_limiter,
            self.generator_counter,
            ChatSettings(
                max_question_characters=s.max_question_characters,
                embedding_max_tokens=512,
                history_messages=s.chat_history_messages,
                history_tokens=s.chat_history_tokens,
                queue_wait_seconds=s.chat_queue_wait_seconds,
                settings_summary=s.safe_summary(),
                prompt_version=self.prompts.version,
                prompt_sha256=self.prompts.sha256,
            ),
        )

    # ------------------------------------------------------------------ worker
    @cached_property
    def extractor(self) -> Any:
        from adapters.extract_docx import DocxExtractor, RoutingExtractor
        from adapters.extract_pdf import PdfExtractor

        s = self.settings
        pdf = PdfExtractor(
            engine=s.pdf_extractor,
            ocr_languages=s.ocr_languages,
            ocr_dpi=s.ocr_dpi,
            ocr_max_pixels=s.ocr_max_pixels,
            ocr_timeout_seconds=s.ocr_timeout_seconds,
            min_chars_per_page=s.extraction_min_chars_per_page,
            ocr_min_mean_confidence=s.ocr_min_mean_confidence,
            docling_artifacts_path=os.environ.get("DOCLING_ARTIFACTS_PATH") or None,
        )
        return RoutingExtractor(pdf, DocxExtractor())

    @cached_property
    def embedding_tokenizer(self) -> Any:
        from adapters.hf_tokenizers import HFEmbeddingTokenizer
        from domain.errors import ServiceUnavailable

        s = self.settings
        tok = HFEmbeddingTokenizer(s.embedding_model, s.embedding_model_revision, local_files_only=True)
        info = self.embedder.info()
        if info.tokenizer_fingerprint != tok.fingerprint:
            raise ServiceUnavailable(
                "local embedding tokenizer differs from the embedding service", code="tokenizer_mismatch"
            )
        return tok

    def chunker(self) -> Any:
        from application.chunking import ArmenianChunker

        s = self.settings
        return ArmenianChunker(
            self.embedding_tokenizer, target_tokens=s.chunk_target_tokens, overlap_tokens=s.chunk_overlap_tokens
        )

    def job_runner(self, *, with_extraction: bool) -> Any:
        from application.jobs import JobRunner, JobSettings

        s = self.settings
        return JobRunner(
            self.uow,
            blobs=self.blobs,
            extractor=self.extractor if with_extraction else None,
            chunker_factory=self.chunker if with_extraction else None,
            embedder=self.embedder,
            vectors=self.vectors,
            queue=self.job_queue,
            lexical=self.lexical_store,
            sparse_encoder=self.sparse_encoder,
            settings=JobSettings(
                lease_seconds=s.job_lease_seconds,
                backoff_base_seconds=s.job_backoff_base_seconds,
                embedding_batch_size=s.embedding_batch_size,
                requeue_after_seconds=s.job_requeue_after_seconds,
                chat_run_stale_seconds=s.chat_run_stale_seconds,
                deleted_retention_days=s.deleted_document_retention_days,
                job_retention_days=s.job_retention_days,
                session_retention_days=s.session_retention_days,
            ),
        )


_container: Container | None = None
_container_lock = threading.Lock()


def container() -> Container:
    global _container
    with _container_lock:
        if _container is None:
            _container = Container()
        return _container
