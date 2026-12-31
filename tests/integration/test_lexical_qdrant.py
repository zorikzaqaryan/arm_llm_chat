"""Keyword search providers against real services. LEXICAL_PROVIDER=qdrant (the default): sparse index in
Qdrant kept in sync by the real job runner; LEXICAL_PROVIDER=postgres: FTS fallback."""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import pytest

from adapters.settings import Settings
from adapters.wiring import Container
from domain.models import LexicalPoint
from tests.fakes import FakeCounter, FakeEmbedder, FakeTokenizer, LocalConcurrency, RecordingQueue, ScriptedChatModel
from tests.integration.conftest import _reset
from tests.integration.helpers import add_workspace_manager, answer_of, ask, bootstrap, drain_jobs, upload

pytestmark = pytest.mark.integration


def _container(settings: Settings, migrated: str, provider: str) -> Container:
    container = Container(settings.model_copy(update={"lexical_provider": provider}))
    container.__dict__["embedder"] = FakeEmbedder()
    container.__dict__["embedding_tokenizer"] = FakeTokenizer()
    container.__dict__["generator_counter"] = FakeCounter()
    container.__dict__["chat_model"] = ScriptedChatModel()
    container.__dict__["job_queue"] = RecordingQueue()
    container.__dict__["generation_limiter"] = LocalConcurrency()
    _reset(migrated, container)
    return container


@pytest.fixture
def cq(settings: Settings, migrated: str) -> Iterator[Container]:
    container = _container(settings, migrated, "qdrant")
    yield container
    container.engine.dispose()


@pytest.fixture
def cp(settings: Settings, migrated: str) -> Iterator[Container]:
    container = _container(settings, migrated, "postgres")
    yield container
    container.engine.dispose()


def test_postgres_provider_still_works_without_a_keyword_collection(cp, fixtures):
    _ws, manager = bootstrap(cp)
    kb = cp.admin.create_kb(manager, "Պայմանագրեր", "")
    upload(cp, manager, kb.id, fixtures["text.pdf"])
    drain_jobs(cp)
    assert cp.lexical_store is None
    assert not cp.qdrant_lexical.client.collection_exists(cp.qdrant_lexical.collection)
    scope = cp.authz.resolve_scope(manager)
    assert cp.lexical.search(scope, "պայմանագրի նվազագույն ժամկետը", 10)
    assert cp.lexical.search(scope, "ՊՄ-2024/117", 10)


def _chunk_count(c: Container, version_id: uuid.UUID) -> int:
    with c.uow() as uow:
        return int(uow.chunks.count_for_version(version_id))


def test_ingestion_fills_the_sparse_index_and_chat_uses_it(cq, fixtures):
    _ws, manager = bootstrap(cq)
    kb = cq.admin.create_kb(manager, "Պայմանագրեր", "")
    res = upload(cq, manager, kb.id, fixtures["text.pdf"])
    drain_jobs(cq)
    ver = cq.documents.get(manager, res.document_id).current
    assert ver is not None
    store = cq.lexical_store
    assert store.count_version(manager.workspace_id, ver.id) == _chunk_count(cq, ver.id) > 0
    store.ping()

    scope = cq.authz.resolve_scope(manager)
    words = store.search(scope, "պայմանագրի նվազագույն ժամկետը", 10)
    assert words and all(h.branch == "sparse" for h in words)
    hits = cq.lexical.search(scope, "ՊՄ-2024/117", 10)
    with cq.uow() as uow:
        top = uow.chunks.load_authorized_passages(scope, [hits[0].chunk_id])
    assert "ՊՄ-2024/117" in top[0].text

    conv = cq.chat.create_conversation(manager, [kb.id], "")
    msg = answer_of(ask(cq, manager, conv.id, "Որքա՞ն է պայմանագրի նվազագույն ժամկետը"))
    assert msg.answer_status == "answered" and msg.sources


def test_sparse_search_is_scoped_to_workspace_and_knowledge_base(cq, fixtures):
    _ws, manager = bootstrap(cq)
    kb = cq.admin.create_kb(manager, "A", "")
    other_kb = cq.admin.create_kb(manager, "B", "")
    upload(cq, manager, kb.id, fixtures["text.pdf"])
    drain_jobs(cq)
    other_ws = add_workspace_manager(cq, "Other")
    query = "պայմանագրի նվազագույն ժամկետը ՊՄ-2024/117"
    assert cq.lexical.search(cq.authz.resolve_scope(other_ws), query, 10) == []
    assert cq.lexical.search(cq.authz.resolve_scope(manager, [other_kb.id]), query, 10) == []
    assert cq.lexical.search(cq.authz.resolve_scope(manager, [kb.id]), query, 10)


