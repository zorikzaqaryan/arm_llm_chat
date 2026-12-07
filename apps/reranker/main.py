"""Optional pair-scoring reranker service (disabled by default; enable only after evaluation).

Respects the model's combined query/passage token budget: passages longer than the budget are
scored in overlapping windows and the maximum window score is used (no silent truncation).
"""

from __future__ import annotations

import os
import threading
from typing import Any

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

MODEL_ID = os.environ.get("RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")
REVISION = os.environ.get("RERANKER_MODEL_REVISION", "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e")
MAX_TOKENS = int(os.environ.get("RERANKER_MAX_TOKENS", "1024"))

app = FastAPI(title="armchat-reranker", docs_url=None, redoc_url=None)
_state: dict[str, Any] = {"model": None, "error": None}
_lock = threading.Lock()


class RerankRequest(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    passages: list[str] = Field(min_length=1, max_length=64)


def _load() -> Any:
    with _lock:
        if _state["model"] is None:
            from sentence_transformers import CrossEncoder

            _state["model"] = CrossEncoder(
                MODEL_ID, revision=REVISION, max_length=MAX_TOKENS, trust_remote_code=False, local_files_only=True
            )
    return _state["model"]


@app.on_event("startup")
def _startup() -> None:
    try:
        _load()
    except Exception as exc:  # noqa: BLE001
        _state["error"] = f"{type(exc).__name__}"


@app.get("/health/live")
def live() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready")
def ready() -> dict[str, Any]:
    if _state["model"] is None:
        raise HTTPException(503, detail=_state["error"] or "loading")
    return {"status": "ok", "model": MODEL_ID, "revision": REVISION, "max_tokens": MAX_TOKENS}


def _windows(tokenizer: Any, query: str, passage: str) -> list[str]:
    q_len = len(tokenizer(query, add_special_tokens=False)["input_ids"])
    budget = MAX_TOKENS - q_len - 4
    ids = tokenizer(passage, add_special_tokens=False)["input_ids"]
    if len(ids) <= budget:
        return [passage]
    step = max(budget // 2, 16)
    return [tokenizer.decode(ids[i : i + budget]) for i in range(0, len(ids), step)]


@app.post("/v1/rerank")
def rerank(req: RerankRequest) -> dict[str, Any]:
    model = _load()
    pairs: list[tuple[str, str]] = []
    owners: list[int] = []
    for idx, passage in enumerate(req.passages):
        for window in _windows(model.tokenizer, req.query, passage):
            pairs.append((req.query, window))
            owners.append(idx)
    scores = model.predict(pairs, show_progress_bar=False)
    best = [float("-inf")] * len(req.passages)
    for owner, score in zip(owners, scores, strict=True):
        best[owner] = max(best[owner], float(score))
    return {"scores": best, "model": MODEL_ID}
