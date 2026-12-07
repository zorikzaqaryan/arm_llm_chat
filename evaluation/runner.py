"""Evaluation runner: retrieval variants (dense / lexical / hybrid) and optional real generation.

    docker compose run --rm -v "$PWD/evaluation:/eval" api python -m evaluation.runner \
        --dataset /eval/datasets/pilot_law_ho63n_v1.jsonl --username manager --out /eval/results/local/run.json \
        [--generate] [--split heldout]

Every report records: code version, model digests/revisions, embedding fingerprint, prompt hash,
chunker/processing fingerprints, dataset hash, hardware and settings. Results are measurements on
the given dataset only; they are not guarantees.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from adapters.logging_setup import configure_logging
from adapters.wiring import Container
from application.rag import rrf_fuse
from domain.errors import DomainError
from domain.models import AnswerStatus, SearchHit
from domain.ports import RagRequest
from domain.text import lexical_text
from evaluation.schema import EvalItem

K_VALUES = (5, 10, 20)


def _norm(s: str) -> str:
    return " ".join(lexical_text(s).split())


def load(path: Path, split: str | None) -> list[EvalItem]:
    items = [
        EvalItem.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    return [i for i in items if split is None or i.split == split]


def _principal(c: Container, username: str) -> Any:
    from api.cli import _principal as p

    return p(c, username)


def _is_support(text: str, item: EvalItem) -> bool:
    t = _norm(text)
    return any(_norm(e) in t for e in item.expected_evidence)


def _environment(c: Container, dataset: Path) -> dict[str, Any]:
    try:
        rev = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        rev = ""
    manifest_path = Path("/app/config/generated/model-manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    gen = manifest.get("generator", {})
    info = c.embedder.info()
    return {
        "timestamp": datetime.now(UTC).isoformat(timespec="seconds"),
        "code_version": rev or os.environ.get("ARMCHAT_CODE_VERSION", "uncommitted-working-tree"),
        "dataset": str(dataset.name),
        "dataset_sha256": hashlib.sha256(dataset.read_bytes()).hexdigest(),
        "embedding": {"model": info.model, "revision": info.revision, "fingerprint": info.fingerprint},
        "generator": {
            "model": c.settings.llm_model,
            "base": gen.get("base_model"),
            "digest": gen.get("model_digest"),
            "quantization": (gen.get("details") or {}).get("quantization_level"),
        },
        "prompt_sha256": c.prompts.sha256,
        "processing_fingerprint": c.processing.fingerprint,
        "settings": c.settings.safe_summary(),
        "hardware": {"machine": platform.machine(), "cpus": os.cpu_count(), "python": platform.python_version()},
    }


def evaluate_retrieval(c: Container, items: list[EvalItem], username: str) -> dict[str, Any]:
    principal = _principal(c, username)
    profile = c.profiles.active_for_query(principal.workspace_id)
    per_variant: dict[str, list[dict[str, Any]]] = {"dense": [], "lexical": [], "hybrid": []}
    sanity: list[str] = []
    latencies: dict[str, list[float]] = {"dense": [], "lexical": [], "hybrid": []}
    for item in items:
        if item.expect_abstention:
            continue
        with c.uow() as uow:
            kbs = [k.id for k in uow.kbs.list(principal.workspace_id, None) if k.title in item.knowledge_bases]
        scope = c.authz.resolve_scope(principal, kbs)
        t0 = time.monotonic()
        vec = c.embedder.embed_queries([item.question]).vectors[0]
        dense = c.vectors.search(profile, scope, vec, max(K_VALUES))
        t_dense = time.monotonic() - t0
        t0 = time.monotonic()
        lexical = c.lexical.search(scope, item.question, max(K_VALUES))
        t_lex = time.monotonic() - t0
        fused = rrf_fuse(
            {"dense": dense, "lexical": lexical},
            k=c.settings.rrf_k,
            weights={"dense": 1.0, "lexical": c.settings.rrf_lexical_weight},
        )
        hybrid = [SearchHit(f.chunk_id, i, f.rrf_score, "hybrid") for i, f in enumerate(fused, 1)]
        ids = {h.chunk_id for h in dense + lexical}
        with c.uow() as uow:
            passages = {p.chunk_id: p for p in uow.chunks.load_authorized_passages(scope, list(ids))}
            # Dataset sanity: does any indexed chunk contain the expected evidence at all?
            all_text = [
                p.text
                for p in uow.chunks.load_authorized_passages(
                    scope,
                    [
                        ch.id
                        for v in uow.documents.list(principal.workspace_id, scope.knowledge_base_ids, 0, 500)[0]
                        if v.current_version_id
                        for ch in uow.chunks.list_for_version(v.current_version_id)
                    ],
                )
            ]
        if not any(_is_support(t, item) for t in all_text):
            sanity.append(item.id)
        for variant, hits, lat in (
            ("dense", dense, t_dense),
            ("lexical", lexical, t_lex),
            ("hybrid", hybrid, t_dense + t_lex),
        ):
            ranks = [
                i
                for i, h in enumerate(hits[: max(K_VALUES)], 1)
                if h.chunk_id in passages and _is_support(passages[h.chunk_id].text, item)
            ]
            first = ranks[0] if ranks else None
            relevant = (
                len(
                    {
                        h.chunk_id
                        for h in hits
                        if h.chunk_id in passages and _is_support(passages[h.chunk_id].text, item)
                    }
                )
                or 1
            )
            dcg = sum(1 / math.log2(r + 1) for r in ranks if r <= 10)
            idcg = sum(1 / math.log2(r + 1) for r in range(1, min(relevant, 10) + 1))
            per_variant[variant].append(
                {
                    "id": item.id,
                    "first_relevant_rank": first,
                    **{f"recall@{k}": bool(first and first <= k) for k in K_VALUES},
                    "mrr": 1 / first if first else 0.0,
                    "ndcg@10": dcg / idcg if idcg else 0.0,
                }
            )
            latencies[variant].append(lat * 1000)
    summary = {}
    for variant, rows in per_variant.items():
        n = len(rows) or 1
        summary[variant] = {
            **{f"recall@{k}": round(sum(r[f"recall@{k}"] for r in rows) / n, 3) for k in K_VALUES},
            "mrr": round(sum(r["mrr"] for r in rows) / n, 3),
            "ndcg@10": round(sum(r["ndcg@10"] for r in rows) / n, 3),
            "p50_ms": round(statistics.median(latencies[variant]), 1) if latencies[variant] else None,
            "misses@20": [r["id"] for r in rows if not r["recall@20"]],
        }
    return {
        "n_answerable": len(per_variant["hybrid"]),
        "summary": summary,
        "items": per_variant,
        "dataset_items_without_indexed_evidence": sanity,
    }


def evaluate_generation(c: Container, items: list[EvalItem], username: str) -> dict[str, Any]:
    principal = _principal(c, username)
    profile = c.profiles.active_for_query(principal.workspace_id)
    rows = []
    for item in items:
        with c.uow() as uow:
            kbs = [k.id for k in uow.kbs.list(principal.workspace_id, None) if k.title in item.knowledge_bases]
        scope = c.authz.resolve_scope(principal, kbs)
        t0 = time.monotonic()
        try:
            answer = c.rag.answer(
                RagRequest(item.question, scope, profile, [], uuid.uuid4()), principal, lambda _s, _d: None
            )
        except DomainError as exc:  # infrastructure failure: recorded, never scored as an abstention
            row = {
                "id": item.id,
                "status": f"error:{exc.code}",
                "seconds": round(time.monotonic() - t0, 1),
                "status_correct": False,
                "error": exc.code,
            }
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
            continue
        seconds = time.monotonic() - t0
        text = " ".join(p.text for p in answer.paragraphs)
        abstained = answer.status is not AnswerStatus.ANSWERED
        row: dict[str, Any] = {
            "id": item.id,
            "status": answer.status.value,
            "seconds": round(seconds, 1),
            "status_correct": abstained == item.expect_abstention,
            "usage": answer.diagnostics.get("usage"),
            "degraded": list(answer.degraded),
        }
        if not item.expect_abstention:
            row["facts_present"] = (
                all(_norm(f) in _norm(text) for f in item.acceptable_facts) if not abstained else False
            )
            row["citation_supported"] = any(_is_support(e.text, item) for e in answer.evidence)
            row["cited_pages"] = sorted({p for e in answer.evidence for p in e.pages})
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    by_id = {i.id: i for i in items}
    errors = [r for r in rows if "error" in r]
    answerable = [r for r in rows if "error" not in r and not by_id[r["id"]].expect_abstention]
    unanswerable = [r for r in rows if "error" not in r and by_id[r["id"]].expect_abstention]
    return {
        "summary": {
            "status_accuracy": round(sum(r["status_correct"] for r in rows) / max(len(rows), 1), 3),
            "answer_fact_accuracy": round(sum(r["facts_present"] for r in answerable) / max(len(answerable), 1), 3),
            "supported_citation_rate": round(
                sum(r["citation_supported"] for r in answerable if r["status"] == "answered")
                / max(sum(1 for r in answerable if r["status"] == "answered"), 1),
                3,
            ),
            "false_abstention_rate": round(
                sum(r["status"] != "answered" for r in answerable) / max(len(answerable), 1), 3
            ),
            "correct_abstention_rate": round(
                sum(r["status_correct"] for r in unanswerable) / max(len(unanswerable), 1), 3
            ),
            "infrastructure_errors": [f"{r['id']}:{r['error']}" for r in errors],
            "p50_seconds": statistics.median([r["seconds"] for r in rows]) if rows else None,
            "max_seconds": max([r["seconds"] for r in rows]) if rows else None,
        },
        "items": rows,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--dataset", required=True)
    p.add_argument("--username", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--split", choices=["tuning", "heldout"])
    p.add_argument("--generate", action="store_true", help="also run real generation (slow on CPU)")
    p.add_argument("--limit", type=int, default=0)
    args = p.parse_args(argv)
    configure_logging("WARNING")
    c = Container()
    dataset = Path(args.dataset)
    items = load(dataset, args.split)
    if args.limit:
        items = items[: args.limit]
    report: dict[str, Any] = {
        "environment": _environment(c, dataset),
        "split": args.split or "all",
        "n_items": len(items),
        "retrieval": evaluate_retrieval(c, items, args.username),
    }
    if args.generate:
        report["generation"] = evaluate_generation(c, items, args.username)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "retrieval": report["retrieval"]["summary"],
                "dataset_items_without_indexed_evidence": report["retrieval"]["dataset_items_without_indexed_evidence"],
                **({"generation": report["generation"]["summary"]} if args.generate else {}),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
