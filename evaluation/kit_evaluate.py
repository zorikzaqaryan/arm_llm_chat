"""Evaluate the document chat on the FSM kit (see evaluation.kit) in one of three modes.

  retrieval  search only, no LLM calls: is the decisive passage found, and does it reach the prompt?
  oracle     the generator gets the reference passages instead of search results (isolates the generator)
  e2e        the production RAG engine, exactly as in chat, over every active knowledge base

Generated answers are graded by an independent judge model that never sees which model answered, with the
kit's own grading rules (kit_judge.txt). Points: full 1, partial 0.5, wrong 0, and 0 for any critical error
(a wrong amount, deadline, party, outcome or entitlement).

    ./scripts/eval-qa.sh kit --dataset evaluation/datasets/fsm_kit_v1/scenarios.jsonl --mode e2e \
        --generator-model qwen/qwen3.5-35b-a3b --out evaluation/results/local/bench/x.json [--resume]
    ./scripts/eval-qa.sh kit ... --rejudge evaluation/results/local/bench/x.rows.jsonl --judge-model <other>

Writes <out>.json (no document text) and <out>.rows.jsonl (with cited excerpts; used by --resume, --rejudge).
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import threading
import time
import uuid
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path, PurePosixPath
from typing import Any
from uuid import UUID

from sqlalchemy import text as sql

from adapters.corpus import import_title
from adapters.haystack_rag import _run_pipeline
from adapters.logging_setup import configure_logging
from adapters.settings import get_settings
from adapters.wiring import Container
from application.rag import CLARIFY_TEXT, INVALID_OUTPUT_TEXT, NO_EVIDENCE_TEXT, rrf_fuse
from domain.errors import DomainError
from domain.models import Answer, AnswerStatus, Evidence
from domain.ports import RagRequest
from domain.text import armenian_ratio
from evaluation.kit import PROMPT_COVERAGE, KitItem, coverage, is_hit, load_items
from evaluation.kit_manifest import KIT_DIR, load_corpus_snapshot, preflight
from evaluation.kit_validate import load_quarantine, scored_items
from evaluation.qa_common import DEFAULT_EVAL_MODEL, EvalLLM, EvalLLMError, make_eval_llm, percentile, rate
from evaluation.qa_evaluate import Context, _cost, _prices
from evaluation.runner import _environment

DEPTH = 20
KS = (1, 3, 5, 10, 20)
VARIANTS = ("dense", "lexical", "hybrid")
POINTS = {"full": 1.0, "partial": 0.5, "wrong": 0.0}
CANNED = {NO_EVIDENCE_TEXT, INVALID_OUTPUT_TEXT, CLARIFY_TEXT}

JUDGE_ADDENDUM = """

Additional rules for this system:
- The assistant must answer in modern Eastern Armenian, also when the question is in Russian or Latin script.
- candidate.citations are verbatim excerpts from the same archive. Claims they support are not unsupported,
  even when the reference evidence does not contain them. An equivalent passage in another document is valid.
