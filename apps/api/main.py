"""FastAPI application: middleware, error mapping, health, routers."""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from adapters.logging_setup import configure_logging, request_id_var
from adapters.settings import get_settings
from adapters.wiring import container
from api import routes_auth_admin, routes_chat, routes_documents
from contracts.v1 import HealthOut
from domain.errors import DomainError

log = logging.getLogger("api")

_SAFE_DETAIL_KEYS = {"max_tokens"}


def _error(status: int, code: str, message: str, details: dict[str, Any] | None = None) -> JSONResponse:
    body = {
        "error": {"code": code, "message": message, "request_id": request_id_var.get() or "", "details": details or {}}
    }
    return JSONResponse(status_code=status, content=body, headers={"Cache-Control": "no-store"})


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    app = FastAPI(
        title="Armenian Document Chat API",
        version="1",
        docs_url="/api/docs" if settings.app_env != "production" else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.app_env != "production" else None,
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        rid = uuid.uuid4().hex
        token = request_id_var.set(rid)
        started = time.monotonic()
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = rid
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers.setdefault("Cache-Control", "no-store")
        route = request.scope.get("route")
        log.info(
            "request",
            extra={
                "method": request.method,
                "path": getattr(route, "path", "unmatched"),
                "status_code": response.status_code,
                "duration_ms": int((time.monotonic() - started) * 1000),
            },
        )
        return response

    @app.exception_handler(DomainError)
    async def domain_error(_request: Request, exc: DomainError) -> JSONResponse:
        details = {k: v for k, v in exc.details.items() if k in _SAFE_DETAIL_KEYS}
        return _error(exc.http_status, exc.code, exc.message, details)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        fields = sorted({".".join(str(p) for p in e.get("loc", ()) if p != "body") for e in exc.errors()})
        return _error(422, "validation_failed", "Մուտքային տվյալները անվավեր են։", {"fields": fields[:20]})

    @app.exception_handler(Exception)
    async def unhandled(_request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled error: %s", type(exc).__name__)
        return _error(500, "internal_error", "Ներքին սխալ։")

    @app.get("/health/live", response_model=HealthOut)
    @app.get("/api/v1/health/live", response_model=HealthOut)
    def live() -> HealthOut:
        return HealthOut(status="ok")

    @app.get("/health/ready", response_model=HealthOut)
    @app.get("/api/v1/health/ready", response_model=HealthOut)
    async def ready() -> JSONResponse:
        checks = await run_in_threadpool(readiness_checks)
        if checks["database"] != "ok":
            status = "unavailable"
        elif all(v == "ok" for k, v in checks.items() if k != "reranker"):
            status = "ok"
        else:
            status = "degraded"
        code = 503 if status == "unavailable" else 200
        return JSONResponse(status_code=code, content=HealthOut(status=status, checks=checks).model_dump())

    app.include_router(routes_auth_admin.router)
    app.include_router(routes_documents.router)
    app.include_router(routes_chat.router)
    return app


def readiness_checks() -> dict[str, str]:
    """Distinguish process liveness, service readiness and model readiness. No URLs or secrets."""
    c = container()
    checks: dict[str, str] = {}

    def run(name: str, fn: Callable[[], object]) -> None:
        try:
            fn()
            checks[name] = "ok"
        except DomainError as exc:
            checks[name] = exc.code
        except Exception as exc:  # noqa: BLE001
            checks[name] = f"error:{type(exc).__name__}"

    required = ["database", "redis", "vector_index", "embedding", "generator", "generator_tokenizer"]
    run("database", c.uow.ping)
    run("redis", c.redis.ping)
    run("vector_index", c.vectors.ping)
    if c.lexical_store is not None:
        run("lexical_index", c.lexical_store.ping)
        required.append("lexical_index")
    run("embedding", c.embedder.info)
    run("generator", c.chat_model.capabilities)
    run("generator_tokenizer", lambda: c.generator_counter.fingerprint)
    checks["chat"] = "ok" if all(checks.get(k) == "ok" for k in required) else "unavailable"
    if c.settings.reranker_enabled:
        run("reranker", lambda: c.reranker.rank("ping", []))
    return checks


app = create_app()
