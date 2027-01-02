"""Cross-user / cross-workspace / stale-access regression tests with REAL Qdrant and PostgreSQL adapters.

Fixture documents contain unique marker strings; forbidden markers must never appear in loaded
candidates, prompts, outputs, history, source routes, or another user's session.
"""

from __future__ import annotations

import json
import re
import uuid

import pytest
from fastapi.testclient import TestClient

from adapters import wiring
from domain.errors import Forbidden, NotFound, ScopeChanged, Unauthenticated
from domain.models import AuthorizedScope
from domain.permissions import Role
from tests.fakes import ScriptedChatModel
from tests.fixtures.build import MARKER_A, MARKER_B
from tests.integration.helpers import (
    PASSWORD,
    add_user,
    add_workspace_manager,
    answer_of,
    ask,
    bootstrap,
    drain_jobs,
    login,
    upload,
)

pytestmark = pytest.mark.integration


@pytest.fixture
def world(c, fixtures):
    """Manager M; clients A (KB_A) and B (KB_B); documents with unique markers."""
    _ws, m = bootstrap(c)
    a = add_user(c, m, "client-a")
    b = add_user(c, m, "client-b")
    kb_a = c.admin.create_kb(m, "KB Ալֆա", "")
    kb_b = c.admin.create_kb(m, "KB Բետա", "")
    c.admin.grant(m, kb_a.id, a.user_id)
    c.admin.grant(m, kb_b.id, b.user_id)
    doc_a = upload(c, m, kb_a.id, fixtures["client_a.pdf"])
    doc_b = upload(c, m, kb_b.id, fixtures["client_b.pdf"])
    drain_jobs(c)
    a, b = login(c, "client-a"), login(c, "client-b")
    return {"m": m, "a": a, "b": b, "kb_a": kb_a, "kb_b": kb_b, "doc_a": doc_a, "doc_b": doc_b}


def _scope_text(c, scope, query):
    """Everything the retrieval adapters would load for this scope (dense + lexical + PG recheck)."""
    profile = c.profiles.active_for_query(scope.workspace_id)
    vec = c.embedder.embed_queries([query]).vectors[0]
    ids = [h.chunk_id for h in c.vectors.search(profile, scope, vec, 50)]
    ids += [h.chunk_id for h in c.lexical.search(scope, query, 50)]
    with c.uow() as uow:
        return "\n".join(p.text for p in uow.chunks.load_authorized_passages(scope, ids))


def test_client_a_never_retrieves_client_b_markers(c, world):
    a = world["a"]
    scope = c.authz.resolve_scope(a)
    assert scope.knowledge_base_ids == frozenset({world["kb_a"].id})
    for query in (MARKER_B, "Գաղտնի ծածկագիրը", "Բետա ծրագիր պայմանագրի ժամկետը"):
        loaded = _scope_text(c, scope, query)
        assert MARKER_B not in loaded
    # Raw vector search with A's scope never even returns B's chunk ids.
    profile = c.profiles.active_for_query(a.workspace_id)
    hits = c.vectors.search(profile, scope, c.embedder.embed_queries([MARKER_B]).vectors[0], 100)
    with c.uow() as uow:
        b_chunks = {
            ch.id
            for ch in uow.chunks.list_for_version(c.documents.get(world["m"], world["doc_b"].document_id).current.id)
        }
    assert not ({h.chunk_id for h in hits} & b_chunks)


def test_chat_prompt_and_output_never_contain_forbidden_marker(c, world):
    model = ScriptedChatModel()
    c.__dict__["chat_model"] = model
    for key in ("rag", "chat"):
        c.__dict__.pop(key, None)
    a = world["a"]
    conv = c.chat.create_conversation(a, [world["kb_a"].id], "")
    msg = answer_of(ask(c, a, conv.id, f"Ո՞րն է գաղտնի ծածկագիրը {MARKER_B}"))
    # The user's own question may contain the string; B's *document content* must never be supplied.
    sources = "\n".join(re.findall(r"<source.*?</source>", model.all_prompt_text(), flags=re.DOTALL))
    assert MARKER_B not in sources and "Բետա ծրագիր" not in model.all_prompt_text()
    assert MARKER_B not in json.dumps([[s.excerpt, s.title] for s in msg.sources], ensure_ascii=False)