- candidate.status "insufficient_evidence" means the assistant declined; "needs_clarification" means it asked.
- Also return "language": good (fluent, correct Eastern Armenian), acceptable (understandable, with errors or
  untranslated terms) or poor (hard to understand, or not Armenian)."""
JUDGE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "id": {"type": "string"},
        "reason": {"type": "string"},
        "verdict": {"type": "string", "enum": list(POINTS)},
        "critical": {"type": "boolean"},
        "unsupported": {"type": "boolean"},
        "citation": {"type": "string", "enum": ["valid", "missing", "invalid", "unknown", "not_required"]},
        "review": {"type": "boolean"},
        "language": {"type": "string", "enum": ["good", "acceptable", "poor"]},
    },
    "additionalProperties": False,
}
JUDGE_SCHEMA["required"] = list(JUDGE_SCHEMA["properties"])


class KitContext(Context):
    """Adds the active knowledge bases and the file-hash -> indexed document mapping."""

    def __init__(self, username: str, judge: EvalLLM | None) -> None:
        super().__init__(username, judge)
        c = self.container()
        self.scope = c.authz.resolve_scope(self.principal, None)
        self.judge_system = (Path(__file__).parent / "kit_judge.txt").read_text(encoding="utf-8") + JUDGE_ADDENDUM
        with c.engine.connect() as conn:
            rows = conn.execute(
                sql(
                    "SELECT v.checksum_sha256, COALESCE(v.duplicate_of_document_id, v.document_id) AS document_id "
                    "FROM document_versions v JOIN documents d ON d.id = v.document_id "
                    "WHERE d.workspace_id = :ws AND d.deleted_at IS NULL"
                ),
                {"ws": self.principal.workspace_id},
            ).all()
        self.documents: dict[str, set[UUID]] = defaultdict(set)
        for r in rows:
            self.documents[r.checksum_sha256].add(r.document_id)

    def expected(self, item: KitItem) -> list[tuple[str, set[UUID]]]:
        """(quote, acceptable document ids) for each required piece of evidence."""
        return [(e.quote, set().union(*(self.documents.get(h, set()) for h in e.file_sha256))) for e in item.evidence]


# =========================================================================== retrieval


def measure_retrieval(c: Container, ctx: KitContext, item: KitItem) -> dict[str, Any]:
    vec = c.embedder.embed_queries([item.question]).vectors[0]
    dense = c.vectors.search(ctx.profile, ctx.scope, vec, DEPTH)
    lexical = c.lexical.search(ctx.scope, item.question, DEPTH)
    weights = {"dense": 1.0, "lexical": c.settings.rrf_lexical_weight}
    hybrid = rrf_fuse({"dense": dense, "lexical": lexical}, k=c.settings.rrf_k, weights=weights)[:DEPTH]
    lists = {"dense": dense, "lexical": lexical, "hybrid": hybrid}
    ids = list({h.chunk_id for hits in lists.values() for h in hits})
    with c.uow() as uow:
        passages = {p.chunk_id: p for p in uow.chunks.load_authorized_passages(ctx.scope, ids)}
    out: dict[str, Any] = {}
    for name, hits in lists.items():
        ranked = [passages[h.chunk_id] for h in hits if h.chunk_id in passages]
        doc_ranks, quote_ranks = [], []
        for quote, docs in ctx.expected(item):
            doc_ranks.append(next((i for i, p in enumerate(ranked, 1) if p.document_id in docs), None))
            quote_ranks.append(
                next((i for i, p in enumerate(ranked, 1) if p.document_id in docs and is_hit(quote, p.text)), None)
            )
        out[name] = {"document_ranks": doc_ranks, "evidence_ranks": quote_ranks}
    return out


def prompt_coverage(c: Container, ctx: KitContext, item: KitItem, chunk_ids: Sequence[str]) -> list[float]:
    """For each required piece of evidence: the share of its text that the generator actually received."""
    with c.uow() as uow:
        passages = uow.chunks.load_authorized_passages(ctx.scope, [UUID(i) for i in chunk_ids])
    return [
        round(coverage(quote, [p.text for p in passages if p.document_id in docs]), 2)
        for quote, docs in ctx.expected(item)
    ]


def selected_chunks(c: Container, ctx: KitContext, question: str) -> list[str]:
    """Chunks the production pipeline would put in the prompt (before the token budget is applied)."""
    found = c.rag.retrieve(question, ctx.scope, ctx.profile)
    return [str(cid) for e in found.evidence for cid in e.chunk_ids]


# =========================================================================== generation


def oracle_answer(c: Container, item: KitItem) -> Answer:
    evidence = [
        Evidence(
            marker=f"S{i}",
            chunk_ids=(uuid.uuid4(),),
            document_id=uuid.uuid4(),
            document_version_id=uuid.uuid4(),
            knowledge_base_id=uuid.uuid4(),
            title=import_title(Path(PurePosixPath(e.source))),
            location=f"{'էջ' if e.unit == 'page' else 'պարբերություն'} {e.number}",
            pages=(e.number,) if e.unit == "page" else (),
            anchors=(),
            text=e.quote,
        )
        for i, e in enumerate(item.evidence, 1)
    ]
    gen = _run_pipeline(
        c.rag.generation,
        {"pack": {"question": item.question, "evidence": evidence, "history": []}},
        {"pack", "generate"},
    )
    a: Answer = gen["validate"]["answer"]
    return Answer(
        a.status,
        a.paragraphs,
        a.limitations,
        a.evidence,
        a.degraded,
        {
            "usage": gen["generate"]["usage"],
            "prompt_tokens_local": gen["pack"]["prompt_tokens"],
            "repair_attempted": gen["validate"]["repair_attempted"],
        },
    )


def judge_record(item: KitItem, row: Mapping[str, Any]) -> str:
    """Everything the judge sees. The answering model is deliberately not named."""
    return json.dumps(
        {
            "id": item.id,
            "reference": {
                "question": item.question,
                "behavior": item.behavior,
                "suite": item.suite,
                "expected_answer": item.expected_answer,
                "required_points": item.required_points,
                "critical_error": item.critical_error,
                "evidence": [{"source": e.source, e.unit: e.number, "quote": e.quote} for e in item.evidence],
            },
            "candidate": {
                "status": row["status"],
                "answer": row["answer"],
                "limitations": row["limitations"],
                "citations": row["citations"],
            },
        },
        ensure_ascii=False,
    )


def grade(ctx: KitContext, item: KitItem, row: dict[str, Any]) -> None:
    """Adds outcome, points and the judge's verdict to a row. Canned refusals need no judge."""
    row["judge"], judge = None, None
    if row["text_is_canned"]:
        declined = row["status"] == AnswerStatus.INSUFFICIENT_EVIDENCE.value
        verdict = "full" if item.behavior == "abstain" and declined and not row["invalid_output"] else "wrong"
        critical = unsupported = False
        citation = "not_required"
    elif ctx.judge is None:
        row.update({"outcome": "unjudged", "points": None})
        return
    else:
        try:
            judge = ctx.judge.json_call(ctx.judge_system, judge_record(item, row), JUDGE_SCHEMA)
        except EvalLLMError as exc:
            row.update({"outcome": "error", "error": f"judge: {exc}", "points": None})
            return
        row["judge"] = judge
        verdict, critical = str(judge["verdict"]), bool(judge["critical"])
        unsupported, citation = bool(judge["unsupported"]), str(judge["citation"])
    row["critical"] = critical
    row["correct"] = verdict == "full" and not critical
    row["grounded"] = row["correct"] and not unsupported and citation in ("valid", "not_required")
    row["points"] = 0.0 if critical else POINTS.get(verdict, 0.0)
    declined = item.behavior == "answer" and row["status"] != AnswerStatus.ANSWERED.value
    row["outcome"] = "critical" if critical else ("declined" if declined and verdict != "full" else verdict)
    coverages = row.get("prompt_coverage")
    if not row["correct"] and coverages:
        row["failure_stage"] = "generation" if min(coverages) >= PROMPT_COVERAGE else "retrieval"


