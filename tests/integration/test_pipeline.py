"""Upload -> durable jobs -> extraction -> chunking -> real Qdrant/PostgreSQL indexing -> publication."""

from __future__ import annotations

import io
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import text

from domain.errors import NotFound, PayloadTooLarge, ServiceUnavailable, ValidationFailed
from domain.models import JobStatus
from tests.fakes import FakeEmbedder
from tests.integration.helpers import answer_of, ask, bootstrap, drain_jobs, upload

pytestmark = pytest.mark.integration


def _kb(c, manager, title="Պայմանագրեր"):
    return c.admin.create_kb(manager, title, "")


def test_schema_matches_table_definitions(migration_engine):
    from adapters.db.tables import metadata

    with migration_engine.connect() as conn:
        rows = conn.execute(
            text("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'public'")
        ).all()
    db = {}
    for table, column in rows:
        db.setdefault(table, set()).add(column)
    for table in metadata.sorted_tables:
        assert table.name in db, table.name
        assert {c.name for c in table.columns} == db[table.name], table.name


def test_text_pdf_is_indexed_and_answered_with_correct_page(c, fixtures):
    _ws, manager = bootstrap(c)
    kb = _kb(c, manager)
    res = upload(c, manager, kb.id, fixtures["text.pdf"])
    assert not res.duplicate
    assert JobStatus.SUCCEEDED in drain_jobs(c)
    view = c.documents.get(manager, res.document_id)
    assert view.status == "ready" and view.current.page_count == 3
    with c.uow() as uow:
        chunks = uow.chunks.list_for_version(view.current.id)
        pages = uow.pages.list(view.current.id)
    assert chunks and all(ch.pages for ch in chunks)
    assert [p.method.value for p in pages] == ["native"] * 3
    conv = c.chat.create_conversation(manager, [kb.id], "")
    msg = answer_of(ask(c, manager, conv.id, "Որքա՞ն է պայմանագրի նվազագույն ժամկետը"))
    assert msg.answer_status == "answered"
    assert msg.sources and 2 in msg.sources[0].pages
    assert "մեկ տարի" in msg.sources[0].excerpt


def test_scanned_pdf_runs_through_tesseract_hye(c, fixtures):
    _ws, manager = bootstrap(c)
    kb = _kb(c, manager)
    res = upload(c, manager, kb.id, fixtures["scanned.pdf"])
    drain_jobs(c)
    view = c.documents.get(manager, res.document_id)
    pages = c.documents.list_pages(manager, res.document_id, view.latest.id)
    assert pages[0].method == "ocr" or pages[0].method.value == "ocr"
    assert pages[0].quality["ocr_words"] > 5
    # Real Tesseract hye output. Observed: ժ/Ժ case confusions, hence a case-insensitive check
    # (the lexical index lowercases as well).
    assert "նվազագույն ժամկետը մեկ տարի" in pages[0].text.lower()
    assert view.status in ("ready", "review")


def test_mixed_pdf_routes_per_page_without_duplicate_text(c, fixtures):
    _ws, manager = bootstrap(c)
    kb = _kb(c, manager)
    res = upload(c, manager, kb.id, fixtures["mixed.pdf"])
    drain_jobs(c)
    view = c.documents.get(manager, res.document_id)
    pages = c.documents.list_pages(manager, res.document_id, view.latest.id)
    assert [p.method.value for p in pages] == ["native", "ocr", "native"]
    page_text = "\n".join(p.text.lower() for p in pages)
    # Each fact appears exactly once across pages: no native+OCR duplication of the same page.
    assert page_text.count("նվազագույն ժամկետը") == 1
    assert page_text.count("գույքին պատճառված վնասի") == 1
    assert "նվազագույն" in pages[1].text.lower() and "նվազագույն" not in pages[0].text.lower()


def test_docx_cites_paragraph_anchors(c, fixtures):
    _ws, manager = bootstrap(c)
    kb = _kb(c, manager)
    res = upload(c, manager, kb.id, fixtures["contract.docx"])
    drain_jobs(c)
    conv = c.chat.create_conversation(manager, [kb.id], "")
    msg = answer_of(ask(c, manager, conv.id, "Որքա՞ն է ամսական վարձավճարը"))
    assert msg.sources
    src = msg.sources[0]
    assert not src.pages and any(a.startswith("docx.") for a in src.anchors)
    assert "պարբերություն" in src.location or "աղյուսակ" in src.location
    assert c.documents.get(manager, res.document_id).current.page_count is None