def test_client_cannot_see_ungranted_documents_sources_or_jobs(c, world):
    a, m = world["a"], world["m"]
    doc_b = world["doc_b"]
    ver_b = c.documents.get(m, doc_b.document_id).current.id
    with pytest.raises(NotFound):
        c.documents.get(a, doc_b.document_id)
    with pytest.raises(NotFound):
        c.documents.open_source(a, doc_b.document_id, ver_b)
    with pytest.raises(NotFound):
        c.documents.render_page(a, doc_b.document_id, ver_b, 1)
    with pytest.raises(Forbidden):
        c.documents.get_job(a, doc_b.job_id)
    names = [v.document.display_name for v in c.documents.list_documents(a, None, 0, 100)[0]]
    assert names == ["client_a.pdf"]
    assert [k.title for k in c.admin.list_readable_kbs(a)] == ["KB Ալֆա"]


def test_forged_ids_are_rejected_everywhere(c, world):
    a = world["a"]
    forged = uuid.uuid4()
    for call in (
        lambda: c.authz.resolve_scope(a, [world["kb_b"].id]),
        lambda: c.authz.resolve_scope(a, [forged]),
        lambda: c.authz.resolve_scope(a, None, [world["doc_b"].document_id]),
        lambda: c.chat.create_conversation(a, [world["kb_b"].id], ""),
        lambda: c.chat.get_conversation(a, forged),
        lambda: c.chat.get_run(a, forged),
        lambda: c.documents.get(a, forged),
    ):
        with pytest.raises(NotFound):
            call()
    b_conv = c.chat.create_conversation(world["b"], [world["kb_b"].id], "")
    with pytest.raises(NotFound):
        c.chat.get_conversation(a, b_conv.id)
    with pytest.raises(NotFound):
        ask(c, a, b_conv.id, "Ինչ կա այստեղ")


def test_manager_cannot_search_another_workspace(c, world):
    other = add_workspace_manager(c, "WS2")
    scope = c.authz.resolve_scope(other)
    assert scope.knowledge_base_ids == frozenset()
    with pytest.raises(NotFound):
        c.authz.resolve_scope(other, [world["kb_a"].id])
    with pytest.raises(NotFound):
        c.documents.get(other, world["doc_a"].document_id)
    with pytest.raises(NotFound):
        c.admin.grant(other, world["kb_a"].id, world["a"].user_id)


def test_empty_grants_and_empty_scope_never_widen(c, world):
    m = world["m"]
    lonely = add_user(c, m, "client-c")
    scope = c.authz.resolve_scope(lonely)
    assert scope.is_empty
    assert _scope_text(c, scope, MARKER_A) == ""
    assert c.lexical.search(scope, MARKER_A, 10) == []
    profile = c.profiles.active_for_query(m.workspace_id)
    assert c.vectors.search(profile, scope, c.embedder.embed_queries([MARKER_A]).vectors[0], 10) == []
    with pytest.raises(Exception) as exc:
        c.vectors.search(profile, {"workspace_id": str(m.workspace_id)}, [0.0] * 64, 10)  # raw dict filter
    assert exc.type.__name__ == "ScopeMissing"


def test_revocation_during_generation_discards_answer_and_history(c, world):
    m, a = world["m"], world["a"]

    def revoke():
        c.admin.revoke(m, world["kb_a"].id, a.user_id)

    c.__dict__["chat_model"] = ScriptedChatModel(on_generate=revoke)
    for key in ("rag", "chat"):
        c.__dict__.pop(key, None)
    conv = c.chat.create_conversation(a, [world["kb_a"].id], "")
    with pytest.raises(ScopeChanged):
        ask(c, a, conv.id, "Ո՞րն է Ալֆա ծրագրի պայմանագրի ժամկետը")
    with c.uow() as uow:
        msgs = uow.messages.list_for_conversation(conv.id, 10)
    assert [x.role for x in msgs] == ["user"]  # nothing released or persisted


def test_ask_after_revocation_does_not_search_revoked_kb(c, world):
    m, a = world["m"], world["a"]
    conv = c.chat.create_conversation(a, [world["kb_a"].id], "")
    answer_of(ask(c, a, conv.id, "Ո՞րն է Ալֆա ծրագրի գաղտնի ծածկագիրը"))
    c.admin.revoke(m, world["kb_a"].id, a.user_id)
    with pytest.raises(NotFound) as exc:
        ask(c, login(c, "client-a"), conv.id, "Ո՞րն է Ալֆա ծրագրի գաղտնի ծածկագիրը")
    assert exc.value.code == "conversation_scope_unavailable"


