"""Compare keyword-search and fusion settings on the live indexes with the FSM kit (no LLM calls).

    ./scripts/eval-qa.sh kit-fusion --out evaluation/results/local/bench/fusion.json

Columns: share of required passages found in the top 5 / 10 / 20, per suite, for each keyword variant and
RRF weight. `refs` is the PostgreSQL exact-reference branch: `all` (every number of three or more characters,
the production setting), `coded` (only references with a separator, such as 8/07 or ՀՕ-122-Ն, and quoted
phrases), `off`. Branches that match more chunks than the limit are ignored (ReferenceAndSparseIndex).
"""

from __future__ import annotations

import argparse
import json
import statistics
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from adapters.db.lexical import PostgresLexicalIndex
from adapters.logging_setup import configure_logging
from adapters.qdrant_lexical import ReferenceAndSparseIndex
from application.rag import rrf_fuse
from evaluation.kit import KitItem, is_hit, load_items
from evaluation.kit_evaluate import KitContext

DEPTH = 40
WEIGHTS = (0.3, 0.6, 1.0)
DATASETS = ("scenarios", "lookup")


def measure(ctx: KitContext, item: KitItem) -> dict[str, list[int]]:
    c = ctx.container()
    refs = {
        "all": PostgresLexicalIndex(c.engine, trigram_words=0, fts=False, min_ref_len=3),
        "coded": PostgresLexicalIndex(c.engine, trigram_words=0, fts=False, min_ref_len=3, numeric_refs=False),
    }
    dense = c.vectors.search(ctx.profile, ctx.scope, c.embedder.embed_queries([item.question]).vectors[0], DEPTH)
    keyword = {k: ReferenceAndSparseIndex(c.qdrant_lexical, r) for k, r in refs.items()} | {"off": c.qdrant_lexical}
    lists: dict[str, list[Any]] = {"dense": [h.chunk_id for h in dense]}
    for name, index in keyword.items():
        hits = index.search(ctx.scope, item.question, DEPTH)
        lists[f"keyword refs={name}"] = [h.chunk_id for h in hits]
        for w in WEIGHTS:
            fused = rrf_fuse({"d": dense, "l": hits}, k=c.settings.rrf_k, weights={"d": 1.0, "l": w})
            lists[f"hybrid refs={name} w={w}"] = [f.chunk_id for f in fused[:20]]
    ids = list({i for ranked in lists.values() for i in ranked[:20]})
    with c.uow() as uow:
        passages = {p.chunk_id: p for p in uow.chunks.load_authorized_passages(ctx.scope, ids)}
    expected = ctx.expected(item)
    hit = {
        (n, i): passages[i].document_id in docs and is_hit(quote, passages[i].text)
        for n, (quote, docs) in enumerate(expected)
        for i in passages
    }
    return {
        name: [next((r for r, i in enumerate(ranked[:20], 1) if hit.get((n, i))), 99) for n in range(len(expected))]
        for name, ranked in lists.items()
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--username", required=True)
    p.add_argument("--data", default="evaluation/datasets/fsm_kit_v1")
    p.add_argument("--out", required=True)
    args = p.parse_args(argv)
    configure_logging("WARNING")
    ctx = KitContext(args.username, None)
    report: dict[str, Any] = {}
    for suite in DATASETS:
        items = [i for i in load_items(Path(args.data) / f"{suite}.jsonl") if i.evidence]
        with ThreadPoolExecutor(max_workers=6) as pool:
            rows = list(pool.map(lambda i: measure(ctx, i), items))
        groups: dict[str, list[dict[str, list[int]]]] = defaultdict(list)
        for item, row in zip(items, rows, strict=True):
            groups["all"].append(row)
            groups[item.topic].append(row)
        report[suite] = {
            group: {
                name: {
                    f"@{k}": round(statistics.fmean(statistics.fmean(r <= k for r in x[name]) for x in members), 3)
                    for k in (5, 10, 20)
                }
                for name in members[0]
            }
            for group, members in groups.items()
        }
        print(f"== {suite} ({len(items)})")
        for name, m in report[suite]["all"].items():
            print(f"{name:32} {m['@5']:.3f} {m['@10']:.3f} {m['@20']:.3f}", flush=True)
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