def evaluate_item(ctx: KitContext, item: KitItem, mode: str) -> dict[str, Any]:
    c = ctx.container()
    row: dict[str, Any] = {
        **item.model_dump(include={"id", "suite", "topic", "task", "language", "behavior", "question", "family"}),
        "mode": mode,
    }
    try:
        if item.evidence and mode != "oracle":
            row["retrieval"] = measure_retrieval(c, ctx, item)
        if mode == "retrieval":
            if item.evidence:
                row["prompt_coverage"] = prompt_coverage(c, ctx, item, selected_chunks(c, ctx, item.question))
            row.update({"outcome": "unjudged", "points": None})
            return row
        t0 = time.monotonic()
        if mode == "oracle":
            answer = oracle_answer(c, item)
        else:
            request = RagRequest(item.question, ctx.scope, ctx.profile, [], uuid.uuid4())
            answer = c.rag.answer(request, ctx.principal, lambda _s, _d: None)
        row["seconds"] = round(time.monotonic() - t0, 2)
        if mode == "e2e" and item.evidence:
            row["prompt_coverage"] = prompt_coverage(c, ctx, item, answer.diagnostics.get("evidence_chunk_ids") or [])
    except DomainError as exc:  # infrastructure failure: reported separately, never scored
        row.update({"outcome": "error", "error": exc.code, "points": None})
        return row
    text = "\n".join(f"{p.text} [{', '.join(p.source_ids)}]" if p.source_ids else p.text for p in answer.paragraphs)
    usage = answer.diagnostics.get("usage") or {}
    row.update(
        {
            "status": answer.status.value,
            "answer": text,
            "limitations": list(answer.limitations),
            "citations": [
                {"marker": e.marker, "title": e.title, "location": e.location, "text": e.text[:4000]}
                for e in answer.evidence
            ],
            "text_is_canned": all(p.text in CANNED for p in answer.paragraphs),
            "invalid_output": "invalid_model_output" in answer.degraded,
            "repair_attempted": bool(answer.diagnostics.get("repair_attempted")),
            "armenian": armenian_ratio(text) > 0.5,
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "prompt_tokens_local": answer.diagnostics.get("prompt_tokens_local"),
        }
    )
    grade(ctx, item, row)
    return row


