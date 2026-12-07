"""Shared pieces of the Q&A accuracy harness (qa_generate / qa_evaluate).

The evaluator LLM (question author and answer judge) is a separate OpenAI-compatible model, by default
on OpenRouter. It never replaces the application's generator: answers are always produced by the
configured RAG engine exactly as in production.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import statistics
import threading
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import httpx

from domain.records import ChunkRecord
from domain.text import lexical_text

DEFAULT_EVAL_MODEL = "anthropic/claude-haiku-5.5"
OPENROUTER_BASE_URL = "https://openrouter.ai/api"

# --------------------------------------------------------------------------- text matching

_DIGIT_SEPARATOR = re.compile(r"(?<=\d)[\s,.\u00a0\u202f'](?=\d)")


def norm(text: str) -> str:
    """Lexical normalization used for every containment check (case, ligatures, whitespace)."""
    return " ".join(lexical_text(text).split())


def norm_numbers(text: str) -> str:
    """`norm` plus digit-group separators removed, so "3 000 000", "3,000,000" and "3000000" compare equal."""
    return _DIGIT_SEPARATOR.sub("", norm(text))


def contains(haystack: str, needle: str) -> bool:
    n = norm_numbers(needle)
    return bool(n) and n in norm_numbers(haystack)


def has_digit(text: str) -> bool:
    return any(ch.isdigit() for ch in text)


_NUMBER = re.compile(r"\d+")


def numbers(text: str) -> set[str]:
    return set(_NUMBER.findall(norm_numbers(text)))


def numeric_facts_present(facts: Sequence[str], answer_text: str) -> bool | None:
    """Language-independent check: every number in the key facts appears in the answer. None if no numbers."""
    wanted = set().union(*(numbers(f) for f in facts)) if facts else set()
    if not wanted:
        return None
    return wanted <= numbers(answer_text)


# --------------------------------------------------------------------------- dataset helpers


def slug(text: str, limit: int = 40) -> str:
    base = re.sub(r"\.(pdf|docx)$", "", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"[^0-9A-Za-z\u0531-\u0587]+", "-", base).strip("-").lower()
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:6]
    return f"{cleaned[:limit].rstrip('-')}-{digest}"


def split_for(item_id: str, heldout_fraction: float) -> str:
    bucket = int(hashlib.sha256(item_id.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF
    return "heldout" if bucket < heldout_fraction else "tuning"


def pick_chunks(chunks: Sequence[ChunkRecord], n: int, *, min_tokens: int) -> list[ChunkRecord]:
    """Deterministically pick up to ``n`` substantive chunks spread evenly across the document.

    Very short documents fall back to their longest chunk so every document gets at least one item.
    """
    if n <= 0 or not chunks:
        return []
    candidates = [c for c in chunks if c.token_count >= min_tokens]
    if not candidates:
        return [max(chunks, key=lambda c: c.token_count)]
    if len(candidates) <= n:
        return list(candidates)
    step = len(candidates) / n
    return [candidates[int(step * i + step / 2)] for i in range(n)]


# --------------------------------------------------------------------------- metrics


def first_rank[T](items: Sequence[T], predicate: Callable[[T], bool]) -> int | None:
    for i, item in enumerate(items, start=1):
        if predicate(item):
            return i
    return None


def recall_at(ranks: Sequence[int | None], k: int) -> float:
    return round(sum(1 for r in ranks if r is not None and r <= k) / max(len(ranks), 1), 3)


def mrr(ranks: Sequence[int | None]) -> float:
    return round(sum(1 / r for r in ranks if r) / max(len(ranks), 1), 3)


def percentile(values: Sequence[float], q: float) -> float | None:
    if not values:
        return None
    if len(values) == 1:
        return round(values[0], 2)
    return round(statistics.quantiles(values, n=100, method="inclusive")[int(q) - 1], 2)


def rate(rows: Iterable[Mapping[str, Any]], key: str) -> float | None:
    """Share of rows where ``key`` is True, ignoring rows where it is None/missing."""
    values = [r[key] for r in rows if r.get(key) is not None]
    return round(sum(bool(v) for v in values) / len(values), 3) if values else None


# --------------------------------------------------------------------------- evaluator LLM


@dataclass
class UsageMeter:
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    failures: int = 0
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def add(self, prompt: int | None, completion: int | None) -> None:
        with self._lock:
            self.calls += 1
            self.prompt_tokens += prompt or 0
            self.completion_tokens += completion or 0

    def fail(self) -> None:
        with self._lock:
            self.failures += 1

    def as_dict(self) -> dict[str, int]:
        return {
            "calls": self.calls,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "failures": self.failures,
        }


class EvalLLMError(RuntimeError):
    pass


class EvalLLM:
    """JSON-schema calls to the evaluator model with bounded retries (rate limits, flaky providers).

    A direct client rather than the application's adapter: `temperature` is omitted (several current
    models reject it when OpenRouter must honour every parameter) and provider error messages are kept.
    """

    def __init__(
        self,
        model: str,
        *,
        api_key: str,
        base_url: str = OPENROUTER_BASE_URL,
        timeout_seconds: float = 120,
        extra_body: Mapping[str, Any] | None = None,
        attempts: int = 4,
    ) -> None:
        self.model = model
        self.attempts = attempts
        self.usage = UsageMeter()
        self.extra_body = dict(extra_body or {})
        self._http = httpx.Client(
            base_url=base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=httpx.Timeout(timeout_seconds, connect=10.0),
        )

    def json_call(self, system: str, user: str, schema: Mapping[str, Any], *, max_tokens: int = 1500) -> dict[str, Any]:
        body = {
            **self.extra_body,
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_tokens": max_tokens,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "result", "schema": dict(schema), "strict": True},
            },
        }
        last = "no attempt"
        for attempt in range(self.attempts):
            if attempt:
                time.sleep(min(2**attempt, 20))
            try:
                resp = self._http.post("/v1/chat/completions", json=body)
            except httpx.HTTPError as exc:
                last = type(exc).__name__
                continue
            if resp.status_code >= 400:
                last = f"http_{resp.status_code}: {_error_message(resp)}"
                if resp.status_code in (400, 401, 402, 403, 404):
                    break  # configuration problem: retrying cannot help
                continue
            data = resp.json()
            usage = data.get("usage") or {}
            self.usage.add(usage.get("prompt_tokens"), usage.get("completion_tokens"))
            content = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
            try:
                parsed = json.loads(_strip_fence(str(content)))
            except ValueError:
                last = "invalid_json"
                continue
            if isinstance(parsed, dict):
                return parsed
            last = "not_an_object"
        self.usage.fail()
        raise EvalLLMError(f"{self.model}: {last}")


def _error_message(resp: httpx.Response) -> str:
    try:
        return str(resp.json().get("error", {}).get("message", ""))[:200]
    except ValueError:
        return resp.text[:200]


def _strip_fence(text: str) -> str:
    return re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())


def evaluator_api_key(settings: Any) -> str:
    key = os.environ.get("EVAL_LLM_API_KEY") or os.environ.get("OPENROUTER_API_KEY")
    if not key and getattr(settings, "llm_api_key", None) is not None:
        key = settings.llm_api_key.get_secret_value()
    if not key:
        raise SystemExit("no evaluator API key: set OPENROUTER_API_KEY (or EVAL_LLM_API_KEY) in .env")
    return key


def make_eval_llm(settings: Any, model: str | None, env_var: str) -> EvalLLM:
    chosen = model or os.environ.get(env_var) or os.environ.get("EVAL_MODEL") or DEFAULT_EVAL_MODEL
    return EvalLLM(
        chosen,
        api_key=evaluator_api_key(settings),
        base_url=os.environ.get("EVAL_LLM_BASE_URL", OPENROUTER_BASE_URL),
        extra_body={"provider": {"require_parameters": True}},
    )
