"""Integration fixtures: real PostgreSQL (migrated with Alembic), Qdrant, Redis.

Only model services are replaced by deterministic test fakes (see tests/fakes.py).
Run inside compose.test.yaml (ARMCHAT_INTEGRATION=1).
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

if not os.environ.get("ARMCHAT_INTEGRATION"):
    pytest.skip("integration tests need compose.test.yaml (ARMCHAT_INTEGRATION=1)", allow_module_level=True)

from sqlalchemy import create_engine, text

from adapters.settings import Settings, _load_file_env
from adapters.wiring import Container
from tests.fakes import (
    FAKE_DIMS,
    FakeCounter,
    FakeEmbedder,
    FakeTokenizer,
    LocalConcurrency,
    RecordingQueue,
    ScriptedChatModel,
)
from tests.fixtures.build import write_all

ROOT = Path(__file__).resolve().parents[2]
TABLES = [
    "audit_events",
    "feedback",
    "message_sources",
    "messages",
    "chat_runs",
    "conversations",
    "outbox_events",
    "jobs",
    "chunk_embeddings",
    "chunks",
    "document_pages",
    "document_versions",
    "documents",
    "kb_grants",
    "knowledge_bases",
    "auth_sessions",
    "workspace_memberships",
    "users",
    "workspaces",
    "embedding_profiles",
]


@pytest.fixture(scope="session")
def settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    _load_file_env()
    base = tmp_path_factory.mktemp("data")
    # Use the dedicated tmpfs mount from compose.test.yaml when present (mirrors production volumes).
    blob_root = Path("/data/blobs") / base.name if Path("/data/blobs").is_dir() else base / "blobs"
    return Settings(
        app_env="test",
        embedding_expected_dimensions=FAKE_DIMS,
        pdf_extractor=os.environ.get("TEST_PDF_EXTRACTOR", "pdfium"),
        blob_root=blob_root,
        staging_root=base / "staging",
        chunk_target_tokens=120,
        chunk_overlap_tokens=16,
        job_lease_seconds=60,
        job_backoff_base_seconds=1,
        login_rate_per_account_per_minute=50,
        login_rate_per_client_per_minute=200,
    )


@pytest.fixture(scope="session")
def migrated(settings: Settings) -> str:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.attributes["database_url"] = settings.database_url(migration=True)
    command.upgrade(cfg, "head")
    return settings.database_url(migration=True)


@pytest.fixture(scope="session")
def fixtures(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    return write_all(tmp_path_factory.mktemp("fixtures"))


def _reset(migration_url: str, c: Container) -> None:
    engine = create_engine(migration_url)
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE " + ", ".join(TABLES) + " CASCADE"))
    engine.dispose()
    for coll in c.vectors.client.get_collections().collections:
        c.vectors.client.delete_collection(coll.name)
    c.redis.flushdb()


@pytest.fixture
def c(settings: Settings, migrated: str) -> Iterator[Container]:
    container = Container(settings)
    container.__dict__["embedder"] = FakeEmbedder()
    container.__dict__["embedding_tokenizer"] = FakeTokenizer()
    container.__dict__["generator_counter"] = FakeCounter()
    container.__dict__["chat_model"] = ScriptedChatModel()
    container.__dict__["job_queue"] = RecordingQueue()
    container.__dict__["generation_limiter"] = LocalConcurrency()
    _reset(migrated, container)
    yield container
    container.engine.dispose()


@pytest.fixture
def migration_engine(migrated: str) -> Iterator[Any]:
    engine = create_engine(migrated)
    yield engine
    engine.dispose()