def test_new_version_cleanup_purge_and_orphans_keep_the_index_in_sync(cq, fixtures):
    _ws, manager = bootstrap(cq)
    kb = cq.admin.create_kb(manager, "Պայմանագրեր", "")
    res = upload(cq, manager, kb.id, fixtures["text.pdf"])
    drain_jobs(cq)
    store = cq.lexical_store
    ws = manager.workspace_id
    old = cq.documents.get(manager, res.document_id).current.id
    with fixtures["client_a.pdf"].open("rb") as fh:
        cq.documents.upload_new_version(manager, res.document_id, "v2.pdf", fh)
    drain_jobs(cq)
    new = cq.documents.get(manager, res.document_id).current.id
    assert new != old
    assert store.count_version(ws, old) == 0  # cleanup job removed the superseded version
    assert store.count_version(ws, new) == _chunk_count(cq, new)

    stray = uuid.uuid4()  # e.g. a stale worker wrote points after cleanup
    store.upsert(
        [LexicalPoint(uuid.uuid4(), cq.sparse_encoder.encode_document("ժամկետ"), ws, kb.id, res.document_id, stray, 1)]
    )
    assert set(store.iter_version_ids(ws)) == {new, stray}
    runner = cq.job_runner(with_extraction=False)
    assert runner._remove_orphan_lexical() == 1
    assert set(store.iter_version_ids(ws)) == {new}

    cq.documents.delete(manager, res.document_id)
    drain_jobs(cq)
    assert list(store.iter_version_ids(ws)) == []


def test_rebuild_lexical_restores_a_lost_collection(cq, fixtures, monkeypatch):
    from api import cli

    _ws, manager = bootstrap(cq)
    kb = cq.admin.create_kb(manager, "Պայմանագրեր", "")
    res = upload(cq, manager, kb.id, fixtures["text.pdf"])
    drain_jobs(cq)
    ver = cq.documents.get(manager, res.document_id).current.id
    store = cq.lexical_store
    store.client.delete_collection(store.collection)
    with pytest.raises(Exception) as exc:
        store.ping()
    assert getattr(exc.value, "code", "") == "lexical_index_missing"
    monkeypatch.setattr(cli, "_c", lambda: cq)
    assert cli.main(["rebuild-lexical"]) == 0
    assert store.count_version(manager.workspace_id, ver) == _chunk_count(cq, ver)


def test_a_case_named_in_the_question_is_searched_first_and_only_inside_the_readable_scope(cq, fixtures):
    _ws, manager = bootstrap(cq)
    kb = cq.admin.create_kb(manager, "Նախադեպեր", "")
    empty = cq.admin.create_kb(manager, "Դատարկ", "")
    right = upload(cq, manager, kb.id, fixtures["text.pdf"], "Նախադեպեր 2025 — Նախադեպ N 12.pdf")
    drain_jobs(cq)
    scope = cq.authz.resolve_scope(manager, [kb.id])
    profile = cq.profiles.active_for_query(manager.workspace_id)
    with cq.uow() as uow:
        titles = uow.chunks.document_titles(scope, "ախադեպ")
        assert titles == [(right.document_id, "Նախադեպեր 2025 — Նախադեպ N 12.pdf")]
        assert uow.chunks.document_titles(cq.authz.resolve_scope(manager, [empty.id]), "ախադեպ") == []
        assert uow.chunks.document_titles(cq.authz.resolve_scope(add_workspace_manager(cq, "Other")), "ախադեպ") == []

    found = cq.rag.retrieve("2025 թ. թիվ 12 նախադեպով ի՞նչ ժամկետ է սահմանվել", scope, profile)
    assert found.evidence and found.evidence[0].document_id == right.document_id and not found.missing

    conv = cq.chat.create_conversation(manager, [kb.id], "")
    msg = answer_of(ask(cq, manager, conv.id, "2015 թ. թիվ 12 նախադեպով ի՞նչ ժամկետ է սահմանվել"))
    assert msg.answer_status == "insufficient_evidence" and not msg.sources
