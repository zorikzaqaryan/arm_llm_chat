"""Deterministic TEST-ONLY fakes. Never wired into production configuration.

Tests that use these exercise real PostgreSQL/Qdrant/Redis adapters; only the model services
are replaced. Real-model tests are marked `model` and are opt-in.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Callable, Sequence
from typing import Any

from domain.models import (
    EmbeddingBatch,
    EmbeddingServiceInfo,
    GenerationOptions,
    GenerationResult,
    LLMMessage,
    ModelCapabilities,
)
from domain.text import words

FAKE_DIMS = 64


class FakeTokenizer:
    """Whitespace token counter: words + prefix(2) + special tokens(2)."""

    fingerprint = "fake-tokenizer-1"

    def __init__(self, max_tokens: int = 512) -> None:
        self._max = max_tokens

    @property
    def max_tokens(self) -> int:
        return self._max

    def count(self, role: str, texts: Sequence[str]) -> list[int]:
        return [len(t.split()) + 4 for t in texts]


class FakeEmbedder:
    """Hashing bag-of-words embeddings: similar wording -> similar vectors. Deterministic."""

    def __init__(self, dims: int = FAKE_DIMS, fingerprint: str = "emb-fake-0001") -> None:
        self.dims = dims
        self.fp = fingerprint
        self.tok = FakeTokenizer()
        self.calls: list[tuple[str, int]] = []

    def info(self) -> EmbeddingServiceInfo:
        return EmbeddingServiceInfo(
            model="fake/hash-embedder",
            revision="0",
            fingerprint=self.fp,
            tokenizer_fingerprint=self.tok.fingerprint,
            dimensions=self.dims,
            normalized=True,
            pooling="mean",
            query_prefix="query: ",
            passage_prefix="passage: ",
            max_tokens=512,
        )

    def _vec(self, text: str) -> tuple[float, ...]:
        v = [0.0] * self.dims
        for w in words(text):
            for gram in {w, w[:5]}:
                h = int(hashlib.sha256(gram.encode()).hexdigest(), 16)
                v[h % self.dims] += 1.0 if (h >> 8) % 2 else -1.0
        norm = math.sqrt(sum(x * x for x in v)) or 1.0
        return tuple(x / norm for x in v)

    def _batch(self, role: str, texts: Sequence[str]) -> EmbeddingBatch:
        self.calls.append((role, len(texts)))
        return EmbeddingBatch(
            tuple(self._vec(t) for t in texts), tuple(self.tok.count(role, texts)), self.fp, self.dims
        )

    def embed_queries(self, texts: Sequence[str]) -> EmbeddingBatch:
        return self._batch("query", texts)

    def embed_passages(self, texts: Sequence[str]) -> EmbeddingBatch:
        return self._batch("passage", texts)

    def count_tokens(self, role: str, texts: Sequence[str]) -> list[int]:
        return self.tok.count(role, texts)


class FakeCounter:
    fingerprint = "fake-gen-counter"

    def count_messages(self, messages: Sequence[LLMMessage]) -> int:
        return sum(len(m.content.split()) + 4 for m in messages) + 3

    def count_text(self, text: str) -> int:
        return len(text.split())


_SOURCE = re.compile(r'<source id="(S\d+)"[^>]*>\n(.*?)\n</source>', re.DOTALL)


class ScriptedChatModel:
    """Fake generator. Default behaviour: answer with the first sentence of S1, citing S1.

    `script` may override the raw output per call; `on_generate` runs a side effect (e.g. revoke
    access mid-request). Every prompt is recorded so tests can assert what reached the model.
    """

    def __init__(self, script: list[str] | None = None, on_generate: Callable[[], None] | None = None) -> None:
        self.script = list(script or [])
        self.on_generate = on_generate
        self.prompts: list[list[LLMMessage]] = []

    def capabilities(self) -> ModelCapabilities:
        return ModelCapabilities(
            model="fake", structured_output=True, thinking_control=False, context_override=True, context_length=8192
        )

    def generate(self, messages: Sequence[LLMMessage], options: GenerationOptions) -> GenerationResult:
        self.prompts.append(list(messages))
        if self.on_generate is not None:
            self.on_generate()
        if self.script:
            text = self.script.pop(0)
        else:
            sources = _SOURCE.findall(messages[-1].content)
            if not sources:
                text = json.dumps({"status": "insufficient_evidence", "paragraphs": [], "limitations": []})
            else:
                marker, body = sources[0]
                first = body.strip().split("\n")[0][:300]
                text = json.dumps(
                    {"status": "answered", "paragraphs": [{"text": first, "source_ids": [marker]}], "limitations": []},
                    ensure_ascii=False,
                )
        return GenerationResult(
            text=text, model="fake", prompt_tokens=None, completion_tokens=None, finish_reason="stop", duration_ms=1
        )

    def all_prompt_text(self) -> str:
        return "\n".join(m.content for p in self.prompts for m in p)


class RecordingQueue:
    def __init__(self) -> None:
        self.published: list[Any] = []

    def publish(self, job_id: Any, job_type: Any) -> None:
        self.published.append((job_id, job_type))


class AllowAllLimiter:
    def hit(self, key: str, *, limit: int, window_seconds: int) -> bool:
        return True


class LocalConcurrency:
    def acquire(self, holder: str, *, user_key: str, timeout_seconds: float) -> str | None:
        return holder

    def release(self, token: str, *, user_key: str) -> None:
        return None
