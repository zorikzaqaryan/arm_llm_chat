"""Operator CLI (run inside the api container): `python -m api.cli <command>`.

Commands never print passwords or session tokens.
"""

from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import subprocess
import sys
import tarfile
import time
import unicodedata
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from adapters.logging_setup import configure_logging
from adapters.wiring import Container
from domain.errors import DomainError


def _c() -> Container:
    configure_logging(os.environ.get("LOG_LEVEL", "WARNING"))
    return Container()


def _principal(c: Container, username: str) -> Any:
    """Build a principal for an existing member (operator diagnostics obey the same ACLs)."""
    from domain.models import Principal
    from domain.permissions import permissions_for

    with c.uow() as uow:
        user = uow.users.get_by_username(username)
        if user is None or not user.is_active:
            raise SystemExit(f"unknown or inactive user: {username}")
        memberships = uow.memberships.list_for_user(user.id)
        if len(memberships) != 1:
            raise SystemExit("user must belong to exactly one workspace for this command")
        m = memberships[0]
    return Principal(
        user_id=user.id,
        username=user.username,
        workspace_id=m.workspace_id,
        role=m.role,
        permissions=permissions_for(m.role),
        session_id=uuid.uuid4(),
    )


# ============================================================================ identity


def cmd_bootstrap_manager(args: argparse.Namespace) -> int:
    c = _c()
    username = args.username or input("Manager username: ").strip()
    if args.password_file:
        path = Path(args.password_file)
        password = path.read_text(encoding="utf-8").strip()
    else:
        password = getpass.getpass("Manager password (min 12 chars): ")
        if password != getpass.getpass("Repeat password: "):
            print("Passwords do not match.", file=sys.stderr)
            return 2
    try:
        ws_id, user_id = c.admin.bootstrap_manager(
            workspace_name=args.workspace,
            username=username,
            password=password,
            storage_quota_bytes=c.settings.workspace_storage_quota_mib * 1024 * 1024,
        )
    except DomainError as exc:
        print(f"bootstrap refused: {exc.code}: {exc.message}", file=sys.stderr)
        return 1
    print(json.dumps({"workspace_id": str(ws_id), "manager_user_id": str(user_id), "username": username}))
    if args.password_file:
        print("Delete the one-time password file now; it is no longer needed.", file=sys.stderr)
    return 0


def cmd_reset_password(args: argparse.Namespace) -> int:
    c = _c()
    password = getpass.getpass("New temporary password (min 12 chars): ")
    c.admin.operator_reset_password(args.username, password)
    print("Password reset; the user must change it at next login. All sessions revoked.")
    return 0


# ============================================================================ model checks


SMOKE_EVIDENCE = (
    "Ապահովագրական պայմանագրի նվազագույն ժամկետը սահմանվում է մեկ տարի։ "
    "Ապահովագրավճարը վճարվում է պայմանագիրը կնքելու օրվանից 10 աշխատանքային օրվա ընթացքում։"
)