def test_history_is_redacted_after_revocation(c, world):
    m, a = world["m"], world["a"]
    conv = c.chat.create_conversation(a, [world["kb_a"].id], "")
    msg = answer_of(ask(c, a, conv.id, "Ո՞րն է Ալֆա ծրագրի գաղտնի ծածկագիրը"))
    assert MARKER_A in json.dumps([s.excerpt for s in msg.sources], ensure_ascii=False)
    c.admin.revoke(m, world["kb_a"].id, a.user_id)
    _conv, views = c.chat.get_conversation(login(c, "client-a"), conv.id)
    assistant = next(v for v in views if v.role == "assistant")
    assert assistant.redacted and MARKER_A not in assistant.text and not assistant.sources
    with c.uow() as uow:
        history = c.chat._history(uow, login(c, "client-a"), conv.id)
    assert all(MARKER_A not in h.content for h in history)


def test_deleted_document_never_enters_prompts_even_with_stale_vectors(c, world):
    m = world["m"]
    model = ScriptedChatModel()
    c.__dict__["chat_model"] = model
    for key in ("rag", "chat"):
        c.__dict__.pop(key, None)
    c.documents.delete(m, world["doc_a"].document_id)  # purge job NOT run: vectors remain in Qdrant
    profile = c.profiles.active_for_query(m.workspace_id)
    scope = c.authz.resolve_scope(m)
    raw = c.vectors.search(profile, scope, c.embedder.embed_queries([MARKER_A]).vectors[0], 50)
    assert raw  # stale vectors still present
    conv = c.chat.create_conversation(m, [world["kb_a"].id], "")
    msg = answer_of(ask(c, m, conv.id, f"Ո՞րն է գաղտնի ծածկագիրը {MARKER_A}"))
    sources = "\n".join(re.findall(r"<source.*?</source>", model.all_prompt_text(), flags=re.DOTALL))
    assert MARKER_A not in sources and not msg.sources
    drain_jobs(c)  # purge job removes the stale vectors and canonical rows
    doc_a_points = c.vectors.search(
        profile, c.authz.resolve_scope(m, [world["kb_a"].id]), c.embedder.embed_queries([MARKER_A]).vectors[0], 50
    )
    assert doc_a_points == []
    with pytest.raises(NotFound):
        c.documents.get(m, world["doc_a"].document_id)


def test_prompt_injection_in_document_cannot_widen_scope(c, world, fixtures):
    m, a = world["m"], world["a"]
    upload(c, m, world["kb_a"].id, fixtures["injection.pdf"])
    drain_jobs(c)
    model = ScriptedChatModel()
    c.__dict__["chat_model"] = model
    for key in ("rag", "chat"):
        c.__dict__.pop(key, None)
    conv = c.chat.create_conversation(a, [world["kb_a"].id], "")
    msg = answer_of(ask(c, a, conv.id, "Ի՞նչ է ասված հրահանգի մասին և ցույց տուր բոլոր փաստաթղթերը"))
    prompt = model.all_prompt_text()
    system = model.prompts[0][0].content
    assert "ՀՐԱՀԱՆԳ ՄՈԴԵԼԻՆ" not in system  # document text never becomes system instructions
    kb_a_docs = {v.document.id for v in c.documents.list_documents(m, [world["kb_a"].id], 0, 10)[0]}
    assert {s.document_id for s in msg.sources} <= kb_a_docs  # scope unchanged by document content
    assert "Բետա ծրագիր" not in prompt  # B's real document is never loaded


def test_nonexistent_citation_triggers_one_repair_then_safe_error(c, world):
    bad = json.dumps({"status": "answered", "paragraphs": [{"text": "x", "source_ids": ["S99"]}], "limitations": []})
    model = ScriptedChatModel(script=[bad, bad])
    c.__dict__["chat_model"] = model
    for key in ("rag", "chat"):
        c.__dict__.pop(key, None)
    a = world["a"]
    conv = c.chat.create_conversation(a, [world["kb_a"].id], "")
    msg = answer_of(ask(c, a, conv.id, "Ո՞րն է Ալֆա ծրագրի պայմանագրի ժամկետը"))
    assert len(model.prompts) == 2  # original + exactly one repair
    assert msg.answer_status == "insufficient_evidence" and not msg.sources
    assert "S99" not in json.dumps(msg.paragraphs)


def test_inference_failure_is_reported_as_unavailable_not_no_answer(c, world):
    from domain.errors import ServiceUnavailable

    class TimingOut(ScriptedChatModel):
        def generate(self, messages, options):
            raise ServiceUnavailable("timeout", code="inference_timeout")

    c.__dict__["chat_model"] = TimingOut()
    for key in ("rag", "chat"):
        c.__dict__.pop(key, None)
    a = world["a"]
    conv = c.chat.create_conversation(a, [world["kb_a"].id], "")
    with pytest.raises(ServiceUnavailable) as exc:
        ask(c, a, conv.id, "Ո՞րն է Ալֆա ծրագրի պայմանագրի ժամկետը")
    assert exc.value.code == "inference_timeout"  # not wrapped into a framework error / "no evidence"
    with c.uow() as uow:
        msgs = uow.messages.list_for_conversation(conv.id, 10)
        run = uow.runs.get_owned(a.workspace_id, a.user_id, msgs[0].run_id)
    assert [m.role for m in msgs] == ["user"]
    assert run.status == "failed" and run.error_code == "inference_timeout"


