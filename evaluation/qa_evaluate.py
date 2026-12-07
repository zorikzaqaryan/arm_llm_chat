"""Q&A accuracy evaluation: real retrieval + real generation + LLM judge, per question and per document.

For each dataset item (see evaluation.qa_generate) this runs:
1. retrieval diagnostics: rank of the first chunk containing the expected evidence, and of the first chunk
   from the source document, for dense, lexical and hybrid (RRF) search under the same ACL scope as chat;
2. the production RAG engine (`Container.rag`, i.e. the configured generator, e.g. OpenRouter);
3. deterministic checks: status, cited source document, cited evidence, numeric facts, answer language;
4. an evaluator LLM judge comparing the answer with the reference answer and the source passage
   (correctness) and with the cited sources (faithfulness).

    ./scripts/eval-qa.sh evaluate --dataset evaluation/datasets/generated/qa_v1.jsonl \
        --out evaluation/results/local/qa_v1.json [--limit 20] [--resume]

Writes <out>.json (full report), <out>.md (readable summary) and <out>.rows.jsonl (incremental rows,
used by --resume). Scores are measurements on an AI-drafted dataset, not guarantees.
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
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx

from adapters.logging_setup import configure_logging
from adapters.settings import get_settings
from adapters.wiring import Container
from application.rag import rrf_fuse
from domain.errors import DomainError
from domain.models import Answer, AnswerStatus, Passage, Principal
from domain.ports import RagRequest
from domain.text import armenian_ratio
from evaluation.qa_common import (
    DEFAULT_EVAL_MODEL,
    EvalLLM,
    EvalLLMError,
    contains,
    first_rank,
    make_eval_llm,
    mrr,
    numeric_facts_present,
    percentile,
    rate,
    recall_at,
)
from evaluation.runner import _environment, load
from evaluation.schema import EvalItem

SEARCH_DEPTH = 20
CONTEXT_DEPTH = 10  # an evidence chunk ranked deeper than this rarely reaches the prompt
VARIANTS = ("dense", "lexical", "hybrid")
SCORE = {"correct": 1.0, "partially_correct": 0.5, "incorrect": 0.0}

JUDGE_SYSTEM = """You grade answers of a document question-answering system for Armenian users.
The system must answer in modern Eastern Armenian, using only the cited document excerpts.
Source documents may be in English or Armenian; a faithful Armenian translation of an English fact is correct.

You receive the question, a reference answer written from the source passage, key facts, the source passage
itself, the system answer and the excerpts it cited. Grade strictly:

correctness (compare with the source passage; the reference answer is a guide, the passage is the truth):
- correct: answers the question; all essential facts are right; nothing materially wrong.
- partially_correct: some essential facts right, but incomplete, vague, or with a minor error.
- incorrect: wrong, contradicts the passage, answers a different question, or misses the key fact.
An answer may contain extra correct detail. It may answer from a different but equivalent document
(for example a duplicate copy of the same law): judge the facts, not the document name.

faithfulness (compare ONLY with the cited excerpts):
- faithful: every claim is supported by the cited excerpts.
- partially_faithful: mostly supported, some claims are not in the cited excerpts.
- unfaithful: key claims are not supported by, or contradict, the cited excerpts.

language: good (fluent Eastern Armenian), acceptable (understandable, some errors or untranslated terms),
poor (not Armenian, or hard to understand).