# =========================================================================== aggregation


def _share(ranks: Sequence[int | None], k: int) -> float:
    return sum(r is not None and r <= k for r in ranks) / len(ranks)


def summarize_retrieval(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    measured = [r for r in rows if r.get("retrieval")]
    if not measured:
        return {}
    out: dict[str, Any] = {"n": len(measured)}
    for variant in VARIANTS:
        docs = [r["retrieval"][variant]["document_ranks"] for r in measured]
        quotes = [r["retrieval"][variant]["evidence_ranks"] for r in measured]
        out[variant] = {
            **{f"document_recall@{k}": round(statistics.fmean(_share(x, k) for x in docs), 3) for k in KS},
            **{f"evidence_recall@{k}": round(statistics.fmean(_share(x, k) for x in quotes), 3) for k in KS},
            "all_evidence@10": round(statistics.fmean(_share(x, 10) == 1 for x in quotes), 3),
            "mrr": round(statistics.fmean(1 / min((r for r in x if r), default=float("inf")) for x in quotes), 3),
        }
    covered = [r["prompt_coverage"] for r in measured if r.get("prompt_coverage")]
    if covered:
        out["all_evidence_in_prompt"] = round(statistics.fmean(min(x) >= PROMPT_COVERAGE for x in covered), 3)
    return out


def summarize_answers(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    scored = [r for r in rows if r.get("points") is not None]
    if not scored:
        return {"n": 0}
    judged = [r["judge"] for r in scored if r.get("judge")]
    answerable = [r for r in scored if r["behavior"] == "answer"]
    supplied = [r for r in answerable if r.get("prompt_coverage") and min(r["prompt_coverage"]) >= PROMPT_COVERAGE]
    return {
        "n": len(scored),
        "score": round(statistics.fmean(r["points"] for r in scored), 3),
        "correct_rate": rate(scored, "correct"),
        "grounded_rate": rate(scored, "grounded"),
        "critical_errors": sum(bool(r["critical"]) for r in scored),
        "score_when_evidence_in_prompt": round(statistics.fmean(r["points"] for r in supplied), 3)
        if supplied
        else None,
        "answered_rate": round(statistics.fmean(r["status"] == "answered" for r in answerable), 3)
        if answerable
        else None,
        "by_behavior": {
            b: round(statistics.fmean(r["points"] for r in scored if r["behavior"] == b), 3)
            for b in sorted({r["behavior"] for r in scored})
        },
        "unsupported": sum(bool(j["unsupported"]) for j in judged),
        "key_needs_review": sum(bool(j["review"]) for j in judged),
        "language_good_rate": round(statistics.fmean(j["language"] == "good" for j in judged), 3) if judged else None,
        "armenian_rate": rate(scored, "armenian"),
        "repair_rate": rate(scored, "repair_attempted"),
        "invalid_output": sum(bool(r["invalid_output"]) for r in scored),
    }


def summarize(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    ok = [r for r in rows if r.get("outcome") != "error"]

    def grouped(key: str, fn: Callable[[Sequence[Mapping[str, Any]]], dict[str, Any]]) -> dict[str, Any]:
        return {str(v): fn([r for r in ok if r[key] == v]) for v in sorted({r[key] for r in ok})}

    seconds = [r["seconds"] for r in ok if r.get("seconds") is not None]
    prompt = [r["prompt_tokens"] for r in ok if r.get("prompt_tokens")]
    ratios = [r["prompt_tokens"] / r["prompt_tokens_local"] for r in ok if r.get("prompt_tokens_local")]
    return {
        "answers": summarize_answers(ok),
        "retrieval": summarize_retrieval(ok),
        "outcomes": dict(Counter(r["outcome"] for r in rows)),
        "failure_stages": dict(Counter(r["failure_stage"] for r in ok if r.get("failure_stage"))),
        "errors": dict(Counter(str(r.get("error"))[:80] for r in rows if r["outcome"] == "error")),
        "latency_seconds": {
            "p50": percentile(seconds, 50),
            "p95": percentile(seconds, 95),
            "p99": percentile(seconds, 99),
        },
        "tokens": {
            "prompt_total": sum(prompt),
            "completion_total": sum(r.get("completion_tokens") or 0 for r in ok),
            "calls": len(prompt),
            # ~1.0 means LLM_TOKENIZER_REPO fits this model, so the prompt budget is exact
            "provider_to_local_ratio_p50": round(statistics.median(ratios), 3) if ratios else None,
            "provider_to_local_ratio_max": round(max(ratios), 3) if ratios else None,
        },
        "answers_by": {k: grouped(k, summarize_answers) for k in ("topic", "language")},
        "retrieval_by": {k: grouped(k, summarize_retrieval) for k in ("topic", "language")},
    }


# =========================================================================== main


def _override_generator(model: str, providers: str | None) -> None:
    if get_settings().llm_provider != "openai_compatible":
        raise SystemExit("--generator-model needs OpenRouter mode")
    os.environ["LLM_MODEL"] = model
    body = json.loads(os.environ.get("LLM_OPENAI_EXTRA_BODY") or "{}")
    routing = body.setdefault("provider", {})
    routing.pop("order", None)  # the default order is tuned for one model
    routing["quantizations"] = ["fp8", "fp16", "bf16", "unknown"]  # 4-bit copies would measure the host, not the model
    if providers:
        routing["order"] = providers.split(",")
    os.environ["LLM_OPENAI_EXTRA_BODY"] = json.dumps(body)
    get_settings.cache_clear()


def _read_rows(path: Path) -> dict[str, dict[str, Any]]:
    rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    return {r["id"]: r for r in rows if r["outcome"] != "error"}  # later lines win; failures are retried


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dataset", required=True)
    p.add_argument("--username", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--mode", choices=["retrieval", "oracle", "e2e"], default="e2e")
    p.add_argument("--generator-model")
    p.add_argument("--providers", help="preferred OpenRouter providers, comma separated")
    p.add_argument("--judge-model", help=f"default: $EVAL_JUDGE_MODEL or {DEFAULT_EVAL_MODEL}")
    p.add_argument("--no-judge", action="store_true")
    p.add_argument("--rejudge", help="grade the stored answers of an earlier run again instead of generating")
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--concurrency", type=int, default=4)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--include-quarantine", action="store_true", help="score quarantined ids too; the report marks them")
    p.add_argument(
        "--language",
        choices=["hy", "all"],
        default="hy",
        help="headline language; all keeps Latin and Russian",
    )
    p.add_argument(
        "--diagnostic",
        action="store_true",
        help="run even when preflight finds a blocking issue; the report is marked non-official",
    )
    args = p.parse_args(argv)
    configure_logging("WARNING")
    if args.generator_model:
        _override_generator(args.generator_model, args.providers)

    dataset, out = Path(args.dataset), Path(args.out)
    snapshot = load_corpus_snapshot(args.username)
    kit_dir = dataset.parent if (dataset.parent / "MANIFEST.json").exists() else KIT_DIR
    check = preflight(
        dataset,
        snapshot=snapshot,
        diagnostic=args.diagnostic or dataset.parent.resolve() != kit_dir.resolve(),
        language=args.language,
        dataset_dir=kit_dir,
    )
    if not check["ok"]:
        print("official evaluation blocked by preflight:", file=sys.stderr)
        for issue in check["blocking"]:
            print(f"  {issue}", file=sys.stderr)
        return 1
    if check["diagnostic"]:
        print("diagnostic run: preflight issues are not blocking", file=sys.stderr)
    items = load_items(dataset)
    if args.mode == "oracle":
        items = [i for i in items if i.evidence]
    quarantined = load_quarantine(dataset)
    before = len(items)
    skipped = [] if args.include_quarantine else [i.id for i in items if i.id in quarantined]
    items = scored_items(
        items,
        language=args.language,
        quarantined=quarantined,
        include_quarantine=args.include_quarantine,
        skip_continuation=any(item.suite == "lookup" for item in items),
    )
    if len(items) != before:
        print(
            f"scoring {len(items)} of {before} items (language={args.language}, skipped quarantine {len(skipped)})",
            file=sys.stderr,
        )
    items = items[: args.limit or None]
    use_judge = args.mode != "retrieval" and not args.no_judge
    judge = make_eval_llm(get_settings(), args.judge_model, "EVAL_JUDGE_MODEL") if use_judge else None
    ctx = KitContext(args.username, judge)
    missing = {e.doc_id for i in items for e, (_q, docs) in zip(i.evidence, ctx.expected(i), strict=True) if not docs}
    if missing:
        print(f"WARNING: {len(missing)} reference documents are not in the corpus: {sorted(missing)}", file=sys.stderr)

    out.parent.mkdir(parents=True, exist_ok=True)
    rows_path = out.with_suffix(".rows.jsonl")
    done = _read_rows(rows_path) if args.resume and rows_path.exists() else {}
    if not args.resume:
        rows_path.unlink(missing_ok=True)
    stored = _read_rows(Path(args.rejudge)) if args.rejudge else {}
    todo = [i for i in items if i.id not in done and (not args.rejudge or i.id in stored)]
    model = args.generator_model or ctx.settings.llm_model

    def run(item: KitItem) -> dict[str, Any]:
        try:
            if not args.rejudge:
                return evaluate_item(ctx, item, args.mode)
            row = {k: v for k, v in stored[item.id].items() if k not in ("judge", "outcome", "failure_stage")}
            grade(ctx, item, row)
            return row
        except Exception as exc:  # noqa: BLE001 - one broken item must not stop the run
            return {
                **item.model_dump(include={"id", "suite", "topic", "task", "language", "behavior", "question"}),
                "outcome": "error",
                "error": f"{type(exc).__name__}: {exc}"[:200],
                "points": None,
            }

    print(f"{model}: {len(todo)} of {len(items)} items, mode {args.mode}", file=sys.stderr, flush=True)
    lock, started = threading.Lock(), time.monotonic()
    with ThreadPoolExecutor(max_workers=args.concurrency) as pool, rows_path.open("a", encoding="utf-8") as fh:
        for n, fut in enumerate(as_completed([pool.submit(run, i) for i in todo]), 1):
            row = fut.result()
            with lock:
                done[row["id"]] = row
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fh.flush()
            if n % 50 == 0:
                print(f"{n}/{len(todo)} in {time.monotonic() - started:.0f}s", file=sys.stderr, flush=True)

    rows = [done[i.id] for i in items if i.id in done]
    summary = summarize(rows)
    judge_model = judge.model if judge else None
    prices = _prices("https://openrouter.ai/api", [m for m in (model, judge_model) if m])
    tokens = summary["tokens"]
    cost = _cost(prices, model, tokens["prompt_total"], tokens["completion_total"])
    report = {
        "kind": "kit",
        "mode": args.mode,
        "generator_model": model if args.mode != "retrieval" else None,
        "judge_model": judge_model,
        "judge_usage": judge.usage.as_dict() if judge else None,
        "cost_usd": {
            "generator": cost,
            "generator_per_1000_questions": round(1000 * cost / tokens["calls"], 2)
            if cost and tokens["calls"]
            else None,
            "judge_this_run": _cost(prices, judge.model, judge.usage.prompt_tokens, judge.usage.completion_tokens)
            if judge
            else None,
        },
        "environment": _environment(ctx.container(), dataset),
        "skipped_quarantine": skipped,
        "include_quarantine": args.include_quarantine,
        "language": args.language,
        "preflight": check,
        "official": not check["diagnostic"],
        "summary": summary,
        "items": [
            {**r, "citations": [{k: v for k, v in c.items() if k != "text"} for c in r.get("citations", [])]}
            for r in rows
        ],
    }
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    shown = {k: summary[k] for k in ("answers", "retrieval", "outcomes", "failure_stages", "errors", "latency_seconds")}
    print(json.dumps({**shown, "tokens": tokens, "cost_usd": report["cost_usd"]}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
