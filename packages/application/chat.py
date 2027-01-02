"""Chat use cases: owner-only conversations, idempotent runs, final release checks, redacted history."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from application.authorization import PolicyAuthorizationService, readable_kb_ids, require
from application.profiles import EmbeddingProfiles
from application.rag import HELP_TEXT, NO_EVIDENCE_TEXT, is_smalltalk
from application.timing import RunTimer, bind, summarize
from domain.errors import (
    Busy,
    DomainError,
    NotFound,
    ScopeChanged,
    ServiceUnavailable,
    ValidationFailed,
)
from domain.models import Answer, AnswerParagraph, AnswerStatus, AuthorizedScope, LLMMessage, Principal
from domain.permissions import Permission
from domain.ports import (
    ConcurrencyLimiter,
    EmbeddingClient,
    RagEngine,
    RagRequest,
    TokenCounter,
    UnitOfWork,
    UnitOfWorkFactory,
)
from domain.records import ChatRunRecord, ConversationRecord, MessageRecord, MessageSourceRecord

log = logging.getLogger(__name__)

REDACTED_TEXT = "Այս պատասխանը թաքցված է, քանի որ դրա աղբյուրներն այլևս հասանելի չեն ձեզ։"
EXCERPT_CHARS = 1200

Emit = Callable[[str, Mapping[str, Any]], None]


@dataclass(frozen=True, slots=True)
class ChatSettings:
    max_question_characters: int
    embedding_max_tokens: int
    history_messages: int
    history_tokens: int
    queue_wait_seconds: float
    settings_summary: Mapping[str, Any]
    prompt_version: str
    prompt_sha256: str


@dataclass(frozen=True, slots=True)
class SourceView:
    marker: str
    document_id: UUID
    version_id: UUID
    title: str
    location: str
    pages: tuple[int, ...]
    anchors: tuple[str, ...]
    excerpt: str
    is_current_version: bool


@dataclass(frozen=True, slots=True)
class MessageView:
    id: UUID
    role: str
    text: str
    answer_status: str | None
    paragraphs: tuple[dict[str, Any], ...]
    limitations: tuple[str, ...]
    sources: tuple[SourceView, ...]
    redacted: bool
    created_at: datetime
    run_id: UUID | None
    timings: Mapping[str, Any] | None = None  # assistant messages only; see application.timing


@dataclass(frozen=True, slots=True)
class RunView:
    run: ChatRunRecord
    message: MessageView | None
    timings: Mapping[str, Any] | None = None


@dataclass
class _RunState:
    events: list[str] = field(default_factory=list)


class ChatService:
    def __init__(
        self,
        uow: UnitOfWorkFactory,
        rag: RagEngine,
        embedder: EmbeddingClient,
        profiles: EmbeddingProfiles,
        limiter: ConcurrencyLimiter,
        counter: TokenCounter | None,
        settings: ChatSettings,
    ) -> None:
        self.uow = uow
        self.rag = rag
        self.embedder = embedder
        self.profiles = profiles
        self.limiter = limiter
        self.counter = counter
        self.settings = settings

    # ================================================================== conversations
    def create_conversation(self, principal: Principal, kb_ids: Sequence[UUID], title: str) -> ConversationRecord:
        require(principal, Permission.CHAT_USE)
        with self.uow() as uow:
            PolicyAuthorizationService.resolve_scope_in(uow, principal, list(dict.fromkeys(kb_ids)))
            conv = uow.conversations.create(
                principal.workspace_id, principal.user_id, title.strip()[:200], list(dict.fromkeys(kb_ids))
            )
            uow.commit()
            return conv

    def list_conversations(self, principal: Principal, offset: int, limit: int) -> list[ConversationRecord]:
        with self.uow() as uow:
            return uow.conversations.list_owned(principal.workspace_id, principal.user_id, offset, min(limit, 100))

    def _owned(self, uow: UnitOfWork, principal: Principal, conversation_id: UUID) -> ConversationRecord:
        conv = uow.conversations.get_owned(principal.workspace_id, principal.user_id, conversation_id)
        if conv is None:
            raise NotFound("Զրույցը չի գտնվել։", code="conversation_not_found")
        return conv

    def _conversation_kb_ids(
        self,
        uow: UnitOfWork,
        principal: Principal,
        conv: ConversationRecord,
        kb_ids: Sequence[UUID] | None,
    ) -> list[UUID]:
        """Keep a conversation on knowledge bases the caller can still read.

        Archived or revoked bases are dropped. If none remain (corpus replaced, grant lost),
        the conversation is rebound to the requested readable bases, or to every readable base.
        A live conversation cannot be widened to bases it was not created with.
        """
        readable = readable_kb_ids(uow, principal)
        live = [k for k in conv.knowledge_base_ids if k in readable]
        if kb_ids:
            wanted = list(dict.fromkeys(kb_ids))
            if live:
                if not set(wanted) <= set(conv.knowledge_base_ids):
                    raise NotFound("Գիտելիքների բազան չի գտնվել։", code="knowledge_base_not_found")
                chosen = [k for k in wanted if k in readable]
            else:
                chosen = [k for k in wanted if k in readable]
                if chosen:
                    uow.conversations.set_kb_ids(conv.id, chosen)
        elif live:
            chosen = live
            if set(live) != set(conv.knowledge_base_ids):
                uow.conversations.set_kb_ids(conv.id, live)
        else:
            chosen = sorted(readable, key=str)
            if chosen:
                uow.conversations.set_kb_ids(conv.id, chosen)
        if not chosen:
            raise NotFound(
                "Այս զրույցի գիտելիքների բազաներն այլևս հասանելի չեն։ Ընտրեք հասանելի բազա։",
                code="conversation_scope_unavailable",
            )
        return chosen

    def get_conversation(
        self, principal: Principal, conversation_id: UUID, limit: int = 100
    ) -> tuple[ConversationRecord, list[MessageView]]:
        with self.uow() as uow:
            conv = self._owned(uow, principal, conversation_id)
            messages = uow.messages.list_for_conversation(conv.id, min(limit, 200))
            return conv, self._views(uow, principal, messages)

    def delete_conversation(self, principal: Principal, conversation_id: UUID) -> None:
        with self.uow() as uow:
            conv = self._owned(uow, principal, conversation_id)
            uow.conversations.delete(conv.id)
            uow.commit()

    def get_run(self, principal: Principal, run_id: UUID) -> RunView:
        with self.uow() as uow:
            run = uow.runs.get_owned(principal.workspace_id, principal.user_id, run_id)
            if run is None:
                raise NotFound("Հարցումը չի գտնվել։", code="run_not_found")
            message = None
            if run.assistant_message_id is not None:
                rec = uow.messages.get_in_conversation(run.conversation_id, run.assistant_message_id)
                if rec is not None:
                    message = self._views(uow, principal, [rec])[0]
            return RunView(run, message, uow.runs.timings_for([run.id]).get(run.id))

    def feedback(
        self, principal: Principal, message_id: UUID, rating: int, category: str | None, comment: str | None
    ) -> None:
        with self.uow() as uow:
            msg = uow.messages.get_owned(principal.user_id, message_id)
            if msg is None or msg.role != "assistant":
                raise NotFound("Հաղորդագրությունը չի գտնվել։", code="message_not_found")
            uow.feedback.upsert(message_id, principal.user_id, rating, category, (comment or "").strip()[:2000] or None)
            uow.commit()

    # ================================================================== history views
    def _views(self, uow: UnitOfWork, principal: Principal, messages: Sequence[MessageRecord]) -> list[MessageView]:
        doc_ids = [s.document_id for m in messages for s in m.sources]
        readability = PolicyAuthorizationService.source_readability(uow, principal, doc_ids)
        chunk_ids = [s.chunk_id for m in messages for s in m.sources if s.chunk_id]
        chunks = uow.chunks.load_message_excerpts(chunk_ids)
        timings = uow.runs.timings_for([m.run_id for m in messages if m.role == "assistant" and m.run_id])
        views: list[MessageView] = []
        for m in messages:
            payload = dict(m.payload or {})
            if (
                m.role == "assistant"
                and m.sources
                and any(s.document_id not in readability.readable_documents for s in m.sources)
            ):
                views.append(
                    MessageView(
                        m.id, "assistant", REDACTED_TEXT, m.answer_status, (), (), (), True, m.created_at, m.run_id
                    )
                )
                continue
            meta = {s["marker"]: s for s in payload.get("sources", [])}
            by_marker: dict[str, list[MessageSourceRecord]] = {}
            for s in m.sources:
                by_marker.setdefault(s.marker, []).append(s)
            sources: list[SourceView] = []
            for marker, recs in by_marker.items():
                first = recs[0]
                info = meta.get(marker, {})
                texts = [chunks[r.chunk_id].raw_text for r in recs if r.chunk_id and r.chunk_id in chunks]
                excerpt = "\n".join(texts)
                if len(excerpt) > EXCERPT_CHARS:
                    excerpt = excerpt[:EXCERPT_CHARS].rsplit(" ", 1)[0] + " …"
                sources.append(
                    SourceView(
                        marker=marker,
                        document_id=first.document_id,
                        version_id=first.version_id,
                        title=str(info.get("title", "")),
                        location=str(info.get("location", "")),
                        pages=tuple(info.get("pages", ())),
                        anchors=tuple(info.get("anchors", ())),
                        excerpt=excerpt,
                        is_current_version=readability.current_versions.get(first.document_id) == first.version_id,
                    )
                )
            views.append(
                MessageView(
                    m.id,
                    m.role,
                    m.text,
                    m.answer_status,
                    tuple(payload.get("paragraphs", ())),
                    tuple(payload.get("limitations", ())),
                    tuple(sources),
                    False,
                    m.created_at,
                    m.run_id,
                    timings.get(m.run_id) if m.role == "assistant" and m.run_id else None,
                )
            )
        return views

    def _history(self, uow: UnitOfWork, principal: Principal, conversation_id: UUID) -> list[LLMMessage]:
        """Owner's own history, excluding redacted (no longer readable) assistant messages."""
        if self.settings.history_messages <= 0:
            return []
        records = uow.messages.list_for_conversation(conversation_id, self.settings.history_messages)
        views = self._views(uow, principal, records)
        history: list[LLMMessage] = []
        skip_next_user = False
        for view in reversed(views):  # walk backwards to drop the user turn paired with a redacted answer
            if view.role == "assistant":
                if view.redacted or view.answer_status != AnswerStatus.ANSWERED.value:
                    skip_next_user = True
                    continue
                history.append(LLMMessage("assistant", view.text))
            else:
                if skip_next_user:
                    skip_next_user = False
                    continue
                history.append(LLMMessage("user", view.text))
        history.reverse()
        while history and history[0].role != "user":
            history.pop(0)
        if self.counter is not None:
            while history and self.counter.count_messages(history) > self.settings.history_tokens:
                history = history[2:]
        return history

    # ================================================================== ask
    def validate_question(self, question: str) -> str:
        q = question.strip()
        if not q:
            raise ValidationFailed("Հարցը դատարկ է։", code="empty_question")
        if len(q) > self.settings.max_question_characters:
            raise ValidationFailed(
                f"Հարցը չափազանց երկար է (առավելագույնը {self.settings.max_question_characters} նիշ)։",
                code="question_too_long",
            )
        return q

    def ask(
        self,
        principal: Principal,
        conversation_id: UUID,
        question: str,
        idempotency_key: UUID,
        *,
        kb_ids: Sequence[UUID] | None,
        document_ids: Sequence[UUID] | None,
        emit: Emit,
    ) -> None:
        require(principal, Permission.CHAT_USE)
        question = self.validate_question(question)
        timer = RunTimer()

        with self.uow() as uow:
            conv = self._owned(uow, principal, conversation_id)
            existing = uow.runs.get_by_key(conv.id, principal.user_id, idempotency_key)
        if existing is not None:
            self._replay(principal, existing, emit)
            return

        with self.uow() as uow:
            requested = self._conversation_kb_ids(uow, principal, conv, kb_ids)
            uow.commit()
        with self.uow() as uow:
            scope = PolicyAuthorizationService.resolve_scope_in(uow, principal, requested, document_ids)
        if self.embedder.count_tokens("query", [question])[0] > self.settings.embedding_max_tokens:
            raise ValidationFailed("Հարցը չափազանց երկար է որոնման համար։ Կրճատեք այն։", code="question_too_long")

        with self.uow() as uow:
            run = uow.runs.create(
                conv.id,
                principal.user_id,
                principal.workspace_id,
                idempotency_key,
                question,
                scope.auth_revision,
                {
                    **self.settings.settings_summary,
                    "prompt_version": self.settings.prompt_version,
                    "prompt_sha256": self.settings.prompt_sha256,
                    "kb_ids": [str(k) for k in sorted(scope.knowledge_base_ids)],
                },
            )
            if run is None:  # concurrent duplicate request won the insert
                uow.rollback()
                dup = uow.runs.get_by_key(conv.id, principal.user_id, idempotency_key)
                assert dup is not None
                self._replay(principal, dup, emit)
                return
            uow.messages.add(conv.id, run.id, "user", question, None, {})
            uow.conversations.touch(conv.id, title=conv.title or question[:80])
            history = self._history(uow, principal, conv.id)
            if history and history[-1].role == "user" and history[-1].content == question:
                history = history[:-1]
            uow.commit()
        timer.add("prepare", (time.perf_counter() - timer.started) * 1000)
        emit("accepted", {"run_id": str(run.id)})

        started = time.monotonic()
        token: str | None = None
        try:
            with bind(timer):
                if is_smalltalk(question):  # greeting/help: instant reply, no retrieval or inference
                    with timer.stage("persist"):
                        message = self._release(
                            principal,
                            run,
                            conv,
                            scope,
                            Answer(AnswerStatus.NEEDS_CLARIFICATION, (AnswerParagraph(HELP_TEXT, ()),), (), ()),
                            requested,
                            document_ids,
                            elapsed_ms=int((time.monotonic() - started) * 1000),
                        )
                    emit("answer", {"message": message})
                    return
                with timer.stage("queue_wait"):
                    token = self.limiter.acquire(str(run.id), user_key=str(principal.user_id), timeout_seconds=0)
                    if token is None:
                        emit("queued", {})
                        token = self.limiter.acquire(
                            str(run.id),
                            user_key=str(principal.user_id),
                            timeout_seconds=self.settings.queue_wait_seconds,
                        )
                if token is None:
                    raise Busy()
                profile = self.profiles.active_for_query(principal.workspace_id)
                if profile is None:  # nothing has been indexed in this workspace yet
                    answer = self._no_documents_answer()
                else:
                    answer = self.rag.answer(
                        RagRequest(question=question, scope=scope, profile=profile, history=history, run_id=run.id),
                        principal,
                        lambda stage, data: emit(stage, dict(data)),
                    )
                with timer.stage("persist"):
                    message = self._release(
                        principal,
                        run,
                        conv,
                        scope,
                        answer,
                        requested,
                        document_ids,
                        elapsed_ms=int((time.monotonic() - started) * 1000),
                    )
            emit("answer", {"message": message})
        except ScopeChanged as exc:
            self._fail(run.id, "discarded", exc.code)
            raise
        except DomainError as exc:
            self._fail(run.id, "failed", exc.code)
            raise
        except Exception:
            self._fail(run.id, "failed", "internal_error")
            raise
        finally:
            if token is not None:
                self.limiter.release(token, user_key=str(principal.user_id))
            self._save_timings(run.id, timer)

    def _save_timings(self, run_id: UUID, timer: RunTimer) -> None:
        """Best effort: timings are telemetry and must never fail or alter the run outcome."""
        snapshot = timer.snapshot()
        log.info(
            "chat run timings",
            extra={
                "event": "chat_timings",
                "duration_ms": snapshot["total_ms"],
                "timings": {s["stage"]: s["ms"] for s in snapshot["stages"]},
            },
        )
        try:
            with self.uow() as uow:
                uow.runs.record_timings(run_id, snapshot)
                uow.commit()
        except Exception:
            log.exception("could not store timings for run %s", run_id)

    def get_timings(self, principal: Principal, hours: int) -> dict[str, Any]:
        """Workspace latency summary for operators: durations and statuses only, no questions or users."""
        require(principal, Permission.METRICS_READ)
        with self.uow() as uow:
            runs = uow.runs.timings_since(principal.workspace_id, datetime.now(UTC) - timedelta(hours=hours))
        with_timings = [r for r in runs if r.timings]
        by_status: dict[str, int] = {}
        for r in runs:
            by_status[r.status] = by_status.get(r.status, 0) + 1
        return {
            "window_hours": hours,
            "runs": len(runs),
            "by_status": by_status,
            **summarize([r.timings for r in with_timings if r.status == "succeeded"]),
            "recent": with_timings[:20],
        }

    @staticmethod
    def _no_documents_answer() -> Answer:
        return Answer(AnswerStatus.INSUFFICIENT_EVIDENCE, (AnswerParagraph(NO_EVIDENCE_TEXT, ()),), (), ())

    def _fail(self, run_id: UUID, status: str, code: str) -> None:
        try:
            with self.uow() as uow:
                uow.runs.finish(run_id, status, error_code=code)
                uow.commit()
        except Exception:
            log.exception("could not mark run %s as %s", run_id, status)

    def _release(
        self,
        principal: Principal,
        run: ChatRunRecord,
        conv: ConversationRecord,
        scope: AuthorizedScope,
        answer: Answer,
        requested: Sequence[UUID],
        document_ids: Sequence[UUID] | None,
        *,
        elapsed_ms: int,
    ) -> MessageView:
        """Final authorization/version check and persistence in one transaction. Nothing is
        released to the client before this succeeds."""
        with self.uow() as uow:
            try:
                fresh = PolicyAuthorizationService.resolve_scope_in(uow, principal, requested, document_ids)
            except NotFound as exc:
                raise ScopeChanged() from exc
            readability = PolicyAuthorizationService.source_readability(
                uow, principal, [e.document_id for e in answer.evidence]
            )
            for ev in answer.evidence:
                if ev.knowledge_base_id not in fresh.knowledge_base_ids:
                    raise ScopeChanged()
                if ev.document_id not in readability.readable_documents:
                    raise ScopeChanged()
                if readability.current_versions.get(ev.document_id) != ev.document_version_id:
                    raise ScopeChanged()
            paragraphs = [{"text": p.text, "source_ids": list(p.source_ids)} for p in answer.paragraphs]
            text = "\n\n".join(p.text for p in answer.paragraphs)
            payload = {
                "paragraphs": paragraphs,
                "limitations": list(answer.limitations),
                "sources": [
                    {
                        "marker": e.marker,
                        "title": e.title,
                        "location": e.location,
                        "pages": list(e.pages),
                        "anchors": list(e.anchors),
                    }
                    for e in answer.evidence
                ],
                "degraded": list(answer.degraded),
            }
            msg = uow.messages.add(conv.id, run.id, "assistant", text, answer.status.value, payload)
            uow.messages.add_sources(
                msg.id,
                [
                    MessageSourceRecord(msg.id, e.marker, cid, e.document_id, e.document_version_id)
                    for e in answer.evidence
                    for cid in e.chunk_ids
                ],
            )
            details = {
                "elapsed_ms": elapsed_ms,
                "auth_revision_start": scope.auth_revision,
                "auth_revision_end": fresh.auth_revision,
                "source_versions": {str(e.document_id): str(e.document_version_id) for e in answer.evidence},
                "chunk_ids": [str(c) for e in answer.evidence for c in e.chunk_ids],
                "diagnostics": _safe_diagnostics(answer.diagnostics),
                "degraded": list(answer.degraded),
            }
            uow.runs.finish(run.id, "succeeded", assistant_message_id=msg.id, details=details)
            uow.conversations.touch(conv.id)
            uow.commit()
            stored = uow.messages.get_in_conversation(conv.id, msg.id)
            assert stored is not None
            return self._views(uow, principal, [stored])[0]

    def _replay(self, principal: Principal, run: ChatRunRecord, emit: Emit) -> None:
        """Idempotent retry: never run inference twice for the same key."""
        emit("accepted", {"run_id": str(run.id), "replayed": True})
        deadline = time.monotonic() + 300
        current = run
        while current.status == "running" and time.monotonic() < deadline:
            time.sleep(1.0)
            with self.uow() as uow:
                refreshed = uow.runs.get_owned(principal.workspace_id, principal.user_id, run.id)
            if refreshed is None:
                raise NotFound()
            current = refreshed
            emit("heartbeat", {})
        view = self.get_run(principal, run.id)
        if view.run.status == "succeeded" and view.message is not None:
            emit("answer", {"message": view.message})
            return
        if view.run.status == "running":
            raise ServiceUnavailable("Հարցումը դեռ մշակվում է։", code="run_in_progress")
        code = view.run.error_code or "failed"
        if code == "scope_changed" or view.run.status == "discarded":
            raise ScopeChanged()
        raise ServiceUnavailable("Նախորդ փորձը ձախողվեց։ Ուղարկեք հարցը նորից։", code=code)


def _safe_diagnostics(diag: Mapping[str, Any]) -> dict[str, Any]:
    """Non-content provenance only (ids, counts, timings)."""
    allowed = {
        "rewritten_query_used",
        "dense_hits",
        "lexical_hits",
        "prompt_tokens_local",
        "packing_notes",
        "evidence_supplied",
        "usage",
        "repair_attempted",
        "named_short_laws",
        "fled_scene_pins",
    }
    out = {k: v for k, v in diag.items() if k in allowed or k.startswith("retrieval_attempt_")}
    return out
