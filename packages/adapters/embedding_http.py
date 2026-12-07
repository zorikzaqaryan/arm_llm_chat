"""HTTP client for the embedding service, with response validation."""

from __future__ import annotations

import math
import time
from collections.abc import Sequence
from typing import Any

import httpx

from domain.errors import ServiceUnavailable, TransientJobError, ValidationFailed
from domain.models import EmbeddingBatch, EmbeddingServiceInfo


class HttpEmbeddingClient:
    def __init__(self, base_url: str, *, timeout_seconds: float, batch_size: int, expected_dimensions: int) -> None:
        self.http = httpx.Client(base_url=base_url, timeout=httpx.Timeout(timeout_seconds, connect=5.0))
        self.batch_size = batch_size
        self.expected_dimensions = expected_dimensions
        self._info: EmbeddingServiceInfo | None = None
        self._info_at = 0.0

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            resp = self.http.post(path, json=body)
        except httpx.HTTPError as exc:
            raise ServiceUnavailable("Ներկառուցման ծառայությունը անհասանելի է։", code="embedding_unavailable") from exc
        if resp.status_code == 422:
            err = resp.json().get("error", {})
            raise ValidationFailed(
                err.get("message", "invalid embedding input"),
                code=err.get("code", "embedding_input"),
                **{k: v for k, v in err.items() if k in ("token_counts", "max_tokens")},
            )
        if resp.status_code >= 500:
            raise ServiceUnavailable("Ներկառուցման ծառայությունը անհասանելի է։", code="embedding_unavailable")
        resp.raise_for_status()
        return resp.json()  # type: ignore[no-any-return]

    def info(self) -> EmbeddingServiceInfo:
        if self._info is not None and time.monotonic() - self._info_at < 60:
            return self._info
        try:
            resp = self.http.get("/health/ready")
        except httpx.HTTPError as exc:
            raise ServiceUnavailable("Ներկառուցման ծառայությունը անհասանելի է։", code="embedding_unavailable") from exc
        if resp.status_code != 200:
            raise ServiceUnavailable("Ներկառուցման մոդելը պատրաստ չէ։", code="embedding_not_ready")
        d = resp.json()
        info = EmbeddingServiceInfo(
            model=d["model"],
            revision=d["revision"],
            fingerprint=d["fingerprint"],
            tokenizer_fingerprint=d["tokenizer_fingerprint"],
            dimensions=int(d["dimensions"]),
            normalized=bool(d["normalized"]),
            pooling=d["pooling"],
            query_prefix=d["query_prefix"],
            passage_prefix=d["passage_prefix"],
            max_tokens=int(d["max_tokens"]),
        )
        if info.dimensions != self.expected_dimensions:
            raise ServiceUnavailable(
                f"embedding dimension {info.dimensions} != configured {self.expected_dimensions}",
                code="embedding_dimension_mismatch",
            )
        self._info, self._info_at = info, time.monotonic()
        return info

    def count_tokens(self, role: str, texts: Sequence[str]) -> list[int]:
        out: list[int] = []
        for i in range(0, len(texts), 256):
            out.extend(self._post("/v1/tokenize", {"role": role, "texts": list(texts[i : i + 256])})["token_counts"])
        return out

    def _embed(self, role: str, texts: Sequence[str]) -> EmbeddingBatch:
        if not texts:
            info = self.info()
            return EmbeddingBatch(vectors=(), token_counts=(), fingerprint=info.fingerprint, dimensions=info.dimensions)
        data = self._post("/v1/embeddings", {"role": role, "texts": list(texts)})
        vectors = data["vectors"]
        if len(vectors) != len(texts):
            raise TransientJobError("embedding count mismatch", code="embedding_invalid_response")
        dims = int(data["dimensions"])
        if dims != self.expected_dimensions:
            raise ServiceUnavailable("embedding dimension mismatch", code="embedding_dimension_mismatch")
        for row in vectors:
            if len(row) != dims or not all(math.isfinite(x) for x in row):
                raise TransientJobError("invalid embedding vector", code="embedding_invalid_response")
            norm = math.sqrt(sum(x * x for x in row))
            if data.get("normalized") and abs(norm - 1.0) > 1e-2:
                raise TransientJobError("embedding not normalized", code="embedding_invalid_response")
        info = self.info()
        if data["fingerprint"] != info.fingerprint:
            self._info = None
            raise ServiceUnavailable("embedding model changed during processing", code="embedding_profile_mismatch")
        return EmbeddingBatch(
            vectors=tuple(tuple(float(x) for x in v) for v in vectors),
            token_counts=tuple(int(n) for n in data["token_counts"]),
            fingerprint=data["fingerprint"],
            dimensions=dims,
        )

    def embed_queries(self, texts: Sequence[str]) -> EmbeddingBatch:
        return self._embed("query", texts)

    def embed_passages(self, texts: Sequence[str]) -> EmbeddingBatch:
        if len(texts) > self.batch_size:
            raise ValidationFailed(f"at most {self.batch_size} passages per batch")
        return self._embed("passage", texts)