def cmd_model_smoke(args: argparse.Namespace) -> int:
    """Real inference against the configured generator using fixed gold evidence (no retrieval)."""
    from application.rag import InvalidModelOutput, answer_schema, pack_evidence, parse_and_validate
    from domain.models import Evidence, GenerationOptions

    c = _c()
    s = c.settings
    caps = c.chat_model.capabilities()
    ev = Evidence(
        marker="S1",
        chunk_ids=(uuid.uuid4(),),
        document_id=uuid.uuid4(),
        document_version_id=uuid.uuid4(),
        knowledge_base_id=uuid.uuid4(),
        title="Փորձնական պայմանագիր",
        location="էջ 1",
        pages=(1,),
        anchors=("p1.b1",),
        text=SMOKE_EVIDENCE,
    )
    questions = [
        ("Որքա՞ն է ապահովագրական պայմանագրի նվազագույն ժամկետը։", "answered"),
        ("Ո՞վ է ընկերության տնօրենը։", "insufficient_evidence"),
    ]
    report: dict[str, Any] = {
        "path": "REAL_MODEL_INFERENCE",
        "provider": s.llm_provider,
        "model": s.llm_model,
        "digest": caps.digest,
        "quantization": caps.quantization,
        "family": caps.family,
        "thinking_control": caps.thinking_control,
        "context_tokens_configured": s.llm_context_tokens,
        "generator_tokenizer_fingerprint": c.generator_counter.fingerprint,
        "cases": [],
    }
    ok = True
    for question, expected in questions:
        evidence, messages, local_tokens, _notes = pack_evidence(
            c.generator_counter, c.prompts, question, [ev], [], available_input_tokens=s.available_input_tokens
        )
        started = time.monotonic()
        result = c.chat_model.generate(
            messages,
            GenerationOptions(
                max_output_tokens=s.llm_max_output_tokens,
                temperature=s.llm_temperature,
                timeout_seconds=s.llm_timeout_seconds,
                context_tokens=s.llm_context_tokens,
                json_schema=answer_schema([e.marker for e in evidence]),
            ),
        )
        case: dict[str, Any] = {
            "question": question,
            "expected_status": expected,
            "latency_ms": int((time.monotonic() - started) * 1000),
            "local_prompt_tokens": local_tokens,
            "provider_prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
            "finish_reason": result.finish_reason,
        }
        try:
            answer = parse_and_validate(result.text, evidence)
            case.update(
                {
                    "status": answer.status.value,
                    "valid": True,
                    "text": " ".join(p.text for p in answer.paragraphs)[:400],
                    "citations": sorted({s for p in answer.paragraphs for s in p.source_ids}),
                }
            )
            case["matches_expected"] = answer.status.value == expected
        except InvalidModelOutput as exc:
            case.update({"valid": False, "error": exc.reason, "raw_prefix": result.text[:200]})
            case["matches_expected"] = False
        ok = ok and case["valid"]
        report["cases"].append(case)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if ok else 1


