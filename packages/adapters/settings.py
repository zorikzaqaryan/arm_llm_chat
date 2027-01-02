"""Validated runtime configuration (Pydantic Settings).

Every setting can be supplied as ``NAME`` or as ``NAME_FILE`` pointing to a mounted secret file.
Secrets are ``SecretStr`` so they never appear in reprs or logs.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_CLOUD_TAG_MARKERS = (":cloud", "-cloud")
# Relative path of plain segments; no leading "/", "." or "..".
_REPO_SUBFOLDER = r"^([A-Za-z0-9_-][A-Za-z0-9_.-]*(/[A-Za-z0-9_-][A-Za-z0-9_.-]*)*)?$"


def _load_file_env() -> None:
    for name, value in list(os.environ.items()):
        if not name.endswith("_FILE") or not value:
            continue
        target = name[: -len("_FILE")]
        if os.environ.get(target):
            continue
        path = Path(value)
        if path.is_file():
            os.environ[target] = path.read_text(encoding="utf-8").strip()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", case_sensitive=False)

    # --- application
    app_env: Literal["production", "development", "test"] = "production"
    app_language: Literal["hy"] = "hy"
    app_timezone: str = "Asia/Yerevan"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    sensitive_tracing: bool = False  # never enable outside an access-controlled local debug session

    # --- auth
    auth_provider: Literal["local_session"] = "local_session"
    auth_session_ttl_seconds: int = Field(default=28800, ge=300, le=7 * 86400)
    public_signup_enabled: bool = False
    client_uploads_enabled: bool = False
    login_rate_per_account_per_minute: int = Field(default=5, ge=1, le=100)
    login_rate_per_client_per_minute: int = Field(default=20, ge=1, le=1000)

    # --- providers
    rag_engine: Literal["haystack"] = "haystack"
    vector_provider: Literal["qdrant"] = "qdrant"
    # Keyword search: "qdrant" = BM25 sparse vectors in Qdrant + exact references in PostgreSQL (measured:
    # hybrid R@10 0.786 -> 0.803, keyword p50 68 -> ~6 ms); "postgres" = FTS over every matching chunk, which
    # slows linearly with corpus size. A new or changed keyword collection needs
    # `python -m api.cli rebuild-lexical` once (docs/operations.md).
    lexical_provider: Literal["postgres", "qdrant"] = "qdrant"
    blob_provider: Literal["filesystem"] = "filesystem"
    reranker_enabled: bool = False
    reranker_base_url: str = "http://reranker:8002"
    reranker_timeout_seconds: float = Field(default=20, gt=0, le=300)
    reranker_max_tokens: int = Field(default=1024, ge=128, le=8192)

    # --- PostgreSQL
    postgres_host: str = "postgres"
    postgres_port: int = 5432
    postgres_db: str = "armchat"
    postgres_app_user: str = "armchat_app"
    postgres_app_password: SecretStr = SecretStr("")
    postgres_migration_user: str = "armchat_migrator"
    postgres_migration_password: SecretStr = SecretStr("")
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_max_overflow: int = Field(default=5, ge=0, le=50)
    db_statement_timeout_ms: int = Field(default=30000, ge=1000)

    # --- Redis / Celery
    redis_url: SecretStr = SecretStr("redis://redis:6379/0")

    # --- Qdrant
    qdrant_url: str = "http://qdrant:6333"
    qdrant_api_key: SecretStr | None = None
    qdrant_timeout_seconds: int = Field(default=30, ge=1)

    # --- storage
    blob_root: Path = Path("/data/blobs")
    staging_root: Path = Path("/data/staging")

    # --- generator
    llm_provider: Literal["ollama", "openai_compatible"] = "ollama"
    llm_base_url: str = "http://ollama:11434"
    llm_model_base: str = "qwen3.5:9b"
    llm_model: str = "armenian-chat-v1"
    llm_context_tokens: int = Field(default=8192, ge=2048, le=262144)
    llm_max_output_tokens: int = Field(default=1024, ge=128, le=16384)
    llm_prompt_safety_tokens: int = Field(default=256, ge=0, le=8192)
    llm_temperature: float = Field(default=0.1, ge=0.0, le=2.0)
    llm_timeout_seconds: float = Field(default=180, gt=0, le=3600)
    llm_max_concurrency: int = Field(default=1, ge=1, le=64)
    llm_num_threads: int = Field(default=0, ge=0, le=256)  # 0 = provider default
    llm_api_key: SecretStr | None = None  # only for an explicitly configured OpenAI-compatible provider
    llm_openai_supports_json_schema: bool = False
    # Provider-specific request fields merged into every chat completion (JSON object).
    llm_openai_extra_body: dict[str, Any] = Field(default_factory=dict)
    llm_tokenizer_repo: str = "Qwen/Qwen3.5-9B"
    llm_tokenizer_revision: str = "c202236235762e1c871ad0ccb60c8ee5ba337b9a"
    # Folder inside the tokenizer repo holding tokenizer.json + chat template ("" = repo root).
    # Qwen4 keeps its Hugging Face-compatible tokenizer in "tokenizer-compat".
    llm_tokenizer_subfolder: str = Field(default="", pattern=_REPO_SUBFOLDER)
    ollama_no_cloud: bool = True
    chat_max_concurrency_per_user: int = Field(default=1, ge=1, le=16)
    chat_queue_wait_seconds: float = Field(default=30, ge=0, le=600)
    chat_history_messages: int = Field(default=6, ge=0, le=40)
    chat_history_tokens: int = Field(default=1024, ge=0, le=8192)
    rag_query_rewrite_enabled: bool = False
    # Also search with the wording of the law («վարկ» -> «կրեդիտ»).
    rag_query_terms_enabled: bool = True
    # One short model call writes an Armenian search query for questions in Latin letters.
    rag_armenian_query_enabled: bool = True
    # A case named by year/number is searched first; an answer resting on another case is rejected.
    rag_named_precedents_enabled: bool = True
    # A decision or law named by number is searched first. Titles usually omit the number; the opening chunk has it.
    rag_named_acts_enabled: bool = True
    # v2 is kept for rollback.
    rag_prompt_version: Literal["v2", "v3", "v4", "v5"] = "v3"

    # --- embedding
    embedding_base_url: str = "http://embedding:8001"
    embedding_model: str = "Metric-AI/armenian-text-embeddings-2-large"
    embedding_model_revision: str = "49cbcc0eca0e8c1b452f8d44c47b9d12ac892ebe"
    embedding_batch_size: int = Field(default=16, ge=1, le=128)
    embedding_expected_dimensions: int = Field(default=1024, ge=8, le=8192)
    embedding_timeout_seconds: float = Field(default=120, gt=0)
    embedding_max_batch_bytes: int = Field(default=512 * 1024, ge=1024)

    # --- chunking / retrieval
    chunk_target_tokens: int = Field(default=360, ge=64, le=2048)
    chunk_overlap_tokens: int = Field(default=48, ge=0, le=512)
    dense_top_k: int = Field(default=40, ge=1, le=500)
    lexical_top_k: int = Field(default=40, ge=1, le=500)
    retrieval_retry_limits: tuple[int, ...] = (80, 160)
    rrf_k: int = Field(default=60, ge=1, le=1000)
    # Lexical branch weight in dense/lexical fusion. Measured on 2,800 lookup questions (docs/improvements.md):
    # Below 1.0 a passage found only by keywords cannot outrank any of the dense hits. 1.0 puts all the evidence
    # in the prompt more often: scenarios 0.766 -> 0.797, lookup 0.848 -> 0.874 (evaluation/kit_ablation.py).
    rrf_lexical_weight: float = Field(default=1.0, ge=0.0, le=1.0)
    # Trigram (pg_trgm word_similarity) branch of lexical search: a sequential scan over all chunks
    # (seconds per query, linear in corpus size) with no measured quality gain at weight 0.3.
    lexical_trigram_enabled: bool = False
    rerank_top_k: int = Field(default=30, ge=1, le=200)
    evidence_target_chunks: int = Field(default=6, ge=1, le=32)
    evidence_max_chunks: int = Field(default=8, ge=1, le=32)
    evidence_max_per_document: int = Field(default=6, ge=1, le=32)
    expand_short_hits_below_tokens: int = Field(default=120, ge=0, le=1024)

    # Add the rest of the best document when it has at most this many chunks (0 = off).
    evidence_complete_document_max_chunks: int = Field(default=8, ge=0, le=16)

    # --- extraction
    pdf_extractor: Literal["docling", "pdfium"] = "docling"
    ocr_languages: str = "hye"
    ocr_dpi: int = Field(default=300, ge=150, le=600)
    ocr_concurrency: int = Field(default=1, ge=1, le=16)
    ocr_max_pixels: int = Field(default=40_000_000, ge=1_000_000)
    ocr_timeout_seconds: int = Field(default=300, ge=10)
    extraction_min_chars_per_page: int = Field(default=40, ge=0)
    ocr_min_mean_confidence: float = Field(default=60.0, ge=0, le=100)

    # --- upload limits
    max_upload_mib: int = Field(default=50, ge=1, le=2048)
    max_document_pages: int = Field(default=500, ge=1, le=20000)
    max_upload_batch_files: int = Field(default=10, ge=1, le=100)
    workspace_storage_quota_mib: int = Field(default=20480, ge=1)
    max_question_characters: int = Field(default=2000, ge=10, le=20000)
    uploads_per_user_per_minute: int = Field(default=30, ge=1, le=1000)

    # --- jobs
    job_max_attempts: int = Field(default=3, ge=1, le=10)
    job_lease_seconds: int = Field(default=600, ge=30)
    job_backoff_base_seconds: int = Field(default=10, ge=1)
    job_requeue_after_seconds: int = Field(default=900, ge=30)
    dispatcher_poll_seconds: float = Field(default=2.0, gt=0)
    reconcile_interval_seconds: int = Field(default=300, ge=10)
    # Full scans (orphan vectors/blobs, staging, retention) run at most this often; the frequent
    # reconciliation only recovers leases, re-queues lost messages, fails stale runs and enqueues purges.
    reconcile_deep_interval_seconds: int = Field(default=86400, ge=60)
    # Finished reconcile/cleanup/purge jobs and published outbox events older than this are deleted.
    # Ingest jobs are kept: they are the visible processing history of each document version.
    job_retention_days: int = Field(default=7, ge=1)
    session_retention_days: int = Field(default=30, ge=1)
    chat_run_stale_seconds: int = Field(default=1800, ge=60)
    deleted_document_retention_days: int = Field(default=0, ge=0)

    # --- UI
    api_base_url: str = "http://api:8000"

    @field_validator("llm_model", "llm_model_base")
    @classmethod
    def _no_floating_or_cloud_tags(cls, value: str) -> str:
        lowered = value.lower()
        if lowered.endswith(":latest"):
            raise ValueError("floating ':latest' model tags are not allowed; pin an explicit tag")
        if any(marker in lowered for marker in _CLOUD_TAG_MARKERS):
            raise ValueError("cloud model tags are prohibited in local-only mode")
        return value

    @model_validator(mode="after")
    def _check_combinations(self) -> Settings:
        if self.public_signup_enabled:
            raise ValueError("PUBLIC_SIGNUP_ENABLED=true is not supported in version 1")
        if self.client_uploads_enabled:
            raise ValueError("CLIENT_UPLOADS_ENABLED=true requires a reviewed ownership policy (not in v1)")
        if self.chunk_overlap_tokens >= self.chunk_target_tokens // 2:
            raise ValueError("CHUNK_OVERLAP_TOKENS must be less than half of CHUNK_TARGET_TOKENS")
        if self.evidence_target_chunks > self.evidence_max_chunks:
            raise ValueError("EVIDENCE_TARGET_CHUNKS must not exceed EVIDENCE_MAX_CHUNKS")
        budget = self.llm_context_tokens - self.llm_max_output_tokens - self.llm_prompt_safety_tokens
        if budget < 1024:
            raise ValueError("LLM context leaves fewer than 1024 input tokens after output/safety budget")
        if self.rerank_top_k < self.evidence_max_chunks:
            raise ValueError("RERANK_TOP_K must be >= EVIDENCE_MAX_CHUNKS")
        return self

    # ------------------------------------------------------------------ derived
    @property
    def available_input_tokens(self) -> int:
        return self.llm_context_tokens - self.llm_max_output_tokens - self.llm_prompt_safety_tokens

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mib * 1024 * 1024

    def database_url(self, *, migration: bool = False) -> str:
        user = self.postgres_migration_user if migration else self.postgres_app_user
        secret = self.postgres_migration_password if migration else self.postgres_app_password
        password = quote(secret.get_secret_value(), safe="")
        return (
            f"postgresql+psycopg://{quote(user, safe='')}:{password}@{self.postgres_host}:{self.postgres_port}/"
            f"{self.postgres_db}"
        )

    def safe_summary(self) -> dict[str, object]:
        """Settings snapshot safe to log or persist with a run (no secrets, no credentials)."""
        return {
            "llm_provider": self.llm_provider,
            "llm_model": self.llm_model,
            "llm_model_base": self.llm_model_base,
            "llm_context_tokens": self.llm_context_tokens,
            "llm_max_output_tokens": self.llm_max_output_tokens,
            "llm_temperature": self.llm_temperature,
            "llm_tokenizer_repo": self.llm_tokenizer_repo,
            "llm_tokenizer_revision": self.llm_tokenizer_revision,
            "llm_tokenizer_subfolder": self.llm_tokenizer_subfolder,
            "embedding_model": self.embedding_model,
            "embedding_model_revision": self.embedding_model_revision,
            "dense_top_k": self.dense_top_k,
            "lexical_top_k": self.lexical_top_k,
            "rrf_k": self.rrf_k,
            "rrf_lexical_weight": self.rrf_lexical_weight,
            "lexical_provider": self.lexical_provider,
            "lexical_trigram_enabled": self.lexical_trigram_enabled,
            "rerank_top_k": self.rerank_top_k,
            "reranker_enabled": self.reranker_enabled,
            "evidence_target_chunks": self.evidence_target_chunks,
            "evidence_max_chunks": self.evidence_max_chunks,
            "query_rewrite": self.rag_query_rewrite_enabled,
            "query_terms": self.rag_query_terms_enabled,
            "armenian_query": self.rag_armenian_query_enabled,
            "named_precedents": self.rag_named_precedents_enabled,
            "named_acts": self.rag_named_acts_enabled,
            "prompt_version": self.rag_prompt_version,
            "evidence_complete_document_max_chunks": self.evidence_complete_document_max_chunks,
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    _load_file_env()
    return Settings()
