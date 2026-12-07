"""Reranker adapters. Default is a no-op; the HTTP reranker is opt-in after evaluation."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

import httpx

from domain.errors import ServiceUnavailable
from domain.models import RankedPassage


class NoopReranker:
    name = "none"

    def rank(self, query: str, passages: Sequence[RankedPassage]) -> list[RankedPassage]:
        return list(passages)


class HttpReranker:
    name = "http"

    def __init__(self, base_url: str, *, timeout_seconds: float) -> None:
        self.http = httpx.Client(base_url=base_url, timeout=httpx.Timeout(timeout_seconds, connect=3.0))

    def rank(self, query: str, passages: Sequence[RankedPassage]) -> list[RankedPassage]:
        if not passages:
            return []
        try:
            resp = self.http.post("/v1/rerank", json={"query": query, "passages": [p.passage.text for p in passages]})
            resp.raise_for_status()
            scores = resp.json()["scores"]
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise ServiceUnavailable("reranker unavailable", code="reranker_unavailable") from exc
        if len(scores) != len(passages):
            raise ServiceUnavailable("reranker returned wrong count", code="reranker_unavailable")
        rescored = [replace(p, rerank_score=float(s)) for p, s in zip(passages, scores, strict=True)]
        return sorted(rescored, key=lambda p: -(p.rerank_score or 0.0))