def cmd_retrieval_diagnostic(args: argparse.Namespace) -> int:
    """Show scoped retrieval ranks/source IDs for a member, without generation."""
    from application.rag import rrf_fuse

    c = _c()
    principal = _principal(c, args.username)
    scope = c.authz.resolve_scope(principal, None)
    profile = c.profiles.active_for_query(principal.workspace_id)
    if profile is None:
        print("no active embedding profile (nothing indexed yet)")
        return 1
    started = time.monotonic()
    vec = c.embedder.embed_queries([args.question]).vectors[0]
    dense = c.vectors.search(profile, scope, vec, args.k)
    lexical = c.lexical.search(scope, args.question, args.k)
    fused = rrf_fuse(
        {"dense": dense, "lexical": lexical},
        k=c.settings.rrf_k,
        weights={"dense": 1.0, "lexical": c.settings.rrf_lexical_weight},
    )
    with c.uow() as uow:
        passages = {p.chunk_id: p for p in uow.chunks.load_authorized_passages(scope, [f.chunk_id for f in fused])}
    rows = []
    for rank, f in enumerate(fused[: args.k], start=1):
        p = passages.get(f.chunk_id)
        rows.append(
            {
                "rank": rank,
                "chunk_id": str(f.chunk_id),
                "rrf": round(f.rrf_score, 5),
                "branches": dict(f.branch_ranks),
                "authorized_active": p is not None,
                "title": p.title if p else None,
                "pages": list(p.pages) if p else None,
                "section": p.section_path[-1] if p and p.section_path else None,
                "preview": (p.text[:120] if p and args.show_text else None),
            }
        )
    print(
        json.dumps(
            {
                "scope_kbs": len(scope.knowledge_base_ids),
                "dense": len(dense),
                "lexical": len(lexical),
                "elapsed_ms": int((time.monotonic() - started) * 1000),
                "results": rows,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def cmd_ingest_smoke(args: argparse.Namespace) -> int:
    """Upload a file as a manager and wait for the worker to publish it (requires running worker)."""
    c = _c()
    principal = _principal(c, args.username)
    path = Path(args.file)
    with c.uow() as uow:
        kbs = [k for k in uow.kbs.list(principal.workspace_id, None) if k.title == args.kb]
    kb = kbs[0] if kbs else c.admin.create_kb(principal, args.kb, "smoke test")
    with path.open("rb") as fh:
        result = c.documents.upload(principal, kb.id, path.name, fh)
    print(
        json.dumps(
            {"document_id": str(result.document_id), "job_id": str(result.job_id), "duplicate": result.duplicate}
        )
    )
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        view = c.documents.get(principal, result.document_id)
        if view.status in ("ready", "failed", "review", "duplicate"):
            print(
                json.dumps(
                    {
                        "status": view.status,
                        "pages": view.latest.page_count if view.latest else None,
                        "error": view.latest.error_code if view.latest else None,
                    }
                )
            )
            return 0 if view.status in ("ready", "duplicate") else 1
        time.sleep(3)
    print(json.dumps({"status": "timeout"}))
    return 1


def cmd_bulk_ingest(args: argparse.Namespace) -> int:
    """Upload every PDF/DOCX under a folder. Each top-level subfolder becomes a knowledge base of the same
    name; files directly in the root go to --root-kb. Titles include the parent folder (import_title). Safe
    to re-run: files with known bytes are skipped. Invalid files are reported and skipped."""
    from adapters.corpus import active_ingest_jobs, corpus_files, import_title
    from domain.errors import RateLimited

    c = _c()
    principal = _principal(c, args.username)
    root = Path(args.dir)
    files = corpus_files(root)
    kb_cache: dict[str, Any] = {}

    def kb_for(path: Path) -> Any:
        rel = path.relative_to(root)
        title = unicodedata.normalize("NFC", rel.parts[0]) if len(rel.parts) > 1 else args.root_kb
        if title not in kb_cache:
            with c.uow() as uow:
                found = [k for k in uow.kbs.list(principal.workspace_id, None) if k.title == title]
            kb = found[0] if found else c.admin.create_kb(principal, title, f"Imported from {title}/")
            if kb.status == "archived":  # archived by an earlier import that did not contain this folder
                kb = c.admin.update_kb(principal, kb.id, title=None, description=None, status="active")
            kb_cache[title] = kb
        return kb_cache[title]

    report: dict[str, list[Any]] = {"accepted": [], "duplicate": [], "rejected": []}
    jobs: list[uuid.UUID] = []
    for i, path in enumerate(files, 1):
        rel = str(path.relative_to(root))
        kb = kb_for(path)
        res = None
        for _attempt in range(30):
            try:
                with path.open("rb") as fh:
                    res = c.documents.upload(principal, kb.id, import_title(path.relative_to(root)), fh)
                break
            except RateLimited:
                time.sleep(5)
            except DomainError as exc:
                report["rejected"].append({"file": rel, "code": exc.code})
                break
        else:
            report["rejected"].append({"file": rel, "code": "rate_limited"})
        if res is None:
            continue
        (report["duplicate"] if res.duplicate else report["accepted"]).append(rel)
        if not res.duplicate:
            jobs.append(res.job_id)
        if i % 20 == 0:
            print(f"uploaded {i}/{len(files)}", file=sys.stderr, flush=True)
    archived = _archive_empty_kbs(c, principal) if args.archive_empty_kbs else []
    summary = {k: len(v) for k, v in report.items()}
    print(
        json.dumps(
            {
                "summary": summary,
                "knowledge_bases": sorted(kb_cache),
                "archived_empty": archived,
                "same_bytes_skipped": report["duplicate"],
                "rejected": report["rejected"],
            },
            ensure_ascii=False,
            indent=2,
        ),
        flush=True,
    )
    # After an interruption the files are already stored but their jobs may still be open: wait for them too.
    jobs += [j for j in active_ingest_jobs(c) if j not in set(jobs)]
    if not args.wait or not jobs:
        return 0
    deadline = time.monotonic() + args.timeout
    while time.monotonic() < deadline:
        with c.uow() as uow:
            states = [uow.jobs.get(j) for j in jobs]
        done = [s for s in states if s and s.status.value in ("succeeded", "failed", "needs_review", "cancelled")]
        counts: dict[str, int] = {}
        for s in done:
            counts[s.status.value] = counts.get(s.status.value, 0) + 1
        print(f"processed {len(done)}/{len(jobs)} {counts}", file=sys.stderr, flush=True)
        if len(done) == len(jobs):
            failed = [{"job": str(s.id), "code": s.error_code} for s in done if s.status.value != "succeeded"]
            print(json.dumps({"processed": counts, "not_published": failed}, indent=2), flush=True)
            return 0
        time.sleep(30)
    print("timeout waiting for jobs (they continue in the background)", file=sys.stderr)
    return 1


def _archive_empty_kbs(c: Container, principal: Any) -> list[str]:
    """Archive knowledge bases without documents (reversible; grants are kept)."""
    archived = []
    with c.uow() as uow:
        kbs = uow.kbs.list(principal.workspace_id, None)
        empty = [
            k
            for k in kbs
            if k.status == "active" and uow.documents.list(principal.workspace_id, frozenset({k.id}), 0, 1)[1] == 0
        ]
    for kb in empty:
        c.admin.update_kb(principal, kb.id, title=None, description=None, status="archived")
        archived.append(kb.title)
    return archived


def cmd_reset_corpus(args: argparse.Namespace) -> int:
    """Delete every document, job, index point and stored file. Users, knowledge bases and grants stay."""
    from adapters.corpus import corpus_counts, reset_corpus

    c = _c()
    if not args.confirm:
        print(json.dumps({"would_delete": corpus_counts(c), "with_chats": args.with_chats}, indent=2))
        print("Nothing was deleted. Back up first (ops backup), then re-run with --confirm.", file=sys.stderr)
        return 2
    print(json.dumps(reset_corpus(c, with_chats=args.with_chats), indent=2))
    return 0


def cmd_verify_corpus(args: argparse.Namespace) -> int:
    """Check that every file of a folder is stored, and that PostgreSQL and Qdrant hold the same chunks."""
    from adapters.corpus import verify_corpus

    report = verify_corpus(_c(), Path(args.dir))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


# ============================================================================ index maintenance


def _reembed_current(c: Container, profile: Any, workspace_id: uuid.UUID) -> int:
    from sqlalchemy import text

    from application.profiles import point_id
    from domain.models import VectorPoint

    c.vectors.ensure_collection(profile)
    count = 0
    with c.engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT c.id, c.knowledge_base_id, c.document_id, c.version_id, c.processing_revision, c.retrieval_text "
                "FROM chunks c JOIN documents d ON d.current_version_id = c.version_id AND d.deleted_at IS NULL "
                "JOIN document_versions v ON v.id = c.version_id AND v.processing_revision = c.processing_revision "
                "WHERE c.workspace_id = :ws ORDER BY c.version_id, c.ordinal"
            ),
            {"ws": workspace_id},
        ).all()
    over = [
        r.id
        for r, n in zip(rows, c.embedder.count_tokens("passage", [r.retrieval_text for r in rows]), strict=True)
        if n > profile.max_tokens
    ]
    if over:
        raise SystemExit(f"{len(over)} chunks exceed the new model's limit; a new processing revision is required")
    batch = c.settings.embedding_batch_size
    for i in range(0, len(rows), batch):
        part = rows[i : i + batch]
        result = c.embedder.embed_passages([r.retrieval_text for r in part])
        points = [
            VectorPoint(
                point_id(workspace_id, r.id, profile.fingerprint),
                vec,
                workspace_id,
                r.knowledge_base_id,
                r.document_id,
                r.version_id,
                r.id,
                profile.id,
                r.processing_revision,
            )
            for r, vec in zip(part, result.vectors, strict=True)
        ]
        c.vectors.upsert(profile, points)
        with c.uow() as uow:
            uow.chunk_embeddings.upsert_pending(profile.id, [(p.chunk_id, p.point_id) for p in points])
            uow.chunk_embeddings.mark_indexed(profile.id, [p.chunk_id for p in points])
            uow.commit()
        count += len(points)
    return count


def cmd_rebuild_vectors(args: argparse.Namespace) -> int:
    """Rebuild the active Qdrant collection from canonical PostgreSQL chunks (e.g. after Qdrant loss)."""
    c = _c()
    with c.uow() as uow:
        workspaces = uow.workspaces.list_all()
    total = 0
    for ws in workspaces:
        profile = c.profiles.ensure_active(ws.id)
        total += _reembed_current(c, profile, ws.id)
    print(json.dumps({"reembedded_chunks": total}))
    return 0


def cmd_rebuild_lexical(args: argparse.Namespace) -> int:
    """Fill the Qdrant keyword index from the current PostgreSQL chunks and drop entries of non-current
    versions. Idempotent; works before LEXICAL_PROVIDER=qdrant is set, so the switch has no gap."""
    from adapters.qdrant_lexical import fill_from_postgres

    c = _c()
    store = c.qdrant_lexical
    if args.recreate and store.client.collection_exists(store.collection):
        store.client.delete_collection(store.collection)
    store._ensured = False
    store.ensure_collection()
    with c.uow() as uow:
        workspaces = uow.workspaces.list_all()
    indexed, orphans, started = 0, 0, time.monotonic()
    for ws in workspaces:
        indexed += fill_from_postgres(store, c.engine, ws.id, batch=args.batch)
        version_ids = list(store.iter_version_ids(ws.id))
        with c.uow() as uow:
            bad = uow.versions.non_current_version_ids(ws.id, version_ids)
        for vid in bad:
            store.delete_version(ws.id, vid)
        orphans += len(bad)
    stale = sorted(
        col.name
        for col in store.client.get_collections().collections
        if col.name.startswith("chunks_lexical_") and col.name != store.collection
    )
    print(
        json.dumps(
            {
                "collection": store.collection,
                "indexed_chunks": indexed,
                "orphan_versions_removed": orphans,
                "stale_collections": stale,
                "elapsed_s": round(time.monotonic() - started, 1),
            }
        )
    )
    return 0


def cmd_switch_embedding_profile(args: argparse.Namespace) -> int:
    """Embedding-model migration: new immutable profile + collection, re-embed, then atomic pointer switch."""
    from application.profiles import profile_from_info

    if not args.confirm:
        print("Pause uploads first (stop the worker) so no mutation is missed, then re-run with --confirm.")
        return 2
    c = _c()
    info = c.embedder.info()
    new = profile_from_info(info)
    with c.uow() as uow:
        stored = uow.profiles.create(new)
        uow.commit()
        workspaces = uow.workspaces.list_all()
    for ws in workspaces:
        if ws.active_embedding_profile_id == stored.id:
            continue
        n = _reembed_current(c, stored, ws.id)
        with c.uow() as uow:
            uow.workspaces.set_active_profile(ws.id, stored.id)
            uow.commit()
        print(
            json.dumps(
                {
                    "workspace": str(ws.id),
                    "profile": stored.fingerprint,
                    "reembedded": n,
                    "previous_profile_kept_for_rollback": str(ws.active_embedding_profile_id),
                }
            )
        )
    return 0


def cmd_purge_deleted(_args: argparse.Namespace) -> int:
    from domain.models import JobType

    c = _c()
    with c.uow() as uow:
        docs = uow.documents.list_deleted(datetime.now(UTC))
        for d in docs:
            job = uow.jobs.create(
                d.workspace_id, JobType.PURGE_DOCUMENT, document_id=d.id, version_id=None, payload={}, max_attempts=5
            )
            uow.outbox.add(job.id, "purge")
        uow.commit()
    print(json.dumps({"purge_jobs": len(docs)}))
    return 0


# ============================================================================ backup / restore


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _access_matrix(engine: Any) -> dict[str, list[str]]:
    """username -> sorted readable document ids, computed with the production policy SQL."""
    from sqlalchemy import text

    sql = text("""
        SELECT u.username, d.id AS doc
        FROM users u
        JOIN workspace_memberships m ON m.user_id = u.id
        JOIN documents d ON d.workspace_id = m.workspace_id AND d.deleted_at IS NULL AND d.current_version_id IS NOT NULL
        JOIN knowledge_bases k ON k.id = d.knowledge_base_id AND k.status = 'active'
        WHERE u.is_active AND (m.role = 'manager' OR EXISTS (
            SELECT 1 FROM kb_grants g WHERE g.knowledge_base_id = k.id AND g.user_id = u.id))
        ORDER BY 1, 2""")
    out: dict[str, list[str]] = {}
    with engine.connect() as conn:
        for r in conn.execute(sql):
            out.setdefault(r.username, []).append(str(r.doc))
    return out


def _pg_env(c: Container) -> dict[str, str]:
    s = c.settings
    return {**os.environ, "PGPASSWORD": s.postgres_migration_password.get_secret_value()}


def cmd_backup(args: argparse.Namespace) -> int:
    c = _c()
    s = c.settings
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = Path(args.dir) / stamp
    out.mkdir(parents=True, exist_ok=False)
    dump = out / "postgres.dump"
    subprocess.run(
        [
            "pg_dump",
            "-Fc",
            "-h",
            s.postgres_host,
            "-p",
            str(s.postgres_port),
            "-U",
            s.postgres_migration_user,
            "-d",
            s.postgres_db,
            "-f",
            str(dump),
        ],
        check=True,
        env=_pg_env(c),
    )
    blobs = out / "blobs.tar"
    with tarfile.open(blobs, "w") as tar:
        tar.add(str(s.blob_root), arcname="blobs")
    manifest = {
        "created_at": stamp,
        "files": {p.name: {"sha256": _sha256_file(p), "bytes": p.stat().st_size} for p in (dump, blobs)},
        "access_matrix": _access_matrix(c.engine),
        "config": s.safe_summary(),
    }
    model_manifest = Path("/app/config/generated/model-manifest.json")
    if model_manifest.exists():
        manifest["model_manifest"] = json.loads(model_manifest.read_text(encoding="utf-8"))
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"backup": str(out), "files": manifest["files"]}))
    print("Secrets are NOT included; back them up separately.", file=sys.stderr)
    return 0


