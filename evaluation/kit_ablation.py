"""Compare search settings through the chat's own `retrieve` and prompt packing (no LLM calls).

    EVAL_LIVE_CODE=1 ./scripts/eval-qa.sh kit-ablation --out evaluation/results/local/step1/ablation.json

For each variant and suite: share of questions whose required evidence is all in the final prompt, and the mean
prompt size in generator tokens. Uses the tuning suites only; the `fresh_*` suites are for the final comparison.
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

from adapters.haystack_rag import HaystackRagEngine
from adapters.logging_setup import configure_logging
from application.rag import pack_evidence
from evaluation.kit import PROMPT_COVERAGE, KitItem, load_items
from evaluation.kit_evaluate import KitContext, prompt_coverage
from evaluation.kit_validate import load_quarantine, scored_items

SUITES = ("scenarios", "tune_lookup")
OFF: dict[str, Any] = {
    "query_terms": False,
    "named_precedents": False,
    "complete_document_max_chunks": 0,
    "rrf_lexical_weight": 0.6,
}
ON: dict[str, Any] = {
    "query_terms": True,
    "named_precedents": True,
    "complete_document_max_chunks": 8,
    "rrf_lexical_weight": 0.6,
}
VARIANTS: dict[str, dict[str, Any]] = {
    "off": OFF,
    "terms": OFF | {"query_terms": True},
    "named": OFF | {"named_precedents": True},
    "complete8": OFF | {"complete_document_max_chunks": 8},
    "on": ON,
    "on complete12": ON | {"complete_document_max_chunks": 12},
    "on w=0.8": ON | {"rrf_lexical_weight": 0.8},
    "on w=1.0": ON | {"rrf_lexical_weight": 1.0},
    "on k=20": ON | {"rrf_k": 20},
    "on k=10": ON | {"rrf_k": 10},
    "on 8/10": ON | {"evidence_target": 8, "evidence_max": 10},
    "on w=1.0 8/10": ON | {"rrf_lexical_weight": 1.0, "evidence_target": 8, "evidence_max": 10},
    "on w=1.0 10/12": ON | {"rrf_lexical_weight": 1.0, "evidence_target": 10, "evidence_max": 12},
}


class CachedEmbedder:
    """Query vectors are the same for every variant."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.cache: dict[tuple[str, ...], Any] = {}

    def embed_queries(self, texts: Sequence[str]) -> Any:
        key = tuple(texts)
        if key not in self.cache:
            self.cache[key] = self.inner.embed_queries(texts)
        return self.cache[key]

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--username", required=True)
    p.add_argument("--data", default="evaluation/datasets/fsm_kit_v1")
    p.add_argument("--out", required=True)
    p.add_argument("--only", help="comma-separated variant names")
    p.add_argument("--include-quarantine", action="store_true")
    p.add_argument("--language", choices=["hy", "all"], default="hy")
    args = p.parse_args(argv)
    configure_logging("ERROR")
    ctx = KitContext(args.username, None)
    c = ctx.container()
    embedder = CachedEmbedder(c.embedder)
    suites = {}
    for s in SUITES:
        path = Path(args.data) / f"{s}.jsonl"
        quarantined = set() if args.include_quarantine else set(load_quarantine(path))
        loaded = scored_items(
            load_items(path),
            language=args.language,
            quarantined={i: {} for i in quarantined},
            include_quarantine=args.include_quarantine,
            skip_continuation=s != "scenarios",
        )
        suites[s] = [i for i in loaded if i.evidence]
    names = args.only.split(",") if args.only else list(VARIANTS)
    report: dict[str, Any] = {}
    print(f"{'variant':18}" + "".join(f"{s:>14} {'tokens':>7}" for s in SUITES))
    for name in names:
        settings = replace(c.rag.settings, armenian_query=False, **VARIANTS[name])
        engine = HaystackRagEngine(
            uow=c.uow,
            embedder=embedder,
            vectors=c.vectors,
            lexical=c.lexical,
            reranker=c.reranker,
            model=c.chat_model,
            counter=c.generator_counter,
            prompts=c.prompts,
            settings=settings,
        )

        def measure(item: KitItem, engine: HaystackRagEngine = engine) -> tuple[bool, int]:
            found = engine.retrieve(item.question, ctx.scope, ctx.profile)
            kept, _, tokens, _ = pack_evidence(
                engine.counter,
                engine.prompts,
                item.question,
                found.evidence,
                [],
                available_input_tokens=engine.settings.available_input_tokens,
            )
            covered = prompt_coverage(c, ctx, item, [str(i) for e in kept for i in e.chunk_ids])
            return min(covered) >= PROMPT_COVERAGE, tokens

        line = f"{name:18}"
        report[name] = {}
        for suite, items in suites.items():
            with ThreadPoolExecutor(max_workers=4) as pool:
                rows = list(pool.map(measure, items))
            topics: dict[str, list[bool]] = defaultdict(list)
            for item, (ok, _) in zip(items, rows, strict=True):
                topics[item.topic].append(ok)
            share, tokens = statistics.fmean(ok for ok, _ in rows), statistics.fmean(t for _, t in rows)
            report[name][suite] = {
                "all_evidence_in_prompt": round(share, 3),
                "prompt_tokens": round(tokens),
                "by_topic": {t: round(statistics.fmean(v), 3) for t, v in topics.items()},
                "missed": [i.id for i, (ok, _) in zip(items, rows, strict=True) if not ok],
            }
            line += f"{share:14.3f} {tokens:7.0f}"
        print(line, flush=True)
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