missing_or_wrong: the essential fact that is missing or wrong, or "" if none. rationale: one or two sentences
in English."""

JUDGE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "correctness": {"type": "string", "enum": list(SCORE)},
        "faithfulness": {"type": "string", "enum": ["faithful", "partially_faithful", "unfaithful"]},
        "language": {"type": "string", "enum": ["good", "acceptable", "poor"]},
        "missing_or_wrong": {"type": "string"},
        "rationale": {"type": "string"},
    },
    "required": ["correctness", "faithfulness", "language", "missing_or_wrong", "rationale"],
    "additionalProperties": False,
}


# =========================================================================== per-item evaluation


class Context:
    """Shared, read-only state plus one dependency container per worker thread."""

    def __init__(self, username: str, judge: EvalLLM | None) -> None:
        from api.cli import _principal

        self._local = threading.local()
        base = self.container()
        self.settings = base.settings
        self.principal: Principal = _principal(base, username)
        self.profile = base.profiles.active_for_query(self.principal.workspace_id)
        if self.profile is None:
            raise SystemExit("nothing is indexed in this workspace yet")
        with base.uow() as uow:
            self.kb_ids = {k.title: k.id for k in uow.kbs.list(self.principal.workspace_id, None)}
        self.judge = judge

    def container(self) -> Container:
        c = getattr(self._local, "c", None)
        if c is None:
            c = Container()
            self._local.c = c
        return c


def _retrieval(c: Container, ctx: Context, item: EvalItem, scope: Any) -> dict[str, Any]:
    vec = c.embedder.embed_queries([item.question]).vectors[0]
    dense = c.vectors.search(ctx.profile, scope, vec, SEARCH_DEPTH)
    lexical = c.lexical.search(scope, item.question, SEARCH_DEPTH)
    weights = {"dense": 1.0, "lexical": c.settings.rrf_lexical_weight}
    hybrid = rrf_fuse({"dense": dense, "lexical": lexical}, k=c.settings.rrf_k, weights=weights)[:SEARCH_DEPTH]
    lists: dict[str, list[UUID]] = {
        "dense": [h.chunk_id for h in dense],
        "lexical": [h.chunk_id for h in lexical],
        "hybrid": [h.chunk_id for h in hybrid],
    }
    ids = list({cid for ranked in lists.values() for cid in ranked})
    with c.uow() as uow:
        passages: dict[UUID, Passage] = {p.chunk_id: p for p in uow.chunks.load_authorized_passages(scope, ids)}
    source_chunks = set(item.source_chunk_ids)

    def is_evidence(cid: UUID) -> bool:
        p = passages.get(cid)
        if p is None:
            return False
        return str(cid) in source_chunks or any(contains(p.text, e) for e in item.expected_evidence)

    def is_source_doc(cid: UUID) -> bool:
        p = passages.get(cid)
        return p is not None and item.document_id is not None and str(p.document_id) == item.document_id

    return {
        variant: {
            "evidence_rank": first_rank(ranked, is_evidence),
            "document_rank": first_rank(ranked, is_source_doc),
        }
        for variant, ranked in lists.items()
    }


def _source_text(c: Container, item: EvalItem) -> str:
    ids = [UUID(i) for i in item.source_chunk_ids]
    if not ids:
        return ""
    with c.uow() as uow:
        chunks = uow.chunks.load_message_excerpts(ids)
    return "\n".join(ch.raw_text for ch in chunks.values())


def _judge_prompt(item: EvalItem, answer: Answer, source: str) -> str:
    paragraphs = "\n".join(
        f"[{i}] {p.text} (sources: {', '.join(p.source_ids) or '-'})" for i, p in enumerate(answer.paragraphs, 1)
    )
    cited = "\n\n".join(
        f'<{e.marker} title="{e.title}" location="{e.location}">\n{e.text[:1800]}\n</{e.marker}>'
        for e in answer.evidence
    )
    return (
        f"Question:\n{item.question}\n\n"
        f"Reference answer:\n{item.reference_answer or '-'}\n\n"
        f"Key facts: {'; '.join(item.acceptable_facts) or '-'}\n\n"
        f'Source passage (document "{item.document or "-"}"):\n<passage>\n{source[:3000]}\n</passage>\n\n'
        f"System answer:\n{paragraphs}\n\n"
        f"Excerpts cited by the system:\n{cited or '(none)'}"
    )


def _outcome(item: EvalItem, status: str, judge: Mapping[str, Any] | None) -> tuple[str, float | None]:
    answered = status == AnswerStatus.ANSWERED.value
    if item.expect_abstention:
        return ("correct_abstention", 1.0) if not answered else ("answered_out_of_scope", 0.0)
    if not answered:
        return "false_abstention", 0.0
    if judge is None:
        return "unjudged", None
    verdict = str(judge.get("correctness"))
    return verdict, SCORE.get(verdict, 0.0)


def evaluate_item(ctx: Context, item: EvalItem) -> dict[str, Any]:
    c = ctx.container()
    row: dict[str, Any] = {
        "id": item.id,
        "question": item.question,
        "document": item.document,
        "knowledge_bases": item.knowledge_bases,
        "language": item.language,
        "category": item.category,
        "split": item.split,
        "expect_abstention": item.expect_abstention,
    }
    kb_ids = [ctx.kb_ids[t] for t in item.knowledge_bases if t in ctx.kb_ids]
    scope = c.authz.resolve_scope(ctx.principal, kb_ids)
    try:
        if not item.expect_abstention:
            row["retrieval"] = _retrieval(c, ctx, item, scope)
        t0 = time.monotonic()
        answer = c.rag.answer(
            RagRequest(item.question, scope, ctx.profile, [], uuid.uuid4()), ctx.principal, lambda _s, _d: None
        )
        row["seconds"] = round(time.monotonic() - t0, 2)
    except DomainError as exc:  # infrastructure failure: recorded separately, never scored as abstention
        row.update({"status": "error", "error": exc.code, "outcome": "error", "score": None})
        return row

    text = "\n".join(p.text for p in answer.paragraphs)
    answered = answer.status is AnswerStatus.ANSWERED
    source_chunks = set(item.source_chunk_ids)
    usage = answer.diagnostics.get("usage") or {}
    row.update(
        {
            "status": answer.status.value,
            "answer": text[:2500],
            "cited": [
                {"marker": e.marker, "title": e.title, "location": e.location, "document_id": str(e.document_id)}
                for e in answer.evidence
            ],
            "degraded": list(answer.degraded),
            "repair_attempted": answer.diagnostics.get("repair_attempted"),
            "prompt_tokens": usage.get("prompt_tokens"),
            "prompt_tokens_local": answer.diagnostics.get("prompt_tokens_local"),
            "completion_tokens": usage.get("completion_tokens"),
        }
    )
    if answered:
        row["armenian_answer"] = armenian_ratio(text) >= 0.6
    if answered and not item.expect_abstention:
        row["cites_source_document"] = any(str(e.document_id) == item.document_id for e in answer.evidence)
        row["cites_evidence"] = any(
            bool(source_chunks & {str(cid) for cid in e.chunk_ids})
            or any(contains(e.text, q) for q in item.expected_evidence)
            for e in answer.evidence
        )
        row["numeric_facts_present"] = numeric_facts_present(item.acceptable_facts, text)

    judge: dict[str, Any] | None = None
    if answered and not item.expect_abstention and ctx.judge is not None:
        try:
            judge = ctx.judge.json_call(JUDGE_SYSTEM, _judge_prompt(item, answer, _source_text(c, item)), JUDGE_SCHEMA)
        except EvalLLMError as exc:
            row["judge_error"] = str(exc)
    row["judge"] = judge
    row["outcome"], row["score"] = _outcome(item, row["status"], judge)
    if row["outcome"] in ("false_abstention", "incorrect", "partially_correct"):
        hybrid_rank = row["retrieval"]["hybrid"]["evidence_rank"]
        row["failure_stage"] = "retrieval" if hybrid_rank is None or hybrid_rank > CONTEXT_DEPTH else "generation"
    return row


# =========================================================================== aggregation


def _group_summary(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    scored = [r for r in rows if r.get("score") is not None]
    answerable = [r for r in scored if not r["expect_abstention"]]
    answered = [r for r in answerable if r["status"] == AnswerStatus.ANSWERED.value]
    judged = [r for r in answered if r.get("judge")]
    ranks = [r["retrieval"]["hybrid"]["evidence_rank"] for r in answerable if "retrieval" in r]
    return {
        "n": len(rows),
        "accuracy": round(sum(r["score"] for r in answerable) / len(answerable), 3) if answerable else None,
        "strict_accuracy": round(sum(r["outcome"] == "correct" for r in answerable) / len(answerable), 3)
        if answerable
        else None,
        "answered_rate": round(len(answered) / len(answerable), 3) if answerable else None,
        "faithful_rate": round(sum(r["judge"]["faithfulness"] == "faithful" for r in judged) / len(judged), 3)
        if judged
        else None,
        "hybrid_evidence_recall@10": recall_at(ranks, 10) if ranks else None,
    }


def _breakdown(rows: Sequence[Mapping[str, Any]], key: Callable[[Mapping[str, Any]], str]) -> dict[str, Any]:
    groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for r in rows:
        groups[key(r)].append(r)
    return {k: _group_summary(v) for k, v in sorted(groups.items())}


def summarize(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    errors = [r for r in rows if r.get("outcome") == "error"]
    ok = [r for r in rows if r.get("outcome") != "error"]
    answerable = [r for r in ok if not r["expect_abstention"]]
    unanswerable = [r for r in ok if r["expect_abstention"]]
    answered = [r for r in answerable if r["status"] == AnswerStatus.ANSWERED.value]
    judged = [r for r in answered if r.get("judge")]
    outcomes: dict[str, int] = defaultdict(int)
    for r in rows:
        outcomes[r["outcome"]] += 1
    stages: dict[str, int] = defaultdict(int)
    for r in rows:
        if r.get("failure_stage"):
            stages[r["failure_stage"]] += 1
    retrieval: dict[str, Any] = {}
    with_retrieval = [r for r in answerable if "retrieval" in r]
    for variant in VARIANTS:
        out: dict[str, Any] = {}
        for target in ("evidence", "document"):
            ranks = [r["retrieval"][variant][f"{target}_rank"] for r in with_retrieval]
            out[target] = {**{f"recall@{k}": recall_at(ranks, k) for k in (1, 5, 10, 20)}, "mrr": mrr(ranks)}
        retrieval[variant] = out
    seconds = [r["seconds"] for r in ok if r.get("seconds") is not None]
    prompt_tokens = [r["prompt_tokens"] for r in ok if r.get("prompt_tokens")]
    # Provider-reported / locally counted prompt tokens: ~1.0 means the configured generator tokenizer
    # (LLM_TOKENIZER_REPO) matches the model, so the exact prompt budget holds.
    token_ratios = [r["prompt_tokens"] / r["prompt_tokens_local"] for r in ok if r.get("prompt_tokens_local")]
    return {
        "overall": {
            **_group_summary(ok),
            "n_items": len(rows),
            "n_answerable": len(answerable),
            "n_out_of_scope": len(unanswerable),
            "infrastructure_errors": len(errors),
            "false_abstention_rate": round(1 - len(answered) / len(answerable), 3) if answerable else None,
            "correct_abstention_rate": round(
                sum(r["status"] != AnswerStatus.ANSWERED.value for r in unanswerable) / len(unanswerable), 3
            )
            if unanswerable
            else None,
            "cites_source_document_rate": rate(answered, "cites_source_document"),
            "cites_evidence_rate": rate(answered, "cites_evidence"),
            "numeric_facts_rate": rate(answered, "numeric_facts_present"),
            "armenian_answer_rate": rate(answered, "armenian_answer"),
            "judge_language_good_rate": round(sum(r["judge"]["language"] == "good" for r in judged) / len(judged), 3)
            if judged
            else None,
            "repair_rate": rate(answered, "repair_attempted"),
        },
        "outcomes": dict(sorted(outcomes.items())),
        "failure_stages": dict(stages),
        "retrieval": retrieval,
        "latency_seconds": {"p50": percentile(seconds, 50), "p95": percentile(seconds, 95), "max": max(seconds or [0])},
        "generator_tokens": {
            "prompt_total": sum(prompt_tokens),
            "prompt_mean": round(sum(prompt_tokens) / len(prompt_tokens)) if prompt_tokens else None,
            "completion_total": sum(r.get("completion_tokens") or 0 for r in ok),
            "provider_to_local_ratio_p50": round(statistics.median(token_ratios), 3) if token_ratios else None,
            "provider_to_local_ratio_max": round(max(token_ratios), 3) if token_ratios else None,
        },
        "by_language": _breakdown(ok, lambda r: r["language"]),
        "by_category": _breakdown(ok, lambda r: r["category"]),
        "by_knowledge_base": _breakdown(ok, lambda r: ", ".join(r["knowledge_bases"])),
        "by_split": _breakdown(ok, lambda r: r["split"]),
        "by_document": _breakdown([r for r in ok if r.get("document")], lambda r: str(r["document"])),
    }


# =========================================================================== cost and report


def _prices(base_url: str, models: Iterable[str]) -> dict[str, dict[str, float]]:
    """Best-effort USD per token from the provider's model list (OpenRouter publishes pricing)."""
    wanted = set(models)
    try:
        data = httpx.get(f"{base_url.rstrip('/')}/v1/models", timeout=20).json().get("data") or []
    except (httpx.HTTPError, ValueError):
        return {}
    out = {}
    for m in data:
        if m.get("id") in wanted and m.get("pricing"):
            pricing = m["pricing"]
            out[m["id"]] = {
                "prompt": float(pricing.get("prompt", 0)),
                "completion": float(pricing.get("completion", 0)),
            }
    return out