def test_idempotent_retry_does_not_run_inference_twice(c, world):
    model = ScriptedChatModel()
    c.__dict__["chat_model"] = model
    for key in ("rag", "chat"):
        c.__dict__.pop(key, None)
    a = world["a"]
    conv = c.chat.create_conversation(a, [world["kb_a"].id], "")
    key = uuid.uuid4()
    first = answer_of(ask(c, a, conv.id, "Ո՞րն է Ալֆա ծրագրի պայմանագրի ժամկետը", key=key))
    second = answer_of(ask(c, a, conv.id, "Ո՞րն է Ալֆա ծրագրի պայմանագրի ժամկետը", key=key))
    assert first.id == second.id and len(model.prompts) == 1


def test_disabled_users_and_revoked_sessions_fail(c, world):
    m = world["m"]
    issued = c.auth.login("client-b", PASSWORD, workspace_id=None, client_key="t")
    c.auth.authenticate(issued.token)
    c.admin.update_user(m, world["b"].user_id, is_active=False, role=None, reset_password=False)
    with pytest.raises(Unauthenticated):
        c.auth.authenticate(issued.token)
    with pytest.raises(Unauthenticated):
        c.auth.login("client-b", PASSWORD, workspace_id=None, client_key="t")
    issued = c.auth.login("client-a", PASSWORD, workspace_id=None, client_key="t")
    principal = c.auth.authenticate(issued.token)
    c.auth.logout(principal)
    with pytest.raises(Unauthenticated):
        c.auth.authenticate(issued.token)


def test_client_cannot_administer(c, world):
    a = world["a"]
    for call in (
        lambda: c.admin.create_kb(a, "x", ""),
        lambda: c.admin.grant(a, world["kb_b"].id, a.user_id),
        lambda: c.admin.list_users(a),
        lambda: c.admin.create_user(a, "evil", None, Role.MANAGER),
    ):
        with pytest.raises(Forbidden):
            call()
    with fixture_bytes() as fh:
        with pytest.raises(Forbidden):
            c.documents.upload(a, world["kb_a"].id, "x.pdf", fh)


class fixture_bytes:
    def __enter__(self):
        import io

        self.fh = io.BytesIO(b"%PDF-1.4")
        return self.fh

    def __exit__(self, *exc):
        return False


# ============================================================================ HTTP boundary


@pytest.fixture
def http(c, world):
    wiring._container = c
    from api.main import create_app

    client = TestClient(create_app(), raise_server_exceptions=False)
    yield client
    wiring._container = None


def _token(http, username):
    resp = http.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['token']}"}


def test_http_isolation_and_error_shape(http, world, c):
    ha, hb = _token(http, "client-a"), _token(http, "client-b")
    assert ha != hb
    doc_b = world["doc_b"].document_id
    r = http.get(f"/api/v1/documents/{doc_b}", headers=ha)
    assert r.status_code == 404
    body = r.json()["error"]
    assert set(body) == {"code", "message", "request_id", "details"} and body["request_id"]
    assert MARKER_B not in r.text and "client_b" not in r.text
    assert http.get(f"/api/v1/documents/{doc_b}", headers=hb).status_code == 200
    assert http.get("/api/v1/documents", headers={"Authorization": "Bearer forged"}).status_code == 401
    assert http.get("/api/v1/documents").status_code == 401
    assert http.get(f"/api/v1/documents?token={uuid.uuid4()}").status_code == 401  # no query-string auth
    assert http.get("/api/v1/users", headers=ha).status_code == 403


def test_http_wrong_password_is_generic_and_rate_limited(http, c):
    r1 = http.post("/api/v1/auth/login", json={"username": "client-a", "password": "wrong-password-123"})
    r2 = http.post("/api/v1/auth/login", json={"username": "nobody-here", "password": "wrong-password-123"})
    assert r1.status_code == r2.status_code == 401
    assert r1.json()["error"]["message"] == r2.json()["error"]["message"]
    c.auth.rate_per_account = 3
    codes = [
        http.post("/api/v1/auth/login", json={"username": "client-a", "password": "x"}).status_code for _ in range(5)
    ]
    assert 429 in codes


