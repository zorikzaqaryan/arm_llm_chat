"""Whole-corpus maintenance: remove every document, and check that the stores agree after an import.

Used by the operator CLI (`reset-corpus`, `verify-corpus`). Deployment-wide by design: it is not reachable
from the API.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import text

from adapters.wiring import Container
from domain.errors import Conflict

EXTENSIONS = (".pdf", ".docx")


def corpus_files(root: Path) -> list[Path]:
    """PDF/DOCX files under ``root`` (recursive), hidden files and folders excluded, in a stable order."""
    return sorted(
        p
        for p in root.rglob("*")
        if p.is_file()
        and not any(part.startswith(".") for part in p.relative_to(root).parts)
        and p.suffix.lower() in EXTENSIONS
    )


def import_title(relative: Path, limit: int = 255) -> str:
    """Document title for a bulk-imported file: "<parent folder> — <file name>" below the knowledge-base
    folder, because the folder often carries the meaning (year, document type). File name alone if the
    file lies directly in the knowledge-base folder or the title would exceed the display-name limit."""
    name = unicodedata.normalize("NFC", relative.name)
    if len(relative.parts) < 3:
        return name
    title = f"{unicodedata.normalize('NFC', relative.parts[-2]).strip()} — {name}"
    return title if len(title) <= limit else name


def active_ingest_jobs(c: Container) -> list[UUID]:
    with c.engine.connect() as conn:
        return list(
            conn.execute(
                text(
                    "SELECT id FROM jobs WHERE type = 'ingest_version' "
                    "AND status NOT IN ('succeeded', 'failed', 'needs_review', 'cancelled')"
                )
            ).scalars()
        )


def _chunk_collections(c: Container) -> list[str]:
    return sorted(col.name for col in c.vectors.client.get_collections().collections if col.name.startswith("chunks_"))


def corpus_counts(c: Container) -> dict[str, Any]:
    sql = {
        "users": "SELECT count(*) FROM users",
        "knowledge_bases": "SELECT count(*) FROM knowledge_bases WHERE status = 'active'",
        "documents": "SELECT count(*) FROM documents",
        "chunks": "SELECT count(*) FROM chunks",
        "jobs": "SELECT count(*) FROM jobs",
        "conversations": "SELECT count(*) FROM conversations",
    }
    with c.engine.connect() as conn:
        out: dict[str, Any] = {k: int(conn.execute(text(q)).scalar_one()) for k, q in sql.items()}
    out["qdrant_points"] = {name: int(c.vectors.client.count(name, exact=True).count) for name in _chunk_collections(c)}
    out["stored_files"] = sum(1 for _ in c.blobs.iter_keys("ws/"))
    return out


def reset_corpus(c: Container, *, with_chats: bool = False) -> dict[str, Any]:
    """Delete all documents, jobs, index points and stored files. Keeps users, workspaces, knowledge bases,
    grants and embedding profiles; chat history only goes with ``with_chats``.

    PostgreSQL first: once it commits nothing is retrievable, and the rest can be repeated safely."""
    before = corpus_counts(c)
    with c.engine.begin() as conn:
        running = conn.execute(
            text("SELECT count(*) FROM jobs WHERE status = 'running' AND lease_expires_at > now()")
        ).scalar_one()
        if running:
            raise Conflict(f"{running} jobs are running; stop the workers first", code="jobs_running")
        conn.execute(text("SET LOCAL statement_timeout = 0"))
        conn.execute(text("DELETE FROM outbox_events"))
        conn.execute(text("DELETE FROM jobs"))
        conn.execute(text("DELETE FROM documents"))  # cascades versions, pages, chunks, embedding state
        if with_chats:
            conn.execute(text("DELETE FROM conversations"))  # cascades runs, messages, sources, feedback
        conn.execute(text("UPDATE workspaces SET auth_revision = auth_revision + 1"))
        conn.execute(
            text(
                "INSERT INTO audit_events (action, outcome, details) "
                "VALUES ('corpus.reset', 'ok', CAST(:details AS jsonb))"
            ),
            {"details": json.dumps({"documents": before["documents"], "with_chats": with_chats})},
        )
    for name in _chunk_collections(c):
        c.vectors.client.delete_collection(name)
    # Recreate empty collections now, so the API stays ready before the first document is indexed.
    c.vectors._ensured.clear()
    c.qdrant_lexical._ensured = False
    c.qdrant_lexical.ensure_collection()
    with c.uow() as uow:
        workspaces = uow.workspaces.list_all()
        profiles = {p.id: p for p in uow.profiles.list()}
    for ws in workspaces:
        if ws.active_embedding_profile_id is not None:
            c.vectors.ensure_collection(profiles[ws.active_embedding_profile_id])
    for prefix in ("ws/", "artifacts/"):
        for key, _mtime in list(c.blobs.iter_keys(prefix)):
            c.blobs.delete(key)
    c.blobs.cleanup_staging(older_than_seconds=0)
    return {"before": before, "after": corpus_counts(c)}


def _sha256(path: Path) -> str:
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def _published(c: Container) -> Iterator[Any]:
    with c.engine.connect() as conn:
        yield from conn.execute(
            text(
                "SELECT v.id, v.workspace_id, d.display_name, (SELECT count(*) FROM chunks ch "
                "WHERE ch.version_id = v.id AND ch.processing_revision = v.processing_revision) AS chunks "
                "FROM documents d JOIN document_versions v ON v.id = d.current_version_id WHERE d.deleted_at IS NULL"
            )
        ).all()


def verify_corpus(c: Container, root: Path) -> dict[str, Any]:
    """Match every file of the folder to a stored document by SHA-256, and compare chunk counts of every
    published document across PostgreSQL, the vector index and the keyword index."""
    with c.engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT v.checksum_sha256 AS sha, v.index_status, v.extraction_status, v.error_code, d.display_name, "
                "o.display_name AS original FROM documents d JOIN document_versions v ON v.id = d.latest_version_id "
                "LEFT JOIN documents o ON o.id = v.duplicate_of_document_id WHERE d.deleted_at IS NULL"
            )
        ).all()
    stored = {r.sha: r for r in rows}
    states: Counter[str] = Counter()
    seen: dict[str, str] = {}
    out: dict[str, Any] = {"missing": [], "failed": [], "needs_review": [], "in_progress": [], "duplicates": []}
    hashes = set()
    for path in corpus_files(root):
        rel = unicodedata.normalize("NFC", str(path.relative_to(root)))
        sha = _sha256(path)
        hashes.add(sha)
        r = stored.get(sha)
        if r is None:
            state = "missing"
            out["missing"].append(rel)
        elif sha in seen:
            state = "duplicate_file"
            out["duplicates"].append({"file": rel, "same_bytes_as": seen[sha]})
        elif r.index_status == "duplicate":
            state = "duplicate_text"
            out["duplicates"].append({"file": rel, "same_text_as": r.original})
        elif r.index_status == "published":
            state = "published"
        elif r.extraction_status == "needs_review" and r.index_status == "pending":
            state = "needs_review"
            out["needs_review"].append(rel)
        elif r.index_status in ("failed", "cancelled"):
            state = "failed"
            out["failed"].append({"file": rel, "code": r.error_code})
        else:
            state = "in_progress"
            out["in_progress"].append(rel)
        seen.setdefault(sha, rel)
        states[state] += 1
    mismatched = []
    totals = {"documents": 0, "chunks": 0}
    with c.uow() as uow:
        active = {ws.id: ws.active_embedding_profile_id for ws in uow.workspaces.list_all()}
        profiles = {p.id: p for p in uow.profiles.list()}
    for v in _published(c):
        dense = c.vectors.count_version(profiles[active[v.workspace_id]], v.workspace_id, v.id)
        lexical = c.qdrant_lexical.count_version(v.workspace_id, v.id)
        totals["documents"] += 1
        totals["chunks"] += v.chunks
        if not v.chunks or dense != v.chunks or lexical != v.chunks:
            mismatched.append({"title": v.display_name, "chunks": v.chunks, "vectors": dense, "keywords": lexical})
    out["index_mismatch"] = mismatched
    out["not_in_folder"] = sorted(r.display_name for r in rows if r.sha not in hashes)
    ok = not (out["missing"] or out["failed"] or out["in_progress"] or mismatched)
    return {"ok": ok, "files": sum(states.values()), "states": dict(states), "published": totals, **out}
