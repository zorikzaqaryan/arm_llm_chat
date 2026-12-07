"""Embedding/tokenization HTTP service (FastAPI + Sentence Transformers).

- The model is loaded once per process from a pinned revision in the local cache (offline).
- `query: ` / `passage: ` prefixes are applied here and only here.
- Over-limit inputs are rejected with 422; nothing is silently truncated.
- One inference thread with a priority queue: queries are served before bulk passage batches.
"""

from __future__ import annotations

import hashlib
import itertools
import logging
import math
import os
import queue
import threading
from concurrent.futures import Future
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

log = logging.getLogger("embedding")

MODEL_ID = os.environ.get("EMBEDDING_MODEL", "Metric-AI/armenian-text-embeddings-2-large")
REVISION = os.environ.get("EMBEDDING_MODEL_REVISION", "49cbcc0eca0e8c1b452f8d44c47b9d12ac892ebe")
EXPECTED_DIMS = int(os.environ.get("EMBEDDING_EXPECTED_DIMENSIONS", "1024"))
MAX_BATCH = int(os.environ.get("EMBEDDING_BATCH_SIZE", "16"))
MAX_BATCH_BYTES = int(os.environ.get("EMBEDDING_MAX_BATCH_BYTES", str(512 * 1024)))
QUERY_MAX_BATCH = 4
PREFIXES = {"query": "query: ", "passage": "passage: "}
POOLING = "mean"
DEVICE = os.environ.get("EMBEDDING_DEVICE", "cpu")
THREADS = int(os.environ.get("EMBEDDING_TORCH_THREADS", "0"))


class EmbedRequest(BaseModel):
    role: Literal["query", "passage"]
    texts: list[str] = Field(min_length=1)


class TokenizeRequest(BaseModel):
    role: Literal["query", "passage"]
    texts: list[str] = Field(min_length=1, max_length=512)


class _State:
    model: Any = None
    tokenizer: Any = None
    max_tokens: int = 512
    fingerprint: str = ""
    tokenizer_fingerprint: str = ""
    dimensions: int = 0
    ready: bool = False
    error: str | None = None
    work: queue.PriorityQueue[tuple[int, int, list[str], Future[Any]]] = queue.PriorityQueue(maxsize=256)
    seq = itertools.count()


STATE = _State()


def _tokenizer_json_digest() -> str:
    from huggingface_hub import hf_hub_download

    path = hf_hub_download(MODEL_ID, "tokenizer.json", revision=REVISION, local_files_only=True)
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def _load() -> None:
    import torch
    from sentence_transformers import SentenceTransformer

    if THREADS > 0:
        torch.set_num_threads(THREADS)
    model = SentenceTransformer(
        MODEL_ID, revision=REVISION, device=DEVICE, trust_remote_code=False, local_files_only=True
    )
    model.eval()
    STATE.model = model
    STATE.tokenizer = model.tokenizer
    STATE.max_tokens = int(model.max_seq_length)
    probe = model.encode(["passage: Ստուգում", "query: ստուգում"], normalize_embeddings=True, convert_to_numpy=True)
    dims = int(probe.shape[1])
    norms = [float((row**2).sum() ** 0.5) for row in probe]
    if dims != EXPECTED_DIMS:
        raise RuntimeError(f"embedding dimension {dims} != expected {EXPECTED_DIMS}")
    if not all(abs(n - 1.0) < 1e-3 for n in norms):
        raise RuntimeError("embeddings are not normalized")
    STATE.dimensions = dims
    STATE.tokenizer_fingerprint = _tokenizer_json_digest()
    identity = "|".join(
        [
            MODEL_ID,
            REVISION,
            str(dims),
            POOLING,
            "normalized",
            PREFIXES["query"],
            PREFIXES["passage"],
            str(STATE.max_tokens),
            STATE.tokenizer_fingerprint,
        ]
    )
    STATE.fingerprint = "emb-" + hashlib.sha256(identity.encode()).hexdigest()[:24]
    STATE.ready = True
    log.info("embedding model ready dims=%s fingerprint=%s", dims, STATE.fingerprint)