def test_exact_reference_found_by_lexical_branch(c, fixtures):
    _ws, manager = bootstrap(c)
    kb = _kb(c, manager)
    upload(c, manager, kb.id, fixtures["text.pdf"])
    drain_jobs(c)
    scope = c.authz.resolve_scope(manager)
    hits = c.lexical.search(scope, "ՊՄ-2024/117", 10)
    assert hits
    with c.uow() as uow:
        passages = uow.chunks.load_authorized_passages(scope, [hits[0].chunk_id])
    assert "ՊՄ-2024/117" in passages[0].text


def test_duplicate_upload_and_duplicate_delivery_publish_once(c, fixtures):
    _ws, manager = bootstrap(c)
    kb = _kb(c, manager)
    first = upload(c, manager, kb.id, fixtures["text.pdf"])
    again = upload(c, manager, kb.id, fixtures["text.pdf"], name="copy.pdf")
    assert again.duplicate and again.document_id == first.document_id
    drain_jobs(c)
    runner = c.job_runner(with_extraction=True)
    assert runner.run(first.job_id) is None  # redelivered message: lease claim fails, nothing re-runs
    with c.uow() as uow:
        _docs, total = uow.documents.list(manager.workspace_id, frozenset({kb.id}), 0, 10)
        versions = uow.versions.list_for_document(first.document_id)
    assert total == 1 and len(versions) == 1
    profile = c.profiles.active_for_query(manager.workspace_id)
    with c.uow() as uow:
        n_chunks = uow.chunks.count_for_version(versions[0].id)
    assert c.vectors.count_version(profile, manager.workspace_id, versions[0].id) == n_chunks


def test_worker_crash_after_vector_upsert_recovers_without_partial_visibility(c, fixtures, monkeypatch):
    _ws, manager = bootstrap(c)
    kb = _kb(c, manager)
    res = upload(c, manager, kb.id, fixtures["text.pdf"])
    from application import jobs as jobs_mod

    original = jobs_mod.JobRunner._ingest

    def crash_before_publish(self, ctx):
        real_count = self.vectors.count_version

        def boom(*a, **k):
            real_count(*a, **k)
            raise SystemExit("simulated worker death after vector upsert")

        self.vectors.count_version = boom
        try:
            return original(self, ctx)
        finally:
            self.vectors.count_version = real_count

    monkeypatch.setattr(jobs_mod.JobRunner, "_ingest", crash_before_publish)
    with pytest.raises(SystemExit):
        drain_jobs(c)
    monkeypatch.setattr(jobs_mod.JobRunner, "_ingest", original)
    # Not visible: vectors exist but the version is not published, so the PostgreSQL re-check drops them.
    assert c.documents.get(manager, res.document_id).current is None
    scope = c.authz.resolve_scope(manager)
    candidates = [h.chunk_id for h in c.lexical.search(scope, "ժամկետը", 10)]
    with c.uow() as uow:
        assert uow.chunks.load_authorized_passages(scope, candidates) == []
    # Lease expires -> reconciliation recovers the job -> publication happens exactly once.
    with c.uow() as uow:
        uow._conn.execute(
            text("UPDATE jobs SET lease_expires_at = now() - interval '1 minute' WHERE id = :id"), {"id": res.job_id}
        )
        uow.commit()
    from application.jobs import OutboxDispatcher

    OutboxDispatcher(c.uow, c.job_queue, reconcile_interval_seconds=1).schedule_reconcile()
    drain_jobs(c)
    view = c.documents.get(manager, res.document_id)
    assert view.status == "ready"
    with c.uow() as uow:
        versions = uow.versions.list_for_document(res.document_id)
    assert len(versions) == 1


