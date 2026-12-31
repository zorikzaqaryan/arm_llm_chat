"""Duplicate detection by text, and the reset / verify steps of the corpus re-import (real stores)."""

from __future__ import annotations

import io
import shutil
import uuid
from pathlib import Path

import pytest

from adapters.corpus import reset_corpus, verify_corpus
from domain.errors import Conflict
from domain.models import IndexStatus, JobType
from tests.integration.helpers import add_user, bootstrap, drain_jobs, upload


def _resaved(source: Path, target: Path) -> Path:
    """Same text, different bytes."""
    import docx

    d = docx.Document(str(source))
    d.core_properties.comments = f"copy {uuid.uuid4()}"
    buf = io.BytesIO()
    d.save(buf)
    assert buf.getvalue() != source.read_bytes()
    target.write_bytes(buf.getvalue())
    return target


def _latest(c, manager, res):
    return c.documents.get(manager, res.document_id)


def test_same_text_in_another_file_is_stored_but_not_indexed(c, fixtures, tmp_path):
    _ws, manager = bootstrap(c)
    kb = c.admin.create_kb(manager, "KB", "")
    first = upload(c, manager, kb.id, fixtures["contract.docx"])
    copy = upload(c, manager, kb.id, _resaved(fixtures["contract.docx"], tmp_path / "copy.docx"))
    assert not copy.duplicate  # different bytes: only the text comparison can find it
    drain_jobs(c)
    original, dup = _latest(c, manager, first), _latest(c, manager, copy)
    assert original.status == "ready" and dup.status == "duplicate"
    assert dup.latest.duplicate_of_document_id == first.document_id and dup.current is None
    assert dup.latest.normalized_text_sha256 == original.current.normalized_text_sha256
    with c.uow() as uow:
        assert uow.chunks.count_for_version(dup.latest.id) == 0
    again = upload(c, manager, kb.id, tmp_path / "copy.docx")
    assert again.duplicate and again.document_id == copy.document_id


def test_duplicates_are_not_matched_across_knowledge_bases(c, fixtures, tmp_path):
    _ws, manager = bootstrap(c)
    a, b = c.admin.create_kb(manager, "A", ""), c.admin.create_kb(manager, "B", "")
    r1 = upload(c, manager, a.id, fixtures["contract.docx"])
    r2 = upload(c, manager, b.id, _resaved(fixtures["contract.docx"], tmp_path / "copy.docx"))
    drain_jobs(c)
    assert _latest(c, manager, r1).status == _latest(c, manager, r2).status == "ready"


def test_deleting_the_original_publishes_its_duplicate(c, fixtures, tmp_path):
    _ws, manager = bootstrap(c)
    kb = c.admin.create_kb(manager, "KB", "")
    first = upload(c, manager, kb.id, fixtures["contract.docx"])
    copies = [
        upload(c, manager, kb.id, _resaved(fixtures["contract.docx"], tmp_path / f"copy{i}.docx")) for i in range(2)
    ]
    drain_jobs(c)
    c.documents.delete(manager, first.document_id)
    drain_jobs(c)
    states = sorted(_latest(c, manager, r).status for r in copies)
    assert states == ["duplicate", "ready"]  # content stays searchable, still only once


def test_first_claim_wins_while_both_are_being_indexed(c, fixtures, tmp_path):
    _ws, manager = bootstrap(c)
    kb = c.admin.create_kb(manager, "KB", "")
    r1 = upload(c, manager, kb.id, fixtures["contract.docx"])
    r2 = upload(c, manager, kb.id, _resaved(fixtures["contract.docx"], tmp_path / "copy.docx"))
    with c.uow() as uow:
        for r in (r1, r2):
            uow.versions.update(r.version_id, index_status=IndexStatus.INDEXING)
        uow.commit()
    with c.uow() as uow:
        assert uow.versions.claim_text(r2.version_id, "h" * 64) is None
        uow.commit()
    with c.uow() as uow:
        assert uow.versions.claim_text(r1.version_id, "h" * 64) == r2.document_id
        uow.versions.update(r1.version_id, index_status=IndexStatus.DUPLICATE, duplicate_of_document_id=r2.document_id)
        uow.commit()
    with c.uow() as uow:  # a retry of the winner must not turn it into a duplicate of its own duplicate
        assert uow.versions.claim_text(r2.version_id, "h" * 64) is None


