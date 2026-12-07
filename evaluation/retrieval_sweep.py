"""Retrieval-only comparison of fusion strategies on a generated Q&A dataset (no LLM calls).

For each answerable item it runs dense search and both keyword indexes (PostgreSQL FTS, and Qdrant sparse
with and without the PostgreSQL exact-reference branch; pg_trgm only with --with-trigram) once, then scores
lexical-only and fusion variants by the rank of the first chunk containing the expected evidence. The Qdrant
variants need the keyword collection filled (`python -m api.cli rebuild-lexical`).
For Armenian items that have an English twin (`<base>-hy` / `<base>-en`, as written by qa_generate), the
English question is used as a stand-in for a machine translation of the query.

    ./scripts/eval-qa.sh sweep --dataset evaluation/datasets/generated/qa_fsm_laws_v1.jsonl \
        --out evaluation/results/local/retrieval_sweep.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from uuid import UUID

from adapters.db.lexical import PostgresLexicalIndex
from adapters.logging_setup import configure_logging
from adapters.qdrant_lexical import ReferenceAndSparseIndex
from domain.models import SearchHit
from evaluation.qa_common import contains, first_rank, mrr, percentile, recall_at
from evaluation.qa_evaluate import Context
from evaluation.runner import load
from evaluation.schema import EvalItem

DEPTH = 40
K = (1, 5, 10, 20)


def weighted_rrf(branches: Mapping[str, tuple[float, Sequence[SearchHit]]], k: int = 60) -> list[UUID]:
    scores: dict[UUID, float] = defaultdict(float)
    for weight, hits in branches.values():
        seen: set[UUID] = set()
        for rank, hit in enumerate(hits, start=1):
            if hit.chunk_id not in seen:
                seen.add(hit.chunk_id)
                scores[hit.chunk_id] += weight / (k + rank)
    return [cid for cid, _ in sorted(scores.items(), key=lambda kv: (-kv[1], str(kv[0])))]


def interleave(*lists: Sequence[SearchHit]) -> list[SearchHit]:
    out: list[SearchHit] = []
    seen: set[UUID] = set()
    for i in range(max((len(x) for x in lists), default=0)):
        for hits in lists:
            if i < len(hits) and hits[i].chunk_id not in seen:
                seen.add(hits[i].chunk_id)
                out.append(hits[i])
    return out


def _timed(fn: Callable[[], list[SearchHit]]) -> tuple[list[SearchHit], float]:
    t0 = time.perf_counter()
    hits = fn()
    return hits, (time.perf_counter() - t0) * 1000


def sweep_item(ctx: Context, item: EvalItem, twin: str | None, with_trigram: bool) -> dict[str, Any]:
    c = ctx.container()
    no_trigram = PostgresLexicalIndex(c.engine, trigram_words=0)
    references = PostgresLexicalIndex(c.engine, trigram_words=0, fts=False, min_ref_len=3)
    sparse_refs = ReferenceAndSparseIndex(c.qdrant_lexical, references)
    kb_ids = [ctx.kb_ids[t] for t in item.knowledge_bases if t in ctx.kb_ids]
    scope = c.authz.resolve_scope(ctx.principal, kb_ids)
    queries = [item.question] + ([twin] if twin else [])
    vectors = c.embedder.embed_queries(queries).vectors
    dense = [c.vectors.search(ctx.profile, scope, v, DEPTH) for v in vectors]
    lex_fts, ms_fts = _timed(lambda: no_trigram.search(scope, item.question, DEPTH))
    sparse, ms_sparse = _timed(lambda: c.qdrant_lexical.search(scope, item.question, DEPTH))
    _refs, ms_refs = _timed(lambda: references.search(scope, item.question, DEPTH))
    lex_sr, ms_sr = _timed(lambda: sparse_refs.search(scope, item.question, DEPTH))

    variants: dict[str, list[UUID]] = {
        "dense": [h.chunk_id for h in dense[0]],
        "lexical_pg_fts": [h.chunk_id for h in lex_fts],
        "lexical_qdrant_sparse": [h.chunk_id for h in sparse],
        "lexical_qdrant_sparse+refs": [h.chunk_id for h in lex_sr],
        "hybrid_no_trigram": weighted_rrf({"d": (1.0, dense[0]), "l": (1.0, lex_fts)}),
        "hybrid_no_trigram_w0.3": weighted_rrf({"d": (1.0, dense[0]), "l": (0.3, lex_fts)}),
        "hybrid_qdrant_sparse_w0.3": weighted_rrf({"d": (1.0, dense[0]), "l": (0.3, sparse)}),
        "hybrid_qdrant_sparse+refs_w0.3": weighted_rrf({"d": (1.0, dense[0]), "l": (0.3, lex_sr)}),
    }
    latency = {"pg_fts": ms_fts, "qdrant_sparse": ms_sparse, "pg_refs": ms_refs, "qdrant_sparse+refs": ms_sr}
    if with_trigram:
        lex_full, latency["pg_fts_trigram"] = _timed(
            lambda: PostgresLexicalIndex(c.engine, trigram_words=6).search(scope, item.question, DEPTH)
        )
        variants["hybrid_w1.0_trigram (pre-2026-12-06 default)"] = weighted_rrf(
            {"d": (1.0, dense[0]), "l": (1.0, lex_full)}
        )
        variants["hybrid_lexical_w0.3"] = weighted_rrf({"d": (1.0, dense[0]), "l": (0.3, lex_full)})
    if twin:
        both_dense = interleave(dense[0], dense[1])
        variants["dense+en"] = [h.chunk_id for h in both_dense]
        variants["dense+en_lexical_en_w0.3"] = weighted_rrf(
            {"d": (1.0, both_dense), "l": (0.3, no_trigram.search(scope, twin, DEPTH))}
        )
        variants["dense+en_sparse+refs_en_w0.3"] = weighted_rrf(
            {"d": (1.0, both_dense), "l": (0.3, sparse_refs.search(scope, twin, DEPTH))}
        )
    ids = list({cid for ranked in variants.values() for cid in ranked[:20]})
    with c.uow() as uow:
        texts = {p.chunk_id: p.text for p in uow.chunks.load_authorized_passages(scope, ids)}
    sources = set(item.source_chunk_ids)

    def is_evidence(cid: UUID) -> bool:
        text = texts.get(cid)
        return text is not None and (str(cid) in sources or any(contains(text, e) for e in item.expected_evidence))

    return {
        "id": item.id,
        "language": item.language,
        "has_twin": twin is not None,
        "ranks": {name: first_rank(ranked[:20], is_evidence) for name, ranked in variants.items()},
        "lexical_ms": {name: round(ms, 1) for name, ms in latency.items()},
    }


def _summary(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    names = sorted({n for r in rows for n in r["ranks"]})
    out: dict[str, Any] = {}
    for name in names:
        ranks = [r["ranks"][name] for r in rows if name in r["ranks"]]
        out[name] = {"n": len(ranks), **{f"R@{k}": recall_at(ranks, k) for k in K}, "MRR": mrr(ranks)}
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dataset", required=True)
    p.add_argument("--username", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--concurrency", type=int, default=3)
    p.add_argument("--with-trigram", action="store_true", help="add the pg_trgm variants (~2.5 s per item)")
    args = p.parse_args(argv)
    configure_logging("WARNING")

    all_items = load(Path(args.dataset), None)
    by_id = {i.id: i for i in all_items}
    items = [i for i in all_items if not i.expect_abstention]
    if args.limit:
        items = items[: args.limit]
    ctx = Context(args.username, None)

    def twin_of(item: EvalItem) -> str | None:
        if item.language != "hy" or not item.id.endswith("-hy"):
            return None
        twin = by_id.get(item.id[:-3] + "-en")
        return twin.question if twin else None

    def safe(item: EvalItem) -> dict[str, Any]:
        try:
            return sweep_item(ctx, item, twin_of(item), args.with_trigram)
        except Exception as exc:  # noqa: BLE001 - e.g. statement timeout under load; recorded, not fatal
            return {"id": item.id, "language": item.language, "error": type(exc).__name__}

    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        results = list(pool.map(safe, items))
    rows = [r for r in results if "error" not in r]
    errors = [r for r in results if "error" in r]
    print(f"swept {len(rows)} items, {len(errors)} errors", file=sys.stderr)

    report = {
        "dataset": args.dataset,
        "errors": errors,
        "all": _summary(rows),
        "hy": _summary([r for r in rows if r["language"] == "hy"]),
        "en": _summary([r for r in rows if r["language"] == "en"]),
        "lexical_latency_ms": {
            name: {
                "p50": statistics.median(r["lexical_ms"][name] for r in rows),
                "p95": percentile([r["lexical_ms"][name] for r in rows], 95),
            }
            for name in (rows[0]["lexical_ms"] if rows else {})
        },
        "items": rows,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "items"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