def cmd_restore_verify(args: argparse.Namespace) -> int:
    """Restore a backup into an *isolated* database and verify documents and access rules match."""
    from sqlalchemy import create_engine

    c = _c()
    folder = Path(args.backup)
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    for name, meta in manifest["files"].items():
        if _sha256_file(folder / name) != meta["sha256"]:
            print(f"checksum mismatch: {name}", file=sys.stderr)
            return 1
    target = args.target_db
    s = c.settings
    if target == s.postgres_db and not args.i_know_this_is_not_production:
        print("Refusing to restore over the live database. Use a separate --target-db.", file=sys.stderr)
        return 2
    env = _pg_env(c)
    base = ["-h", s.postgres_host, "-p", str(s.postgres_port), "-U", s.postgres_migration_user]
    subprocess.run(["dropdb", "--if-exists", *base, target], check=True, env=env)
    subprocess.run(["createdb", *base, target], check=True, env=env)
    subprocess.run(
        [
            "pg_restore",
            "--no-owner",
            "--exit-on-error",
            *base,
            "-d",
            target,
            str(folder / "postgres.dump"),
        ],
        check=True,
        env=env,
    )
    url = s.database_url(migration=True).rsplit("/", 1)[0] + "/" + target
    engine = create_engine(url)
    restored = _access_matrix(engine)
    engine.dispose()
    with tarfile.open(folder / "blobs.tar") as tar:
        names = set(tar.getnames())
    same = restored == manifest["access_matrix"]
    print(json.dumps({"access_matrix_matches": same, "users": len(restored), "blob_entries": len(names)}))
    if not args.keep:
        subprocess.run(["dropdb", "--if-exists", *base, target], check=True, env=env)
    return 0 if same else 1


