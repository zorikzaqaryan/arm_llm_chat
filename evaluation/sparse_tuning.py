"""Compare SparseEncoder configurations on a generated Q&A dataset (retrieval only, no LLM calls).

Each document-side configuration gets its own keyword collection (named by the encoder fingerprint), filled
from the current PostgreSQL chunks; configurations that differ only on the query side share it. Reports R@k
for sparse alone, sparse + exact references, and the production hybrid (dense + that lexical branch at
weight 0.3). Collections other than the production one are deleted at the end unless --keep.

    ./scripts/eval-qa.sh tune-sparse --dataset evaluation/datasets/generated/qa_fsm_laws_v1.jsonl \
        --out evaluation/results/local/sparse_tuning.json \
        --config '{}' --config '{"prefix_lens": [5, 7]}' --config '{"prefix_weight": 1.0}'
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from uuid import UUID

from adapters.db.lexical import PostgresLexicalIndex
from adapters.logging_setup import configure_logging
from adapters.qdrant_lexical import QdrantLexicalIndex, ReferenceAndSparseIndex, fill_from_postgres
from application.sparse import SparseEncoder
from evaluation.qa_common import contains, first_rank
from evaluation.qa_evaluate import Context
from evaluation.retrieval_sweep import DEPTH, _summary, weighted_rrf
from evaluation.runner import load
from evaluation.schema import EvalItem

_BRANCH_KEYS = ("ref_weight", "numeric_refs")  # reference-branch options; the rest are SparseEncoder fields


def _encoder(config: dict[str, Any]) -> SparseEncoder:
    fields = {k: v for k, v in config.items() if k not in _BRANCH_KEYS}
    if "prefix_lens" in fields:
        fields["prefix_lens"] = tuple(fields["prefix_lens"])
    return SparseEncoder(**fields)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dataset", required=True)
    p.add_argument("--username", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--config", action="append", default=[], help="SparseEncoder fields as JSON (repeatable)")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--concurrency", type=int, default=3)
    p.add_argument("--keep", action="store_true", help="keep the temporary collections")
    args = p.parse_args(argv)
    configure_logging("WARNING")

    ctx = Context(args.username, None)
    c = ctx.container()
    s = c.settings
    key = s.qdrant_api_key.get_secret_value() if s.qdrant_api_key else None
    configs = [json.loads(x) for x in args.config] or [{}]
    stores: dict[str, QdrantLexicalIndex] = {}
    branch: dict[str, dict[str, Any]] = {}
    with c.uow() as uow:
        workspaces = uow.workspaces.list_all()
    for cfg in configs:
        store = QdrantLexicalIndex(s.qdrant_url, _encoder(cfg), api_key=key, timeout=s.qdrant_timeout_seconds)
        if store.collection not in {x.collection for x in stores.values()}:
            if not store.client.collection_exists(store.collection):
                for ws in workspaces:
                    fill_from_postgres(store, c.engine, ws.id)
        stores[json.dumps(cfg, sort_keys=True)] = store
        branch[json.dumps(cfg, sort_keys=True)] = {k: cfg[k] for k in _BRANCH_KEYS if k in cfg}

    items = [i for i in load(Path(args.dataset), None) if not i.expect_abstention]
    if args.limit:
        items = items[: args.limit]

    def run(item: EvalItem) -> dict[str, Any]:
        cc = ctx.container()
        kb_ids = [ctx.kb_ids[t] for t in item.knowledge_bases if t in ctx.kb_ids]
        scope = cc.authz.resolve_scope(ctx.principal, kb_ids)
        dense = cc.vectors.search(ctx.profile, scope, cc.embedder.embed_queries([item.question]).vectors[0], DEPTH)
        variants: dict[str, list[UUID]] = {}
        for name, store in stores.items():
            opts = branch[name]
            references = PostgresLexicalIndex(
                cc.engine, trigram_words=0, fts=False, min_ref_len=3, numeric_refs=opts.get("numeric_refs", True)
            )
            combined = ReferenceAndSparseIndex(store, references, reference_weight=opts.get("ref_weight", 2.0))
            sparse = store.search(scope, item.question, DEPTH)
            both = combined.search(scope, item.question, DEPTH)
            variants[f"{name} sparse"] = [h.chunk_id for h in sparse]
            variants[f"{name} sparse+refs"] = [h.chunk_id for h in both]
            variants[f"{name} hybrid_w0.3"] = weighted_rrf({"d": (1.0, dense), "l": (0.3, both)})
        ids = list({cid for ranked in variants.values() for cid in ranked[:20]})
        with cc.uow() as uow:
            texts = {p.chunk_id: p.text for p in uow.chunks.load_authorized_passages(scope, ids)}
        sources = set(item.source_chunk_ids)

        def is_evidence(cid: UUID) -> bool:
            t = texts.get(cid)
            return t is not None and (str(cid) in sources or any(contains(t, e) for e in item.expected_evidence))

        return {
            "id": item.id,
            "language": item.language,
            "ranks": {n: first_rank(r[:20], is_evidence) for n, r in variants.items()},
        }

    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        rows = list(pool.map(run, items))
    report = {
        "dataset": args.dataset,
        "collections": {n: st.collection for n, st in stores.items()},
        "all": _summary(rows),
        "hy": _summary([r for r in rows if r["language"] == "hy"]),
        "en": _summary([r for r in rows if r["language"] == "en"]),
        "items": rows,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if not args.keep:
        production = c.qdrant_lexical.collection
        for st in {x.collection: x for x in stores.values()}.values():
            if st.collection != production:
                st.client.delete_collection(st.collection)
    for lang in ("all", "hy", "en"):
        print(f"== {lang}")
        for name, m in report[lang].items():
            print(f"{name:60s} n={m['n']} R@1={m['R@1']} R@10={m['R@10']} R@20={m['R@20']} MRR={m['MRR']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
