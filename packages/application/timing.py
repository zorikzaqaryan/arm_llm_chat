"""Per-request stage timings for chat runs.

A `RunTimer` is bound to the current context for the duration of one chat run; pipeline steps
record into it via `stage()` / `record_llm()` without plumbing. Outside a bound run both are no-ops.
Only durations, counts and model names are recorded, never content.
"""

from __future__ import annotations

import contextvars
import time
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any

from domain.models import GenerationResult

# Display order; stages not listed here sort after these.
STAGE_ORDER = (
    "prepare",
    "queue_wait",
    "query_rewrite",
    "embed_query",
    "vector_search",
    "lexical_search",
    "acl_check",
    "rerank",
    "context_expand",
    "prompt_pack",
    "llm_generate",
    "llm_repair",
    "persist",
)


@dataclass
class _Stage:
    ms: float = 0.0
    calls: int = 0


@dataclass
class RunTimer:
    started: float = field(default_factory=time.perf_counter)
    _stages: dict[str, _Stage] = field(default_factory=dict)
    _llm: list[dict[str, Any]] = field(default_factory=list)

    def add(self, name: str, ms: float) -> None:
        s = self._stages.setdefault(name, _Stage())
        s.ms += ms
        s.calls += 1

    @contextmanager
    def stage(self, name: str) -> Iterator[None]:
        t0 = time.perf_counter()
        try:
            yield
        finally:
            self.add(name, (time.perf_counter() - t0) * 1000)

    def record_llm(self, purpose: str, result: GenerationResult) -> None:
        tps = None
        if result.completion_tokens and result.eval_ms:
            tps = round(result.completion_tokens / (result.eval_ms / 1000), 1)
        self._llm.append(
            {
                "purpose": purpose,
                "model": result.model,
                "duration_ms": result.duration_ms,
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
                "load_ms": result.load_ms,
                "prompt_eval_ms": result.prompt_eval_ms,
                "eval_ms": result.eval_ms,
                "tokens_per_second": tps,
            }
        )

    def snapshot(self) -> dict[str, Any]:
        """JSON-ready summary persisted in chat_runs.details['timings']."""
        stages = sorted(self._stages.items(), key=lambda kv: _order(kv[0]))
        return {
            "total_ms": int((time.perf_counter() - self.started) * 1000),
            "stages": [{"stage": k, "ms": int(v.ms), "calls": v.calls} for k, v in stages],
            "llm_calls": list(self._llm),
        }


def _order(name: str) -> tuple[int, str]:
    return (STAGE_ORDER.index(name) if name in STAGE_ORDER else len(STAGE_ORDER), name)


_current: contextvars.ContextVar[RunTimer | None] = contextvars.ContextVar("run_timer", default=None)


@contextmanager
def bind(timer: RunTimer) -> Iterator[RunTimer]:
    token = _current.set(timer)
    try:
        yield timer
    finally:
        _current.reset(token)


@contextmanager
def stage(name: str) -> Iterator[None]:
    timer = _current.get()
    if timer is None:
        yield
        return
    with timer.stage(name):
        yield


def record_llm(purpose: str, result: GenerationResult) -> None:
    timer = _current.get()
    if timer is not None:
        timer.record_llm(purpose, result)


# ============================================================================ aggregation


def percentile(values: Sequence[float], p: float) -> int | None:
    vals = sorted(values)
    return int(vals[min(len(vals) - 1, int(p * len(vals)))]) if vals else None


def summarize(timings: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """p50/p95/max per stage across runs. `share` is the stage's fraction of summed run time."""
    totals = [float(t.get("total_ms", 0)) for t in timings]
    per_stage: dict[str, list[float]] = {}
    for t in timings:
        for s in t.get("stages", ()):
            per_stage.setdefault(str(s["stage"]), []).append(float(s["ms"]))
    grand = sum(totals) or 1.0

    def row(name: str, values: list[float]) -> dict[str, Any]:
        return {
            "stage": name,
            "n": len(values),
            "p50_ms": percentile(values, 0.5),
            "p95_ms": percentile(values, 0.95),
            "max_ms": int(max(values)) if values else None,
            "share": round(sum(values) / grand, 3),
        }

    return {
        "total": row("total", totals),
        "stages": [row(k, per_stage[k]) for k in sorted(per_stage, key=_order)],
    }
