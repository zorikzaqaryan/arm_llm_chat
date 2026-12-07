"""SQLAlchemy engine and unit of work."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, event, text

from adapters.db import repositories as r
from adapters.settings import Settings


def make_engine(settings: Settings, *, migration: bool = False) -> Engine:
    engine = create_engine(
        settings.database_url(migration=migration),
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_pre_ping=True,
        pool_timeout=10,
        hide_parameters=True,  # never log bound values (may contain document text)
        connect_args={"connect_timeout": 5, "application_name": "armchat"},
    )
    timeout = int(settings.db_statement_timeout_ms)

    @event.listens_for(engine, "connect")
    def _on_connect(dbapi_conn, _record):  # type: ignore[no-untyped-def]
        with dbapi_conn.cursor() as cur:
            cur.execute(f"SET statement_timeout = {timeout}")
            cur.execute("SET TIME ZONE 'UTC'")
        dbapi_conn.commit()

    return engine


class SqlUnitOfWork:
    def __init__(self, connection) -> None:  # type: ignore[no-untyped-def]
        c = connection
        self._conn = c
        self.workspaces = r.WorkspaceRepo(c)
        self.users = r.UserRepo(c)
        self.memberships = r.MembershipRepo(c)
        self.sessions = r.SessionRepo(c)
        self.kbs = r.KnowledgeBaseRepo(c)
        self.grants = r.GrantRepo(c)
        self.documents = r.DocumentRepo(c)
        self.versions = r.VersionRepo(c)
        self.pages = r.PageRepo(c)
        self.chunks = r.ChunkRepo(c)
        self.chunk_embeddings = r.ChunkEmbeddingRepo(c)
        self.profiles = r.EmbeddingProfileRepo(c)
        self.jobs = r.JobRepo(c)
        self.outbox = r.OutboxRepo(c)
        self.conversations = r.ConversationRepo(c)
        self.runs = r.ChatRunRepo(c)
        self.messages = r.MessageRepo(c)
        self.feedback = r.FeedbackRepo(c)
        self.audit = r.AuditRepo(c)

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()


class UnitOfWorkFactory:
    """Callable returning a context manager. Uncommitted work is rolled back on exit."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    @contextmanager
    def __call__(self) -> Iterator[SqlUnitOfWork]:
        with self.engine.connect() as conn:
            uow = SqlUnitOfWork(conn)
            try:
                yield uow
            except BaseException:
                conn.rollback()
                raise
            else:
                conn.rollback()  # no implicit commit: callers commit explicitly

    def ping(self) -> None:
        with self.engine.connect() as conn:
            conn.execute(text("SELECT 1"))