def test_deep_reconciliation_prunes_old_maintenance_rows_but_keeps_ingest_history(c, fixtures):
    _ws, manager = bootstrap(c)
    kb = _kb(c, manager)
    res = upload(c, manager, kb.id, fixtures["text.pdf"])
    drain_jobs(c)
    from application.jobs import OutboxDispatcher

    dispatcher = OutboxDispatcher(c.uow, c.job_queue, reconcile_interval_seconds=1)
    assert dispatcher.schedule_reconcile(deep=False)
    drain_jobs(c)
    old = datetime.now(UTC) - timedelta(days=30)
    with c.uow() as uow:
        uow._conn.execute(
            text("UPDATE jobs SET finished_at = :old WHERE status IN ('succeeded', 'failed', 'cancelled')"),
            {"old": old},
        )
        uow._conn.execute(text("UPDATE outbox_events SET published_at = :old"), {"old": old})
        uow._conn.execute(text("UPDATE auth_sessions SET expires_at = :old"), {"old": old})
        uow.commit()
    import time as _time

    _time.sleep(1.1)  # next reconcile interval bucket
    assert dispatcher.schedule_reconcile(deep=True)
    drain_jobs(c)
    with c.uow() as uow:
        types = dict(
            uow._conn.execute(text("SELECT type, count(*) FROM jobs GROUP BY type")).all()  # type: ignore[arg-type]
        )
        sessions = uow._conn.execute(text("SELECT count(*) FROM auth_sessions")).scalar_one()
        reports = [
            row.progress
            for row in uow._conn.execute(text("SELECT progress FROM jobs WHERE type = 'reconcile' ORDER BY created_at"))
        ]
    assert types.get("ingest_version") == 1  # processing history is kept
    assert types.get("reconcile") == 1  # only the deep run itself survives
    assert sessions == 0
    assert reports[-1]["deep"] == 1 and reports[-1]["pruned_jobs"] >= 1 and reports[-1]["pruned_sessions"] >= 1
    assert c.documents.get(manager, res.document_id).status == "ready"


def test_lost_redis_message_is_requeued_by_reconciliation(c, fixtures):
    _ws, manager = bootstrap(c)
    kb = _kb(c, manager)
    res = upload(c, manager, kb.id, fixtures["text.pdf"])
    from application.jobs import OutboxDispatcher

    OutboxDispatcher(c.uow, c.job_queue, reconcile_interval_seconds=10**9).tick()
    c.job_queue.published.clear()  # Redis lost the message
    with c.uow() as uow:
        uow._conn.execute(
            text("UPDATE jobs SET queued_at = now() - interval '2 hours' WHERE id = :id"), {"id": res.job_id}
        )
        uow.commit()
    OutboxDispatcher(c.uow, c.job_queue, reconcile_interval_seconds=1).schedule_reconcile()
    drain_jobs(c)
    assert c.documents.get(manager, res.document_id).status == "ready"


def test_invalid_uploads_have_useful_errors(c, fixtures, tmp_path):
    _ws, manager = bootstrap(c)
    kb = _kb(c, manager)
    with pytest.raises(ValidationFailed) as e1:
        c.documents.upload(manager, kb.id, "x.pdf", io.BytesIO(b"MZ\x90\x00 not a pdf"))
    assert e1.value.code == "unsupported_file_type"
    with pytest.raises(ValidationFailed) as e2:
        c.documents.upload(manager, kb.id, "x.exe", io.BytesIO(b"hello"))
    assert e2.value.code == "unsupported_file_type"
    with pytest.raises(ValidationFailed) as e3:
        c.documents.upload(manager, kb.id, "x.pdf", io.BytesIO(b"%PDF-1.4 garbage"))
    assert e3.value.code == "invalid_pdf"
    encrypted = _encrypted_pdf(fixtures["text.pdf"].read_bytes())
    with pytest.raises(ValidationFailed) as e4:
        c.documents.upload(manager, kb.id, "secret.pdf", io.BytesIO(encrypted))
    assert e4.value.code == "encrypted_pdf"
    c.documents.max_upload_bytes = 1024
    with pytest.raises(PayloadTooLarge):
        upload(c, manager, kb.id, fixtures["text.pdf"])
    with pytest.raises(NotFound):
        upload(c, manager, __import__("uuid").uuid4(), fixtures["text.pdf"])


def _encrypted_pdf(data: bytes) -> bytes:
    import pypdfium2  # noqa: F401  (reportlab encrypts on write)
    from reportlab.lib import pdfencrypt
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    enc = pdfencrypt.StandardEncryption("user-pass", "owner-pass", canPrint=0)
    cv = canvas.Canvas(buf, encrypt=enc)
    cv.drawString(100, 750, "secret")
    cv.save()
    return buf.getvalue()


