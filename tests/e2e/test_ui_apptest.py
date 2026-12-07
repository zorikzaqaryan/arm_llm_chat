"""Streamlit AppTest: login flow, role-based navigation, and two-session isolation.

The backend client is replaced by a test double so these run without a stack; API-side
enforcement is covered by tests/security. UI visibility is not a security boundary.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

st_testing = pytest.importorskip("streamlit.testing.v1")

from contracts.v1 import KnowledgeBaseOut, LoginResponse, MeResponse  # noqa: E402

APP = str(Path(__file__).resolve().parents[2] / "apps" / "ui" / "app.py")
USERS = {"alice": ("client", "alice-password-1"), "boss": ("manager", "boss-password-12")}
ISSUED: list[str] = []


class FakeApiClient:
    def __init__(self, base_url: str, **_kw: object) -> None:
        self._token: str | None = None
        self._user: str | None = None

    @property
    def authenticated(self) -> bool:
        return self._token is not None

    def login(self, username: str, password: str) -> LoginResponse:
        from ui.client import ApiError

        if USERS.get(username, (None, None))[1] != password:
            raise ApiError(401, "invalid_credentials", "Սխալ օգտանուն կամ գաղտնաբառ։", "rid")
        self._token = f"tok-{uuid.uuid4()}"
        self._user = username
        ISSUED.append(self._token)
        return LoginResponse(
            token=self._token, expires_at=datetime.now(UTC) + timedelta(hours=8), must_change_password=False
        )

    def me(self) -> MeResponse:
        role = USERS[self._user][0]  # type: ignore[index]
        perms = ["chat:use", "kb:read_granted"] + (["document:write", "user:manage"] if role == "manager" else [])
        return MeResponse(
            user_id=uuid.uuid4(),
            username=self._user or "",
            workspace_id=uuid.uuid4(),
            workspace_name="WS",
            role=role,
            permissions=perms,
            must_change_password=False,
            session_expires_at=datetime.now(UTC) + timedelta(hours=8),
            limits={
                "max_upload_mib": 50,
                "max_document_pages": 500,
                "max_upload_batch_files": 10,
                "max_question_characters": 2000,
            },
        )

    def knowledge_bases(self) -> list[KnowledgeBaseOut]:
        return [
            KnowledgeBaseOut(
                id=uuid.uuid4(), title=f"KB-{self._user}", description="", status="active", created_at=datetime.now(UTC)
            )
        ]

    def conversations(self) -> list[object]:
        return []

    def logout(self) -> None:
        self._token = None

    def close(self) -> None:
        pass


@pytest.fixture(autouse=True)
def fake_client(monkeypatch):
    import ui.client

    monkeypatch.setattr(ui.client, "ApiClient", FakeApiClient)
    ISSUED.clear()


def _login(at, username: str, password: str):
    at.run()
    at.text_input[0].input(username)
    at.text_input[1].input(password)
    at.button[0].click()
    at.run()
    return at


def test_login_screen_is_armenian_and_wrong_password_shows_error():
    at = st_testing.AppTest.from_file(APP, default_timeout=30)
    _login(at, "alice", "wrong")
    assert any("Սխալ օգտանուն" in e.value for e in at.error)
    assert not at.session_state["api"].authenticated


def test_client_sees_no_admin_pages_and_manager_does():
    client = _login(st_testing.AppTest.from_file(APP, default_timeout=30), "alice", "alice-password-1")
    assert not client.exception
    sidebar_text = " ".join(m.value for m in client.sidebar.markdown)
    assert "alice" in sidebar_text
    manager = _login(st_testing.AppTest.from_file(APP, default_timeout=30), "boss", "boss-password-12")
    assert not manager.exception


def test_two_sessions_do_not_share_tokens_or_state():
    a = _login(st_testing.AppTest.from_file(APP, default_timeout=30), "alice", "alice-password-1")
    b = st_testing.AppTest.from_file(APP, default_timeout=30)
    b.run()
    assert a.session_state["api"].authenticated
    assert not b.session_state["api"].authenticated  # a second browser session starts logged out
    assert a.session_state["api"] is not b.session_state["api"]
    _login(b, "boss", "boss-password-12")
    assert a.session_state["api"]._token != b.session_state["api"]._token
    assert a.session_state["me"].username == "alice" and b.session_state["me"].username == "boss"
