"""Typed backend client used by the Streamlit UI.

One instance per browser session (kept in st.session_state). The bearer token lives only in this
object; it is never put in URLs, logs, or any shared/global cache.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, BinaryIO
from uuid import UUID

import httpx

from contracts.v1 import (
    ChatEvent,
    ChatLatencyOut,
    ChatRunOut,
    ConversationDetail,
    ConversationOut,
    DocumentList,
    DocumentOut,
    DocumentVersionOut,
    GrantOut,
    JobOut,
    KnowledgeBaseOut,
    LoginResponse,
    MeResponse,
    PageOut,
    UploadAccepted,
    UserCreated,
    UserOut,
    UserUpdated,
)


@dataclass
class ApiError(Exception):
    status: int
    code: str
    message: str
    request_id: str = ""

    def __str__(self) -> str:
        return f"{self.message} (կոդ՝ {self.code}{', հարցում՝ ' + self.request_id if self.request_id else ''})"


class ApiClient:
    def __init__(self, base_url: str, *, timeout: float = 30.0) -> None:
        self._http = httpx.Client(base_url=base_url, timeout=httpx.Timeout(timeout, connect=5.0))
        self._token: str | None = None

    # ------------------------------------------------------------------ plumbing
    @property
    def authenticated(self) -> bool:
        return self._token is not None

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._token}"} if self._token else {}

    def _raise(self, resp: httpx.Response) -> None:
        if resp.status_code < 400:
            return
        try:
            err = resp.json().get("error", {})
        except ValueError:
            err = {}
        if resp.status_code == 401:
            self._token = None
        raise ApiError(
            resp.status_code,
            err.get("code", "http_error"),
            err.get("message", "Սերվերի սխալ։"),
            err.get("request_id", ""),
        )

    def _req(self, method: str, path: str, **kw: Any) -> httpx.Response:
        try:
            resp = self._http.request(method, path, headers=self._headers(), **kw)
        except httpx.HTTPError as exc:
            raise ApiError(0, "api_unreachable", "Սերվերը անհասանելի է։") from exc
        self._raise(resp)
        return resp

    def close(self) -> None:
        self._http.close()

    # ------------------------------------------------------------------ auth
    def login(self, username: str, password: str) -> LoginResponse:
        resp = self._req("POST", "/api/v1/auth/login", json={"username": username, "password": password})
        data = LoginResponse.model_validate(resp.json())
        self._token = data.token
        return data

    def logout(self) -> None:
        if self._token:
            try:
                self._req("POST", "/api/v1/auth/logout")
            except ApiError:
                pass
        self._token = None

    def change_password(self, current: str, new: str) -> None:
        self._req("POST", "/api/v1/auth/password", json={"current_password": current, "new_password": new})
        self._token = None  # all sessions are revoked; log in again

    def me(self) -> MeResponse:
        return MeResponse.model_validate(self._req("GET", "/api/v1/me").json())

    # ------------------------------------------------------------------ KBs / users / grants
    def knowledge_bases(self) -> list[KnowledgeBaseOut]:
        return [KnowledgeBaseOut.model_validate(x) for x in self._req("GET", "/api/v1/knowledge-bases").json()]

    def create_kb(self, title: str, description: str = "") -> KnowledgeBaseOut:
        resp = self._req("POST", "/api/v1/knowledge-bases", json={"title": title, "description": description})
        return KnowledgeBaseOut.model_validate(resp.json())

    def update_kb(self, kb_id: UUID, **fields: Any) -> KnowledgeBaseOut:
        resp = self._req("PATCH", f"/api/v1/knowledge-bases/{kb_id}", json=fields)
        return KnowledgeBaseOut.model_validate(resp.json())

    def grants(self, kb_id: UUID) -> list[GrantOut]:
        return [GrantOut.model_validate(x) for x in self._req("GET", f"/api/v1/knowledge-bases/{kb_id}/grants").json()]

    def grant(self, kb_id: UUID, user_id: UUID) -> GrantOut:
        resp = self._req("PUT", f"/api/v1/knowledge-bases/{kb_id}/grants/{user_id}", json={"permission": "read"})
        return GrantOut.model_validate(resp.json())

    def revoke(self, kb_id: UUID, user_id: UUID) -> None:
        self._req("DELETE", f"/api/v1/knowledge-bases/{kb_id}/grants/{user_id}")

    def users(self) -> list[UserOut]:
        return [UserOut.model_validate(x) for x in self._req("GET", "/api/v1/users").json()]

    def create_user(self, username: str, role: str, email: str | None = None) -> UserCreated:
        resp = self._req("POST", "/api/v1/users", json={"username": username, "role": role, "email": email})
        return UserCreated.model_validate(resp.json())

    def update_user(self, user_id: UUID, **fields: Any) -> UserUpdated:
        return UserUpdated.model_validate(self._req("PATCH", f"/api/v1/users/{user_id}", json=fields).json())

    # ------------------------------------------------------------------ documents
    def documents(self, kb_id: UUID | None = None, offset: int = 0, limit: int = 100) -> DocumentList:
        params: dict[str, Any] = {"offset": offset, "limit": limit}
        if kb_id:
            params["knowledge_base_id"] = str(kb_id)
        return DocumentList.model_validate(self._req("GET", "/api/v1/documents", params=params).json())

    def document(self, document_id: UUID) -> DocumentOut:
        return DocumentOut.model_validate(self._req("GET", f"/api/v1/documents/{document_id}").json())

    def versions(self, document_id: UUID) -> list[DocumentVersionOut]:
        resp = self._req("GET", f"/api/v1/documents/{document_id}/versions")
        return [DocumentVersionOut.model_validate(x) for x in resp.json()]

    def upload(self, kb_id: UUID, filename: str, data: BinaryIO, mime: str) -> UploadAccepted:
        resp = self._req(
            "POST",
            "/api/v1/documents",
            data={"knowledge_base_id": str(kb_id)},
            files={"file": (filename, data, mime)},
            timeout=600,
        )
        return UploadAccepted.model_validate(resp.json())

    def upload_version(self, document_id: UUID, filename: str, data: BinaryIO, mime: str) -> UploadAccepted:
        resp = self._req(
            "POST", f"/api/v1/documents/{document_id}/versions", files={"file": (filename, data, mime)}, timeout=600
        )
        return UploadAccepted.model_validate(resp.json())

    def reindex(self, document_id: UUID) -> UploadAccepted:
        return UploadAccepted.model_validate(self._req("POST", f"/api/v1/documents/{document_id}/reindex").json())

    def delete_document(self, document_id: UUID) -> None:
        self._req("DELETE", f"/api/v1/documents/{document_id}")

    def pages_text(self, document_id: UUID, version_id: UUID) -> list[PageOut]:
        resp = self._req("GET", f"/api/v1/documents/{document_id}/versions/{version_id}/pages-text")
        return [PageOut.model_validate(x) for x in resp.json()]

    def page_png(self, document_id: UUID, version_id: UUID, page: int) -> bytes:
        return self._req(
            "GET", f"/api/v1/documents/{document_id}/versions/{version_id}/pages/{page}", timeout=60
        ).content

    def source_bytes(self, document_id: UUID, version_id: UUID) -> bytes:
        return self._req("GET", f"/api/v1/documents/{document_id}/versions/{version_id}/source", timeout=120).content

    def acknowledge_review(self, document_id: UUID, version_id: UUID) -> None:
        self._req("POST", f"/api/v1/documents/{document_id}/versions/{version_id}/acknowledge-review")

    def retry_ocr(self, document_id: UUID, version_id: UUID, page: int, dpi: int, languages: str) -> None:
        self._req(
            "POST",
            f"/api/v1/documents/{document_id}/versions/{version_id}/pages/{page}/ocr",
            json={"dpi": dpi, "languages": languages},
        )

    def job(self, job_id: UUID) -> JobOut:
        return JobOut.model_validate(self._req("GET", f"/api/v1/jobs/{job_id}").json())

    def cancel_job(self, job_id: UUID) -> JobOut:
        return JobOut.model_validate(self._req("POST", f"/api/v1/jobs/{job_id}/cancel").json())

    # ------------------------------------------------------------------ chat
    def conversations(self) -> list[ConversationOut]:
        return [ConversationOut.model_validate(x) for x in self._req("GET", "/api/v1/conversations").json()]

    def create_conversation(self, kb_ids: list[UUID], title: str = "") -> ConversationOut:
        resp = self._req(
            "POST", "/api/v1/conversations", json={"knowledge_base_ids": [str(k) for k in kb_ids], "title": title}
        )
        return ConversationOut.model_validate(resp.json())

    def conversation(self, conversation_id: UUID) -> ConversationDetail:
        return ConversationDetail.model_validate(self._req("GET", f"/api/v1/conversations/{conversation_id}").json())

    def delete_conversation(self, conversation_id: UUID) -> None:
        self._req("DELETE", f"/api/v1/conversations/{conversation_id}")

    def run(self, run_id: UUID) -> ChatRunOut:
        return ChatRunOut.model_validate(self._req("GET", f"/api/v1/chat-runs/{run_id}").json())

    def feedback(self, message_id: UUID, rating: int, category: str | None = None, comment: str | None = None) -> None:
        self._req(
            "POST",
            f"/api/v1/messages/{message_id}/feedback",
            json={"rating": rating, "category": category, "comment": comment},
        )

    def my_feedback(self) -> list[dict[str, Any]]:
        return list(self._req("GET", "/api/v1/feedback").json())

    def chat_latency(self, hours: int = 24) -> ChatLatencyOut:
        resp = self._req("GET", "/api/v1/metrics/chat-latency", params={"hours": hours})
        return ChatLatencyOut.model_validate(resp.json())

    def ask_stream(
        self,
        conversation_id: UUID,
        question: str,
        idempotency_key: UUID,
        document_ids: list[UUID] | None = None,
        knowledge_base_ids: list[UUID] | None = None,
    ) -> Iterator[ChatEvent]:
        body: dict[str, Any] = {"question": question, "idempotency_key": str(idempotency_key)}
        if document_ids:
            body["document_ids"] = [str(d) for d in document_ids]
        if knowledge_base_ids:
            body["knowledge_base_ids"] = [str(k) for k in knowledge_base_ids]
        try:
            with self._http.stream(
                "POST",
                f"/api/v1/conversations/{conversation_id}/messages",
                json=body,
                headers=self._headers(),
                timeout=httpx.Timeout(30.0, read=60.0, connect=5.0),
            ) as resp:
                if resp.status_code >= 400:
                    resp.read()
                    self._raise(resp)
                for line in resp.iter_lines():
                    if line.strip():
                        yield ChatEvent.model_validate(json.loads(line))
        except httpx.HTTPError as exc:
            raise ApiError(0, "stream_interrupted", "Կապը ընդհատվեց։ Արդյունքը կվերականգնվի։") from exc