def test_embedding_fingerprint_mismatch_fails_instead_of_mixing(c, fixtures):
    _ws, manager = bootstrap(c)
    kb = _kb(c, manager)
    upload(c, manager, kb.id, fixtures["text.pdf"])
    drain_jobs(c)
    c.__dict__["embedder"] = FakeEmbedder(fingerprint="emb-different-model")
    c.__dict__.pop("profiles", None)
    with pytest.raises(ServiceUnavailable) as exc:
        c.profiles.active_for_query(manager.workspace_id)
    assert exc.value.code == "embedding_profile_mismatch"


def test_failed_replacement_keeps_previous_version_live(c, fixtures, monkeypatch):
    _ws, manager = bootstrap(c)
    kb = _kb(c, manager)
    res = upload(c, manager, kb.id, fixtures["text.pdf"])
    drain_jobs(c)
    old = c.documents.get(manager, res.document_id).current.id
    with fixtures["client_a.pdf"].open("rb") as fh:
        c.documents.upload_new_version(manager, res.document_id, "v2.pdf", fh)
    from domain.errors import PermanentJobError

    def broken(*a, **k):
        raise PermanentJobError("parser exploded", code="parse_failed")

    monkeypatch.setattr(c.extractor, "extract", broken)
    drain_jobs(c)
    view = c.documents.get(manager, res.document_id)
    assert view.current.id == old and view.status == "failed"
    assert c.lexical.search(c.authz.resolve_scope(manager), "ժամկետը", 5)


def test_delete_conversation_removes_messages_runs_and_feedback(c, fixtures):
    _ws, manager = bootstrap(c)
    kb = _kb(c, manager)
    upload(c, manager, kb.id, fixtures["text.pdf"])
    drain_jobs(c)
    conv = c.chat.create_conversation(manager, [kb.id], "")
    msg = answer_of(ask(c, manager, conv.id, "Որքա՞ն է պայմանագրի նվազագույն ժամկետը"))
    c.chat.feedback(manager, msg.id, 1, None, None)
    c.chat.delete_conversation(manager, conv.id)
    with pytest.raises(NotFound):
        c.chat.get_conversation(manager, conv.id)
    with c.uow() as uow:
        assert uow.conversations.get_owned(manager.workspace_id, manager.user_id, conv.id) is None
        assert uow.messages.list_for_conversation(conv.id, 10) == []
        assert uow.feedback.list_own(manager.user_id, 0, 10) == []


def test_ask_rebinds_conversation_after_knowledge_base_is_archived(c, fixtures):
    _ws, manager = bootstrap(c)
    old = _kb(c, manager, "Հին")
    upload(c, manager, old.id, fixtures["text.pdf"])
    drain_jobs(c)
    conv = c.chat.create_conversation(manager, [old.id], "")
    answer_of(ask(c, manager, conv.id, "Որքա՞ն է պայմանագրի նվազագույն ժամկետը"))
    c.admin.update_kb(manager, old.id, title=None, description=None, status="archived")
    current = _kb(c, manager, "Նոր")
    upload(c, manager, current.id, fixtures["text.pdf"])
    drain_jobs(c)
    _conv, views = c.chat.get_conversation(manager, conv.id)
    assistant = next(v for v in views if v.role == "assistant")
    assert assistant.redacted
    msg = answer_of(ask(c, manager, conv.id, "Որքա՞ն է պայմանագրի նվազագույն ժամկետը"))
    assert msg.answer_status == "answered"
    rebound, _views = c.chat.get_conversation(manager, conv.id)
    assert current.id in rebound.knowledge_base_ids
    assert old.id not in rebound.knowledge_base_ids


def test_stale_chat_runs_are_marked_failed(c):
    _ws, manager = bootstrap(c)
    kb = c.admin.create_kb(manager, "K", "")
    conv = c.chat.create_conversation(manager, [kb.id], "")
    with c.uow() as uow:
        run = uow.runs.create(conv.id, manager.user_id, manager.workspace_id, __import__("uuid").uuid4(), "q", 1, {})
        uow.commit()
        assert uow.runs.fail_stale_running(datetime.now(UTC) + timedelta(seconds=1)) == 1
        uow.commit()
        assert uow.runs.get_owned(manager.workspace_id, manager.user_id, run.id).status == "failed"
