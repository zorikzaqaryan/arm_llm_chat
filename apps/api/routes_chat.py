"""Conversations, chat runs (NDJSON progress stream + buffered validated answer), feedback."""

from __future__ import annotations

import asyncio
import contextvars
import json
import logging
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Query, Response
from fastapi.responses import StreamingResponse

from adapters.logging_setup import request_id_var, run_id_var
from api.deps import ContainerDep, PrincipalDep
from api.mappers import message_out, timings_out
from contracts.v1 import (
    AskRequest,
    ChatEvent,
    ChatLatencyOut,
    ChatRunOut,
    ConversationCreate,
    ConversationDetail,
    ConversationOut,
    FeedbackRequest,
    RecentRunTimingOut,
    RunTimingsOut,
    StageLatencyOut,
)
from domain.errors import DomainError
from domain.records import ConversationRecord

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1")

HEARTBEAT_SECONDS = 10.0


def _conv_out(c: ConversationRecord) -> ConversationOut:
    return ConversationOut(
        id=c.id,
        title=c.title,
        knowledge_base_ids=list(c.knowledge_base_ids),
        created_at=c.created_at,
        updated_at=c.updated_at,
    )


@router.post("/conversations", response_model=ConversationOut, status_code=201)
def create_conversation(body: ConversationCreate, principal: PrincipalDep, c: ContainerDep) -> ConversationOut:
    return _conv_out(c.chat.create_conversation(principal, body.knowledge_base_ids, body.title))


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    principal: PrincipalDep, c: ContainerDep, offset: int = Query(0, ge=0), limit: int = Query(50, ge=1, le=100)
) -> list[ConversationOut]:
    return [_conv_out(x) for x in c.chat.list_conversations(principal, offset, limit)]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: UUID, principal: PrincipalDep, c: ContainerDep) -> ConversationDetail:
    conv, messages = c.chat.get_conversation(principal, conversation_id)
    return ConversationDetail(conversation=_conv_out(conv), messages=[message_out(m) for m in messages])


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: UUID, principal: PrincipalDep, c: ContainerDep) -> Response:
    c.chat.delete_conversation(principal, conversation_id)
    return Response(status_code=204)


@router.get("/chat-runs/{run_id}", response_model=ChatRunOut)
def get_run(run_id: UUID, principal: PrincipalDep, c: ContainerDep) -> ChatRunOut:
    view = c.chat.get_run(principal, run_id)
    r = view.run
    return ChatRunOut(
        id=r.id,
        conversation_id=r.conversation_id,
        status=r.status,
        error_code=r.error_code,
        message=message_out(view.message) if view.message else None,
        created_at=r.created_at,
        finished_at=r.finished_at,
        timings=timings_out(view.timings),
    )


@router.get("/metrics/chat-latency", response_model=ChatLatencyOut)
def chat_latency(principal: PrincipalDep, c: ContainerDep, hours: int = Query(24, ge=1, le=24 * 30)) -> ChatLatencyOut:
    summary = c.chat.get_timings(principal, hours)
    return ChatLatencyOut(
        window_hours=summary["window_hours"],
        runs=summary["runs"],
        by_status=summary["by_status"],
        total=StageLatencyOut.model_validate(summary["total"]),
        stages=[StageLatencyOut.model_validate(s) for s in summary["stages"]],
        recent=[
            RecentRunTimingOut(
                run_id=r.run_id,
                status=r.status,
                error_code=r.error_code,
                created_at=r.created_at,
                timings=RunTimingsOut.model_validate(r.timings),
            )
            for r in summary["recent"]
        ],
    )


@router.post("/messages/{message_id}/feedback", status_code=204)
def feedback(message_id: UUID, body: FeedbackRequest, principal: PrincipalDep, c: ContainerDep) -> Response:
    c.chat.feedback(principal, message_id, body.rating, body.category, body.comment)
    return Response(status_code=204)


@router.post("/conversations/{conversation_id}/messages")
async def ask(conversation_id: UUID, body: AskRequest, principal: PrincipalDep, c: ContainerDep) -> StreamingResponse:
    """Streams progress events, then exactly one validated final answer (no live token streaming).

    The answer is buffered until structure, source binding and the final authorization check pass.
    If the client disconnects, the run still completes and can be fetched via GET /chat-runs/{id}.
    """
    question = c.chat.validate_question(body.question)  # 422 before the stream starts
    c.chat.get_conversation(principal, conversation_id, limit=1)  # 404 before the stream starts

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[tuple[str, dict[str, Any]]] = asyncio.Queue(maxsize=256)
    request_id = request_id_var.get() or ""

    def emit(event_type: str, data: Any) -> None:
        if event_type == "accepted" and "run_id" in data:
            run_id_var.set(str(data["run_id"]))
        loop.call_soon_threadsafe(queue.put_nowait, (event_type, dict(data)))

    def work() -> None:
        try:
            c.chat.ask(
                principal,
                conversation_id,
                question,
                body.idempotency_key,
                kb_ids=body.knowledge_base_ids,
                document_ids=body.document_ids,
                emit=emit,
            )
        except DomainError as exc:
            log.info("chat run ended with %s", exc.code)
            emit("error", {"code": exc.code, "message": exc.message, "request_id": request_id})
        except Exception:
            log.exception("chat run crashed")
            emit("error", {"code": "internal_error", "message": "Ներքին սխալ։", "request_id": request_id})
        finally:
            emit("_end", {})

    ctx = contextvars.copy_context()
    loop.run_in_executor(None, ctx.run, work)

    async def events() -> AsyncIterator[bytes]:
        seq = 0
        run_id: str | None = None
        while True:
            try:
                event_type, data = await asyncio.wait_for(queue.get(), timeout=HEARTBEAT_SECONDS)
            except TimeoutError:
                event_type, data = "heartbeat", {}
            if event_type == "_end":
                seq += 1
                yield (
                    ChatEvent(seq=seq, type="done", run_id=UUID(run_id) if run_id else None).model_dump_json() + "\n"
                ).encode()
                return
            if event_type == "accepted":
                run_id = data.get("run_id")
            if event_type == "answer":
                data = {"message": json.loads(message_out(data["message"]).model_dump_json())}
            seq += 1
            event = ChatEvent(
                seq=seq,
                type=event_type,
                run_id=UUID(run_id) if run_id else None,  # type: ignore[arg-type]
                data={k: v for k, v in data.items() if k != "run_id"},
            )
            yield (event.model_dump_json() + "\n").encode()

    return StreamingResponse(
        events(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