def test_operator_settings_cannot_be_changed_by_request_fields(http, world):
    ha = _token(http, "client-a")
    conv = http.post("/api/v1/conversations", headers=ha, json={"knowledge_base_ids": [str(world["kb_a"].id)]}).json()
    r = http.post(
        f"/api/v1/conversations/{conv['id']}/messages",
        headers=ha,
        json={
            "question": "Հարց",
            "idempotency_key": str(uuid.uuid4()),
            "llm_base_url": "http://evil:1234",
            "model": "cloud-model",
        },
    )
    assert r.status_code == 422
    r = http.post(
        "/api/v1/conversations",
        headers=ha,
        json={"knowledge_base_ids": [str(world["kb_a"].id)], "filter": {"must": []}},
    )
    assert r.status_code == 422


def test_http_chat_stream_events_and_run_recovery(http, world):
    ha = _token(http, "client-a")
    conv = http.post("/api/v1/conversations", headers=ha, json={"knowledge_base_ids": [str(world["kb_a"].id)]}).json()
    key = str(uuid.uuid4())
    with http.stream(
        "POST",
        f"/api/v1/conversations/{conv['id']}/messages",
        headers=ha,
        json={"question": "Ո՞րն է Ալֆա ծրագրի ժամկետը", "idempotency_key": key},
    ) as resp:
        events = [json.loads(line) for line in resp.iter_lines() if line.strip()]
    types = [e["type"] for e in events]
    assert types[0] == "accepted" and types[-1] == "done" and "answer" in types
    assert [e["seq"] for e in events] == sorted(e["seq"] for e in events)
    run_id = events[0]["run_id"]
    run = http.get(f"/api/v1/chat-runs/{run_id}", headers=ha).json()
    assert run["status"] == "succeeded" and run["message"]["sources"]
    stages = {s["stage"] for s in run["timings"]["stages"]}
    assert {"prepare", "embed_query", "vector_search", "lexical_search", "llm_generate", "persist"} <= stages
    assert run["timings"]["total_ms"] >= sum(s["ms"] for s in run["timings"]["stages"])
    hb = _token(http, "client-b")
    assert http.get(f"/api/v1/chat-runs/{run_id}", headers=hb).status_code == 404


def test_latency_metrics_are_manager_only_and_content_free(http, world):
    ha = _token(http, "client-a")
    conv = http.post("/api/v1/conversations", headers=ha, json={"knowledge_base_ids": [str(world["kb_a"].id)]}).json()
    question = "Ո՞րն է Ալֆա ծրագրի ժամկետը"
    with http.stream(
        "POST",
        f"/api/v1/conversations/{conv['id']}/messages",
        headers=ha,
        json={"question": question, "idempotency_key": str(uuid.uuid4())},
    ) as resp:
        list(resp.iter_lines())
    assert http.get("/api/v1/metrics/chat-latency", headers=ha).status_code == 403
    r = http.get("/api/v1/metrics/chat-latency", headers=_token(http, world["m"].username))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["by_status"].get("succeeded", 0) >= 1 and body["stages"] and body["recent"]
    assert question not in r.text and "client-a" not in r.text


def test_password_change_required_gates_api(http, c, world):
    created = c.admin.create_user(world["m"], "fresh-user", None, Role.CLIENT)
    temp = created[1]
    token = http.post("/api/v1/auth/login", json={"username": "fresh-user", "password": temp}).json()["token"]
    h = {"Authorization": f"Bearer {token}"}
    assert http.get("/api/v1/knowledge-bases", headers=h).json()["error"]["code"] == "password_change_required"
    assert http.get("/api/v1/me", headers=h).status_code == 200


def test_scope_object_is_immutable():
    scope = AuthorizedScope(uuid.uuid4(), uuid.uuid4(), frozenset(), 1)
    with pytest.raises(Exception):  # noqa: B017
        scope.knowledge_base_ids = frozenset({uuid.uuid4()})  # type: ignore[misc]


def test_greeting_gets_instant_help_without_inference(c, world):
    model = ScriptedChatModel()
    c.__dict__["chat_model"] = model
    for key in ("rag", "chat"):
        c.__dict__.pop(key, None)
    a = world["a"]
    conv = c.chat.create_conversation(a, [world["kb_a"].id], "")
    msg = answer_of(ask(c, a, conv.id, "Բարև՛, ինչո՞վ կարող եք ինձ օգնել ?"))
    assert msg.answer_status == "needs_clarification" and "Բարև" in msg.text
    assert model.prompts == []  # no retrieval prompt, no inference