def _cost(prices: Mapping[str, Mapping[str, float]], model: str, prompt: int, completion: int) -> float | None:
    p = prices.get(model)
    return round(prompt * p["prompt"] + completion * p["completion"], 4) if p else None


def _fmt(v: Any) -> str:
    if v is None:
        return "–"
    if isinstance(v, float):
        return f"{v:.3f}"
    return str(v)


def _table(groups: Mapping[str, Mapping[str, Any]], title: str) -> list[str]:
    cols = ["n", "accuracy", "strict_accuracy", "answered_rate", "faithful_rate", "hybrid_evidence_recall@10"]
    lines = [f"| {title} | " + " | ".join(cols) + " |", "|---" * (len(cols) + 1) + "|"]
    for name, g in groups.items():
        lines.append(f"| {name} | " + " | ".join(_fmt(g.get(c)) for c in cols) + " |")
    return lines


def render_markdown(report: Mapping[str, Any]) -> str:
    s = report["summary"]
    o = s["overall"]
    env = report["environment"]
    lines = [
        "# Q&A accuracy report",
        "",
        f"- Dataset: `{env['dataset']}` ({o['n_items']} items: {o['n_answerable']} answerable, "
        f"{o['n_out_of_scope']} out-of-scope)",
        f"- Generator: `{env['generator']['model']}`; judge: `{report['judge_model']}`; time: {env['timestamp']}",
        f"- Estimated cost (USD): {_fmt(report['cost_usd'].get('total'))}",
        "",
        "## Headline",
        "",
        "| Metric | Value |",
        "|---|---|",
    ]
    for key in (
        "accuracy",
        "strict_accuracy",
        "answered_rate",
        "false_abstention_rate",
        "correct_abstention_rate",
        "faithful_rate",
        "cites_source_document_rate",
        "cites_evidence_rate",
        "numeric_facts_rate",
        "armenian_answer_rate",
        "judge_language_good_rate",
        "repair_rate",
        "infrastructure_errors",
    ):
        lines.append(f"| {key} | {_fmt(o.get(key))} |")
    lines += [
        "",
        "`accuracy` counts correct = 1, partially correct = 0.5, wrong or abstained = 0 over answerable items.",
        "",
        "## Outcomes and failure stage",
        "",
        "| Outcome | Count |",
        "|---|---|",
        *[f"| {k} | {v} |" for k, v in s["outcomes"].items()],
        "",
        "Failure stage: `retrieval` = the evidence chunk was not in the hybrid top "
        f"{CONTEXT_DEPTH}; `generation` = it was retrieved but the answer was wrong or abstained.",
        "",
        "| Stage | Count |",
        "|---|---|",
        *[f"| {k} | {v} |" for k, v in s["failure_stages"].items()],
        "",
        "## Retrieval (rank of the first chunk containing the expected evidence)",
        "",
        "| Variant | target | R@1 | R@5 | R@10 | R@20 | MRR |",
        "|---|---|---|---|---|---|---|",
    ]
    for variant, targets in s["retrieval"].items():
        for target, m in targets.items():
            lines.append(
                f"| {variant} | {target} | "
                + " | ".join(_fmt(m[k]) for k in ("recall@1", "recall@5", "recall@10", "recall@20", "mrr"))
                + " |"
            )
    lat = s["latency_seconds"]
    tok = s["generator_tokens"]
    lines += [
        "",
        f"Latency per answer (s): p50 {_fmt(lat['p50'])}, p95 {_fmt(lat['p95'])}, max {_fmt(lat['max'])}. "
        f"Mean generator prompt: {_fmt(tok['prompt_mean'])} tokens.",
        "",
        "## Breakdown",
        "",
        *_table(s["by_language"], "language"),
        "",
        *_table(s["by_category"], "category"),
        "",
        *_table(s["by_knowledge_base"], "knowledge base"),
        "",
        "## Weakest documents (lowest accuracy first)",
        "",
    ]
    docs = sorted(s["by_document"].items(), key=lambda kv: kv[1]["accuracy"] if kv[1]["accuracy"] is not None else 2)
    lines += _table(dict(docs[:25]), "document")
    failures = [r for r in report["items"] if r.get("outcome") not in ("correct", "correct_abstention")]
    lines += ["", f"## Failed or partial items ({len(failures)}; first 40)", ""]
    for r in failures[:40]:
        judge = r.get("judge") or {}
        hybrid = (r.get("retrieval") or {}).get("hybrid", {})
        lines += [
            f"### {r['id']} — {r['outcome']}" + (f" ({r['failure_stage']})" if r.get("failure_stage") else ""),
            "",
            f"- Document: {r.get('document') or '–'}; evidence rank (hybrid): {_fmt(hybrid.get('evidence_rank'))}; "
            f"source document rank: {_fmt(hybrid.get('document_rank'))}",
            f"- Question: {r['question']}",
            f"- Answer: {(r.get('answer') or r.get('error') or '').replace(chr(10), ' ')[:600]}",
        ]
        if judge:
            lines.append(f"- Judge: {judge.get('rationale', '')} Missing/wrong: {judge.get('missing_or_wrong') or '–'}")
        lines.append("")
    return "\n".join(lines) + "\n"