def test_reset_removes_documents_everywhere_and_keeps_access_setup(c, fixtures, tmp_path):
    _ws, manager = bootstrap(c)
    client = add_user(c, manager, "client-a")
    kb = c.admin.create_kb(manager, "KB", "")
    c.admin.grant(manager, kb.id, client.user_id)
    upload(c, manager, kb.id, fixtures["text.pdf"])
    upload(c, manager, kb.id, fixtures["contract.docx"])
    drain_jobs(c)
    conversation = c.chat.create_conversation(manager, [kb.id], "t")

    report = reset_corpus(c)
    assert report["before"]["documents"] == 2 and report["before"]["chunks"] > 0
    after = report["after"]
    assert after["documents"] == after["chunks"] == after["jobs"] == after["stored_files"] == 0
    assert after["qdrant_points"] and not any(after["qdrant_points"].values())  # collections exist, empty
    assert after["users"] == 2 and after["knowledge_bases"] == 1
    assert c.chat.get_conversation(manager, conversation.id)
    with c.uow() as uow:
        assert uow.grants.granted_kb_ids(manager.workspace_id, client.user_id) == {kb.id}

    res = upload(c, manager, kb.id, fixtures["text.pdf"])  # same bytes import again after a reset
    drain_jobs(c)
    assert not res.duplicate and _latest(c, manager, res).status == "ready"
    assert reset_corpus(c, with_chats=True)["after"]["conversations"] == 0


def test_reset_refuses_while_a_job_is_running(c, fixtures):
    _ws, manager = bootstrap(c)
    kb = c.admin.create_kb(manager, "KB", "")
    res = upload(c, manager, kb.id, fixtures["text.pdf"])
    with c.uow() as uow:
        uow.jobs.mark_queued([res.job_id])
        assert uow.jobs.claim(res.job_id, 60) is not None
        uow.commit()
    with pytest.raises(Conflict):
        reset_corpus(c)
    with c.uow() as uow:
        assert uow.jobs.get(res.job_id).type is JobType.INGEST_VERSION


def test_verify_reports_missing_files_duplicates_and_index_mismatch(c, fixtures, tmp_path):
    _ws, manager = bootstrap(c)
    kb = c.admin.create_kb(manager, "KB", "")
    folder = tmp_path / "in" / "KB"
    folder.mkdir(parents=True)
    shutil.copy(fixtures["text.pdf"], folder / "a.pdf")
    shutil.copy(fixtures["text.pdf"], folder / "b.pdf")
    shutil.copy(fixtures["contract.docx"], folder / "c.docx")
    _resaved(folder / "c.docx", folder / "d.docx")
    shutil.copy(fixtures["client_a.pdf"], folder / "e.pdf")
    for name in ("a.pdf", "b.pdf", "c.docx", "d.docx"):
        res = upload(c, manager, kb.id, folder / name)
    drain_jobs(c)
    report = verify_corpus(c, tmp_path / "in")
    assert report["states"] == {"published": 2, "duplicate_file": 1, "duplicate_text": 1, "missing": 1}
    assert report["missing"] == ["KB/e.pdf"] and not report["ok"] and not report["index_mismatch"]

    (folder / "e.pdf").unlink()
    assert verify_corpus(c, tmp_path / "in")["ok"]
    original = _latest(c, manager, res).latest.duplicate_of_document_id
    c.qdrant_lexical.delete_document(manager.workspace_id, original)
    broken = verify_corpus(c, tmp_path / "in")
    assert not broken["ok"] and broken["index_mismatch"][0]["keywords"] == 0
