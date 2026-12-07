"""FastAPI dependencies: container, bearer authentication, request context."""

from __future__ import annotations

import hashlib
from typing import Annotated

from fastapi import Depends, Request

from adapters.wiring import Container, container
from domain.errors import Forbidden, Unauthenticated
from domain.models import Principal

_PASSWORD_CHANGE_ALLOWED = {"/api/v1/me", "/api/v1/auth/logout", "/api/v1/auth/password"}


def get_container() -> Container:
    return container()


def _bearer(request: Request) -> str:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise Unauthenticated()
    return token.strip()


def current_principal(request: Request, c: Annotated[Container, Depends(get_container)]) -> Principal:
    principal, expires_at = c.auth.authenticate_with_expiry(_bearer(request))
    request.state.session_expires_at = expires_at
    if principal.must_change_password and request.url.path not in _PASSWORD_CHANGE_ALLOWED:
        raise Forbidden("Անհրաժեշտ է փոխել ժամանակավոր գաղտնաբառը։", code="password_change_required")
    return principal


def client_key(request: Request) -> str:
    """Coarse client context for rate limiting (hashed; never logged raw)."""
    host = request.client.host if request.client else "unknown"
    ua = request.headers.get("user-agent", "")[:200]
    return hashlib.sha256(f"{host}|{ua}".encode()).hexdigest()[:24]


ContainerDep = Annotated[Container, Depends(get_container)]
PrincipalDep = Annotated[Principal, Depends(current_principal)]