# =========================================================================== main


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dataset", required=True)
    p.add_argument("--username", required=True)
    p.add_argument("--out", required=True, help="report path (.json); .md and .rows.jsonl are written next to it")
    p.add_argument("--split", choices=["tuning", "heldout"])
    p.add_argument("--language", choices=["hy", "en"])
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--concurrency", type=int, default=4)
    p.add_argument("--judge-model", help=f"default: $EVAL_JUDGE_MODEL or {DEFAULT_EVAL_MODEL}")
    p.add_argument(
        "--generator-model",
        help="override LLM_MODEL for this run (OpenAI-compatible provider only), to compare generators",
    )
    p.add_argument("--no-judge", action="store_true", help="deterministic checks only")
    p.add_argument(
        "--resume", action="store_true", help="skip items already in <out>.rows.jsonl (rows with errors are retried)"
    )
    args = p.parse_args(argv)
    configure_logging("WARNING")
    if args.generator_model:
        if get_settings().llm_provider != "openai_compatible":
            raise SystemExit("--generator-model needs LLM_PROVIDER=openai_compatible (OpenRouter mode)")
        os.environ["LLM_MODEL"] = args.generator_model
        get_settings.cache_clear()

    dataset = Path(args.dataset)
    items = load(dataset, args.split)
    if args.language:
        items = [i for i in items if i.language == args.language]
    if args.limit:
        items = items[: args.limit]

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    rows_path = out.with_suffix(".rows.jsonl")
    done: dict[str, dict[str, Any]] = {}
    if args.resume and rows_path.exists():
        for line in rows_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                if row.get("outcome") == "error":
                    done.pop(row["id"], None)  # infrastructure failures are retried
                else:
                    done[row["id"]] = row
    elif rows_path.exists():
        rows_path.unlink()

    judge = None if args.no_judge else make_eval_llm(get_settings(), args.judge_model, "EVAL_JUDGE_MODEL")
    ctx = Context(args.username, judge)
    todo = [i for i in items if i.id not in done]
    print(
        f"{len(items)} items ({len(done)} already done), generator {ctx.settings.llm_model}, "
        f"judge {judge.model if judge else 'off'}, concurrency {args.concurrency}",
        file=sys.stderr,
        flush=True,
    )

    lock = threading.Lock()
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool, rows_path.open("a", encoding="utf-8") as fh:
        futures = {pool.submit(evaluate_item, ctx, item): item for item in todo}
        for n, fut in enumerate(as_completed(futures), start=1):
            item = futures[fut]
            try:
                row = fut.result()
            except Exception as exc:  # noqa: BLE001 - one broken item must not stop the run
                row = {
                    "id": item.id,
                    "question": item.question,
                    "document": item.document,
                    "knowledge_bases": item.knowledge_bases,
                    "language": item.language,
                    "category": item.category,
                    "split": item.split,
                    "expect_abstention": item.expect_abstention,
                    "status": "error",
                    "error": type(exc).__name__,
                    "outcome": "error",
                    "score": None,
                }
            with lock:
                done[row["id"]] = row
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fh.flush()
            if n % 10 == 0 or n == len(todo):
                print(
                    f"{n}/{len(todo)} done in {time.monotonic() - started:.0f}s; last: {row['id']} -> {row['outcome']}",
                    file=sys.stderr,
                    flush=True,
                )

    order = {i.id: n for n, i in enumerate(items)}
    rows = sorted((r for r in done.values() if r["id"] in order), key=lambda r: order[r["id"]])
    summary = summarize(rows)

    settings = ctx.settings
    gen_model = settings.llm_model
    judge_model = judge.model if judge else None
    prices = _prices(
        settings.llm_base_url if settings.llm_provider == "openai_compatible" else "https://openrouter.ai/api",
        [m for m in (gen_model, judge_model) if m],
    )
    gen_cost = _cost(
        prices, gen_model, summary["generator_tokens"]["prompt_total"], summary["generator_tokens"]["completion_total"]
    )
    judge_cost = _cost(prices, judge.model, judge.usage.prompt_tokens, judge.usage.completion_tokens) if judge else None
    report = {
        "environment": _environment(ctx.container(), dataset),
        "judge_model": judge_model or "off",
        "judge_usage": judge.usage.as_dict() if judge else None,
        "cost_usd": {
            "generator": gen_cost,
            "judge": judge_cost,
            "total": round((gen_cost or 0) + (judge_cost or 0), 4) if (gen_cost or judge_cost) else None,
            "note": "this run only; resumed rows are not re-priced",
        },
        "summary": summary,
        "items": rows,
    }
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    out.with_suffix(".md").write_text(render_markdown(report), encoding="utf-8")
    print(
        json.dumps(
            {
                "report": str(out),
                "markdown": str(out.with_suffix(".md")),
                "overall": summary["overall"],
                "hybrid_retrieval": summary["retrieval"]["hybrid"],
                "outcomes": summary["outcomes"],
                "cost_usd": report["cost_usd"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