def _worker() -> None:
    try:
        _load()
    except Exception as exc:
        STATE.error = f"{type(exc).__name__}: {exc}"[:500]
        log.exception("embedding model failed to load")
        return
    while True:
        _priority, _seq, texts, fut = STATE.work.get()
        if fut.set_running_or_notify_cancel():
            try:
                vectors = STATE.model.encode(
                    texts,
                    batch_size=len(texts),
                    normalize_embeddings=True,
                    convert_to_numpy=True,
                    show_progress_bar=False,
                )
                fut.set_result(vectors)
            except Exception as exc:  # noqa: BLE001
                fut.set_exception(exc)


def _count(role: str, texts: list[str]) -> list[int]:
    prefix = PREFIXES[role]
    enc = STATE.tokenizer([prefix + t for t in texts], add_special_tokens=True, truncation=False)
    return [len(ids) for ids in enc["input_ids"]]


def _require_ready() -> None:
    if not STATE.ready:
        raise HTTPException(status_code=503, detail={"code": "model_not_ready", "message": STATE.error or "loading"})


@asynccontextmanager
async def lifespan(_app: FastAPI):  # type: ignore[no-untyped-def]
    threading.Thread(target=_worker, name="embedding-inference", daemon=True).start()
    yield


app = FastAPI(title="armchat-embedding", version="1", lifespan=lifespan, docs_url=None, redoc_url=None)


@app.exception_handler(HTTPException)
async def _http_error(_request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "error", "message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content={"error": detail})


@app.get("/health/live")
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready")
def ready() -> JSONResponse:
    if not STATE.ready:
        return JSONResponse(status_code=503, content={"status": "unavailable", "error": STATE.error or "loading"})
    return JSONResponse(content=_info())


def _info() -> dict[str, Any]:
    return {
        "status": "ok",
        "model": MODEL_ID,
        "revision": REVISION,
        "fingerprint": STATE.fingerprint,
        "tokenizer_fingerprint": STATE.tokenizer_fingerprint,
        "dimensions": STATE.dimensions,
        "normalized": True,
        "pooling": POOLING,
        "query_prefix": PREFIXES["query"],
        "passage_prefix": PREFIXES["passage"],
        "max_tokens": STATE.max_tokens,
        "device": DEVICE,
    }


@app.post("/v1/tokenize")
def tokenize(req: TokenizeRequest) -> dict[str, Any]:
    _require_ready()
    counts = _count(req.role, req.texts)
    return {
        "role": req.role,
        "token_counts": counts,
        "max_tokens": STATE.max_tokens,
        "tokenizer_fingerprint": STATE.tokenizer_fingerprint,
    }


@app.post("/v1/embeddings")
def embeddings(req: EmbedRequest) -> dict[str, Any]:
    _require_ready()
    limit = QUERY_MAX_BATCH if req.role == "query" else MAX_BATCH
    if len(req.texts) > limit:
        raise HTTPException(422, {"code": "batch_too_large", "message": f"at most {limit} texts per request"})
    if sum(len(t.encode("utf-8")) for t in req.texts) > MAX_BATCH_BYTES:
        raise HTTPException(422, {"code": "batch_too_large", "message": f"batch exceeds {MAX_BATCH_BYTES} bytes"})
    if any(not t.strip() for t in req.texts):
        raise HTTPException(422, {"code": "empty_text", "message": "texts must be non-empty"})
    counts = _count(req.role, req.texts)
    over = [i for i, n in enumerate(counts) if n > STATE.max_tokens]
    if over:
        raise HTTPException(
            422,
            {
                "code": "input_too_long",
                "message": f"inputs {over} exceed {STATE.max_tokens} tokens (prefix and special tokens included); "
                "split them before embedding",
                "token_counts": counts,
                "max_tokens": STATE.max_tokens,
            },
        )
    fut: Future[Any] = Future()
    priority = 0 if req.role == "query" else 1
    try:
        STATE.work.put_nowait((priority, next(STATE.seq), [PREFIXES[req.role] + t for t in req.texts], fut))
    except queue.Full as exc:
        raise HTTPException(503, {"code": "busy", "message": "embedding queue full"}) from exc
    vectors = fut.result(timeout=300)
    out = vectors.tolist()
    if any(not all(math.isfinite(x) for x in row) for row in out):
        raise HTTPException(500, {"code": "non_finite", "message": "model produced non-finite values"})
    return {
        "role": req.role,
        "vectors": out,
        "model": MODEL_ID,
        "revision": REVISION,
        "fingerprint": STATE.fingerprint,
        "dimensions": STATE.dimensions,
        "normalized": True,
        "token_counts": counts,
    }