# ============================================================================ metrics


def cmd_metrics(args: argparse.Namespace) -> int:
    """Operational summary (no user identifiers, no content)."""
    from sqlalchemy import text

    from application.timing import percentile, summarize

    c = _c()
    q = {
        "documents_by_latest_status": "SELECT v.index_status, count(*) FROM documents d JOIN document_versions v "
        "ON v.id = d.latest_version_id WHERE d.deleted_at IS NULL GROUP BY 1",
        "jobs_by_type_status": "SELECT type || ':' || status, count(*) FROM jobs GROUP BY 1",
        "pages_by_method": "SELECT method, count(*) FROM document_pages GROUP BY 1",
        "pages_needing_review": "SELECT 'needs_review', count(*) FROM document_pages WHERE needs_review",
        "outbox_pending": "SELECT 'pending', count(*) FROM outbox_events WHERE published_at IS NULL",
        "oldest_waiting_job_seconds": "SELECT 'age', coalesce(extract(epoch FROM now() - min(created_at))::int, 0) "
        "FROM jobs WHERE status IN ('pending', 'queued')",
        "chunks_total": "SELECT 'chunks', count(*) FROM chunks",
        "chat_runs_by_status": "SELECT status, count(*) FROM chat_runs "
        "WHERE created_at > now() - make_interval(hours => :h) GROUP BY 1",
        "answers_by_status": "SELECT answer_status, count(*) FROM messages WHERE role = 'assistant' "
        "AND created_at > now() - make_interval(hours => :h) GROUP BY 1",
    }
    out: dict[str, Any] = {"window_hours": args.hours}
    with c.engine.connect() as conn:
        for name, sql in q.items():
            out[name] = {str(k): int(v) for k, v in conn.execute(text(sql), {"h": int(args.hours)}).all()}
        rows = conn.execute(
            text(
                "SELECT details->'timings' AS t, "
                "(details->'diagnostics'->'usage'->>'prompt_tokens')::float AS pt, "
                "(details->'diagnostics'->'usage'->>'completion_tokens')::float AS ct "
                "FROM chat_runs WHERE status = 'succeeded' AND created_at > now() - make_interval(hours => :h)"
            ),
            {"h": int(args.hours)},
        ).all()

    out["latency"] = summarize([r[0] for r in rows if r[0]])
    for label, idx in (("prompt_tokens", 1), ("completion_tokens", 2)):
        values = [r[idx] for r in rows if r[idx] is not None]
        out[label] = {"p50": percentile(values, 0.5), "p95": percentile(values, 0.95), "n": len(values)}
    answered = out["answers_by_status"].get("answered", 0)
    total = sum(out["answers_by_status"].values())
    out["abstention_rate"] = round(1 - answered / total, 3) if total else None
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


# ============================================================================ main


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m api.cli")
    sub = p.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("bootstrap-manager")
    b.add_argument("--username")
    b.add_argument("--workspace", default="Default")
    b.add_argument("--password-file", help="one-time secret file (e.g. /run/secrets/bootstrap_password)")
    b.set_defaults(fn=cmd_bootstrap_manager)

    r = sub.add_parser("reset-password")
    r.add_argument("--username", required=True)
    r.set_defaults(fn=cmd_reset_password)

    sub.add_parser("model-smoke").set_defaults(fn=cmd_model_smoke)

    d = sub.add_parser("retrieval-diagnostic")
    d.add_argument("--username", required=True)
    d.add_argument("--question", required=True)
    d.add_argument("--k", type=int, default=20)
    d.add_argument("--show-text", action="store_true")
    d.set_defaults(fn=cmd_retrieval_diagnostic)

    i = sub.add_parser("ingest-smoke")
    i.add_argument("--username", required=True)
    i.add_argument("--file", required=True)
    i.add_argument("--kb", default="Smoke test")
    i.add_argument("--timeout", type=int, default=1800)
    i.set_defaults(fn=cmd_ingest_smoke)

    bi = sub.add_parser("bulk-ingest")
    bi.add_argument("--username", required=True)
    bi.add_argument("--dir", required=True)
    bi.add_argument("--root-kb", default="Օրենքներ", help="knowledge base for files directly in --dir")
    bi.add_argument("--wait", action="store_true")
    bi.add_argument("--timeout", type=int, default=12 * 3600)
    bi.add_argument("--archive-empty-kbs", action="store_true", help="archive knowledge bases left without documents")
    bi.set_defaults(fn=cmd_bulk_ingest)

    rc = sub.add_parser("reset-corpus")
    rc.add_argument("--confirm", action="store_true", help="without it, only prints what would be deleted")
    rc.add_argument("--with-chats", action="store_true", help="also delete conversations and feedback")
    rc.set_defaults(fn=cmd_reset_corpus)
    vc = sub.add_parser("verify-corpus")
    vc.add_argument("--dir", required=True)
    vc.set_defaults(fn=cmd_verify_corpus)

    sub.add_parser("rebuild-vectors").set_defaults(fn=cmd_rebuild_vectors)
    rl = sub.add_parser("rebuild-lexical")
    rl.add_argument("--recreate", action="store_true", help="drop and recreate the keyword collection first")
    rl.add_argument("--batch", type=int, default=500)
    rl.set_defaults(fn=cmd_rebuild_lexical)
    sw = sub.add_parser("switch-embedding-profile")
    sw.add_argument("--confirm", action="store_true")
    sw.set_defaults(fn=cmd_switch_embedding_profile)
    sub.add_parser("purge-deleted").set_defaults(fn=cmd_purge_deleted)
    mt = sub.add_parser("metrics")
    mt.add_argument("--hours", type=int, default=24)
    mt.set_defaults(fn=cmd_metrics)

    bk = sub.add_parser("backup")
    bk.add_argument("--dir", default="/backups")
    bk.set_defaults(fn=cmd_backup)
    rv = sub.add_parser("restore-verify")
    rv.add_argument("--backup", required=True)
    rv.add_argument("--target-db", default="armchat_restore_check")
    rv.add_argument("--keep", action="store_true")
    rv.add_argument("--i-know-this-is-not-production", action="store_true")
    rv.set_defaults(fn=cmd_restore_verify)

    args = p.parse_args(argv)
    try:
        return int(args.fn(args))
    except DomainError as exc:
        print(f"error: {exc.code}: {exc.message}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
