"""Authoritative FSM kit manifest, corpus fingerprint, and official-run preflight.

Prints ids, counts, and fingerprints. Does not print quotes, answers, or document text.

    PYTHONPATH=. python -m evaluation.kit_manifest --write
    PYTHONPATH=. python -m evaluation.kit_manifest --check --dataset evaluation/datasets/fsm_kit_v1/scenarios.jsonl
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from uuid import UUID

from evaluation.kit import CHUNK_COVERAGE, KitItem, coverage, load_items
from evaluation.kit_validate import (
    HEADLINE_LANGUAGE,
    HELD_OUT_FILES,
    load_quarantine,
    scored_items,
    validate_items,
)

SCHEMA_VERSION = "kit_manifest.v2"
MANIFEST_NAME = "MANIFEST.json"
HIGH_RISK_TASKS = {
    "amount",
    "deadline",
    "calculation",
    "source_conflict",
    "remedy",
    "not_in_corpus",
    "rate",
}
INTENTIONAL_LOOKUP_SUBSETS = {
    "lookup_sample.jsonl",
    "tune_lookup.jsonl",
    "fresh_lookup.jsonl",
    "lookup_500.jsonl",
}
NEAR_DUP = 0.92
_TOKEN = re.compile(r"\w+", re.UNICODE)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def normalize_question(text: str) -> str:
    return " ".join(text.split()).casefold()


def question_tokens(text: str) -> set[str]:
    return set(_TOKEN.findall(normalize_question(text)))


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def chunk_digest(texts: Sequence[str]) -> str:
    h = hashlib.sha256()
    for text in texts:
        payload = text.encode("utf-8")
        h.update(len(payload).to_bytes(8, "big"))
        h.update(payload)
    return h.hexdigest()


def corpus_fingerprint(documents: Sequence[Mapping[str, Any]]) -> str:
    """Hash published file hashes and ordered chunk text. Independent of document ids."""
    rows = []
    for doc in documents:
        rows.append(
            {
                "file_sha256": doc["file_sha256"],
                "chunks": int(doc["chunks"]),
                "text_sha256": doc["text_sha256"],
            }
        )
    rows.sort(key=lambda r: (r["file_sha256"], r["text_sha256"], r["chunks"]))
    return sha256_bytes(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def load_manifest(dataset_dir: Path) -> dict[str, Any]:
    path = dataset_dir / MANIFEST_NAME
    if not path.exists():
        raise FileNotFoundError(path)
    return json.loads(path.read_text(encoding="utf-8"))


def dataset_files(manifest: Mapping[str, Any]) -> dict[str, str]:
    files: dict[str, str] = {}
    for role in ("scored", "tuning", "diagnostic", "held_out"):
        files.update(manifest.get(role) or {})
    return files


def eligible_counts(items: Sequence[KitItem], *, lookup: bool) -> dict[str, int]:
    hy = [i for i in items if i.language == HEADLINE_LANGUAGE]
    scored = [i for i in hy if not (lookup and i.task == "continuation")]
    return {
        "rows": len(items),
        "hy": len(hy),
        "eligible": len(scored),
        "continuation": sum(i.task == "continuation" for i in items),
        "out_of_scope_language": sum(i.language != HEADLINE_LANGUAGE for i in items),
    }


def duplicate_ids(items: Sequence[KitItem]) -> list[str]:
    counts = Counter(i.id for i in items)
    return sorted(i for i, n in counts.items() if n > 1)


def exact_duplicate_questions(items: Sequence[KitItem]) -> list[list[str]]:
    groups: dict[str, list[str]] = defaultdict(list)
    for item in items:
        groups[normalize_question(item.question)].append(item.id)
    return [sorted(ids) for ids in groups.values() if len(ids) > 1]


def near_duplicate_questions(items: Sequence[KitItem], threshold: float = NEAR_DUP) -> list[tuple[str, str, float]]:
    tokenized = [(item.id, question_tokens(item.question)) for item in items]
    found: list[tuple[str, str, float]] = []
    for i, (id_a, tok_a) in enumerate(tokenized):
        for id_b, tok_b in tokenized[i + 1 :]:
            score = jaccard(tok_a, tok_b)
            if score >= threshold:
                found.append((id_a, id_b, round(score, 3)))
    return found


def review_status_issues(dataset_dir: Path, filename: str, items: Sequence[KitItem]) -> list[str]:
    sidecar = {
        "scenarios.jsonl": "scenarios.review.jsonl",
        "fresh_client.jsonl": "fresh_client.review.jsonl",
    }.get(filename)
    if sidecar is None:
        return []
    path = dataset_dir / sidecar
    if not path.exists():
        return [f"missing review sidecar {sidecar}"]
    reviewed = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            reviewed[row["id"]] = row.get("review_status")
    issues = []
    for item in items:
        if item.language != HEADLINE_LANGUAGE:
            continue
        status = reviewed.get(item.id)
        if status is None:
            issues.append(f"{item.id}: missing review")
        elif status == "quarantined":
            issues.append(f"{item.id}: review still quarantined")
    return issues


def missing_critical_errors(items: Sequence[KitItem]) -> list[str]:
    missing = []
    for item in items:
        if item.language != HEADLINE_LANGUAGE:
            continue
        high = item.task in HIGH_RISK_TASKS or item.behavior == "abstain"
        if high and not item.critical_error.strip():
            missing.append(item.id)
    return missing


def overlap_report(
    named_items: Mapping[str, Sequence[KitItem]],
) -> dict[str, Any]:
    """Intentional lookup subsets may share ids with lookup.jsonl. Other id overlap is leakage."""
    names = list(named_items)
    id_sets = {name: {i.id for i in items} for name, items in named_items.items()}
    q_sets = {name: {normalize_question(i.question) for i in items} for name, items in named_items.items()}
    unexpected_ids: list[dict[str, Any]] = []
    unexpected_questions: list[dict[str, Any]] = []
    intentional: list[dict[str, Any]] = []
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            shared_ids = sorted(id_sets[a] & id_sets[b])
            shared_q = sorted(q_sets[a] & q_sets[b])
            lookup_files = INTENTIONAL_LOOKUP_SUBSETS | {"lookup.jsonl"}
            lookup_subset = a in lookup_files and b in lookup_files
            row = {"a": a, "b": b, "shared_ids": len(shared_ids), "shared_questions": len(shared_q)}
            if lookup_subset:
                intentional.append(row)
                continue
            if shared_ids:
                unexpected_ids.append({**row, "ids": shared_ids[:20]})
            if shared_q:
                unexpected_questions.append({**row, "n": len(shared_q)})
    return {
        "intentional_lookup_subsets": intentional,
        "unexpected_id_overlap": unexpected_ids,
        "unexpected_question_overlap": unexpected_questions,
    }


def quote_coverage_failures(
    items: Sequence[KitItem],
    published_for_hash: Mapping[str, set[UUID]],
    texts_for_doc: Mapping[UUID, Sequence[str]],
) -> list[str]:
    failed = []
    for item in items:
        if item.language != HEADLINE_LANGUAGE or not item.evidence:
            continue
        for evidence in item.evidence:
            docs = set().union(*(published_for_hash.get(h, set()) for h in evidence.file_sha256))
            if not docs:
                failed.append(item.id)
                break
            texts = [text for doc in docs for text in texts_for_doc.get(doc, ())]
            if coverage(evidence.quote, texts) < CHUNK_COVERAGE:
                failed.append(item.id)
                break
    return failed


def build_manifest(
    dataset_dir: Path,
    *,
    published_docs: int,
    chunks: int,
    fingerprint: str,
    processing_fingerprint: str | None = None,
) -> dict[str, Any]:
    files = {
        "scenarios.jsonl": "scored",
        "lookup_sample.jsonl": "scored",
        "fresh_client.jsonl": "held_out",
        "fresh_lookup.jsonl": "held_out",
        "tune_lookup.jsonl": "tuning",
        "lookup.jsonl": "diagnostic",
        "lookup_500.jsonl": "diagnostic",
    }
    datasets = {}
    for name, role in files.items():
        path = dataset_dir / name
        items = load_items(path)
        lookup = items[0].suite == "lookup" if items else name != "scenarios.jsonl"
        datasets[name] = {
            "role": role,
            "sha256": sha256_file(path),
            **eligible_counts(items, lookup=lookup),
        }
    quarantine = dataset_dir / "quarantine.jsonl"
    return {
        "schema_version": SCHEMA_VERSION,
        "version": "fsm_kit_v1.2",
        "corpus": "pdf_examples/FSM-docs",
        "corpus_fingerprint": fingerprint,
        "processing_fingerprint": processing_fingerprint,
        "published_docs": published_docs,
        "chunks": chunks,
        "headline_language": HEADLINE_LANGUAGE,
        "language_policy": {
            "headline": "hy",
            "diagnostic_only": ["hy-Latn", "ru", "en"],
        },
        "excluded_tasks": ["continuation"],
        "validation": {
            "chunk_coverage": CHUNK_COVERAGE,
            "near_duplicate_jaccard": NEAR_DUP,
        },
        "scored": {
            "scenarios": "scenarios.jsonl",
            "lookup_sample": "lookup_sample.jsonl",
        },
        "held_out": {
            "fresh_client": "fresh_client.jsonl",
            "fresh_lookup": "fresh_lookup.jsonl",
        },
        "tuning": {"tune_lookup": "tune_lookup.jsonl"},
        "diagnostic": {
            "lookup": "lookup.jsonl",
            "lookup_500": "lookup_500.jsonl",
        },
        "quarantine": "quarantine.jsonl",
        "quarantine_sha256": sha256_file(quarantine) if quarantine.exists() else sha256_bytes(b""),
        "datasets": datasets,
        "notes": {
            "fresh_lookup": (
                "120 lookup rows disjoint from lookup_sample and tune_lookup; "
                "every row is also in lookup.jsonl"
            ),
            "fresh_client": "held-out client questions; do not tune on this file",
            "lookup": "search diagnostic, not client answer quality",
        },
    }


def compare_manifest(stored: Mapping[str, Any], live: Mapping[str, Any]) -> list[str]:
    issues = []
    for key in (
        "schema_version",
        "corpus_fingerprint",
        "published_docs",
        "chunks",
        "headline_language",
        "quarantine_sha256",
    ):
        if stored.get(key) != live.get(key):
            issues.append(f"manifest {key} differs")
    stored_ds = stored.get("datasets") or {}
    live_ds = live.get("datasets") or {}
    for name, live_row in live_ds.items():
        stored_row = stored_ds.get(name) or {}
        if stored_row.get("sha256") != live_row.get("sha256"):
            issues.append(f"dataset fingerprint differs: {name}")
        if stored_row.get("eligible") != live_row.get("eligible"):
            issues.append(f"eligible count differs: {name}")
    return issues


def load_corpus_snapshot(username: str) -> dict[str, Any]:
    """Published corpus facts for fingerprinting. Does not call the embedding service."""
    from sqlalchemy import text

    from adapters.wiring import Container
    from api.cli import _principal

    container = Container()
    principal = _principal(container, username)
    documents: list[dict[str, Any]] = []
    published_for_hash: dict[str, set[UUID]] = {}
    texts_for_doc: dict[UUID, list[str]] = {}
    with container.engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT d.id AS document_id, v.checksum_sha256 "
                "FROM documents d "
                "JOIN document_versions v ON v.id = d.current_version_id "
                "WHERE d.workspace_id = :ws AND d.deleted_at IS NULL AND v.index_status = 'published' "
                "ORDER BY v.checksum_sha256, d.id"
            ),
            {"ws": principal.workspace_id},
        ).all()
        for row in rows:
            published_for_hash.setdefault(row.checksum_sha256, set()).add(row.document_id)
        doc_ids = [row.document_id for row in rows]
        chunks = []
        if doc_ids:
            chunks = conn.execute(
                text(
                    "SELECT d.id AS document_id, c.ordinal, c.raw_text "
                    "FROM chunks c "
                    "JOIN documents d ON d.current_version_id = c.version_id "
                    "WHERE d.id = ANY(CAST(:ids AS uuid[])) "
                    "ORDER BY d.id, c.ordinal"
                ),
                {"ids": [str(i) for i in doc_ids]},
            ).all()
        by_doc: dict[UUID, list[str]] = defaultdict(list)
        for chunk in chunks:
            by_doc[chunk.document_id].append(chunk.raw_text)
            texts_for_doc.setdefault(chunk.document_id, []).append(chunk.raw_text)
        hash_by_doc = {row.document_id: row.checksum_sha256 for row in rows}
        for doc_id, texts in by_doc.items():
            documents.append(
                {
                    "file_sha256": hash_by_doc[doc_id],
                    "chunks": len(texts),
                    "text_sha256": chunk_digest(texts),
                }
            )
        qdrant: dict[str, Any] = {"dense_points": None, "lexical_points": None, "synced": None}
        try:
            with container.uow() as uow:
                workspace = uow.workspaces.get(principal.workspace_id)
                profile = (
                    uow.profiles.get(workspace.active_embedding_profile_id)
                    if workspace is not None and workspace.active_embedding_profile_id is not None
                    else None
                )
            dense_points = None
            lexical_points = None
            dense_name = None
            lexical_name = None
            if profile is not None:
                dense_name = profile.collection_name
                dense_points = int(container.vectors.client.get_collection(dense_name).points_count or 0)
            lexical = container.qdrant_lexical
            if lexical is not None:
                lexical_name = lexical.collection
                lexical_points = int(lexical.client.get_collection(lexical_name).points_count or 0)
            published_chunks = sum(len(v) for v in texts_for_doc.values())
            synced = dense_points == published_chunks and (
                lexical_points is None or lexical_points == published_chunks
            )
            qdrant = {
                "dense_collection": dense_name,
                "dense_points": dense_points,
                "lexical_collection": lexical_name,
                "lexical_points": lexical_points,
                "synced": synced,
            }
        except Exception as exc:  # noqa: BLE001 - preflight records the failure, it does not hide it
            qdrant = {"error": type(exc).__name__, "synced": False}
    chunk_count = sum(len(v) for v in texts_for_doc.values())
    processing = None
    try:
        processing = container.processing.fingerprint
    except Exception:  # noqa: BLE001
        processing = None
    return {
        "published_docs": len(rows),
        "chunks": chunk_count,
        "fingerprint": corpus_fingerprint(documents),
        "processing_fingerprint": processing,
        "published_for_hash": published_for_hash,
        "texts_for_doc": texts_for_doc,
        "qdrant": qdrant,
        "documents": documents,
    }


KIT_DIR = Path(__file__).resolve().parent / "datasets" / "fsm_kit_v1"


def preflight(
    dataset: Path,
    *,
    snapshot: Mapping[str, Any],
    manifest: Mapping[str, Any] | None = None,
    diagnostic: bool = False,
    language: str = "hy",
    dataset_dir: Path | None = None,
) -> dict[str, Any]:
    if dataset.name == MANIFEST_NAME:
        raise ValueError("pass a dataset file, not the manifest")
    dataset_dir = dataset_dir or (dataset.parent if (dataset.parent / MANIFEST_NAME).exists() else KIT_DIR)
    items = load_items(dataset)
    stored = manifest or (load_manifest(dataset_dir) if (dataset_dir / MANIFEST_NAME).exists() else None)
    live_manifest = build_manifest(
        dataset_dir,
        published_docs=int(snapshot["published_docs"]),
        chunks=int(snapshot["chunks"]),
        fingerprint=str(snapshot["fingerprint"]),
        processing_fingerprint=snapshot.get("processing_fingerprint"),
    )
    issues: list[str] = []
    warnings: list[str] = []
    if stored is None:
        issues.append("manifest missing")
    else:
        issues.extend(compare_manifest(stored, live_manifest))
        if stored.get("schema_version") != SCHEMA_VERSION:
            issues.append("manifest schema_version is not kit_manifest.v2")

    dups = duplicate_ids(items)
    if dups:
        issues.append(f"duplicate question ids: {dups[:10]}")
    exact = exact_duplicate_questions(items)
    if exact:
        issues.append(f"exact duplicate questions: {exact[:5]}")

    quarantined = load_quarantine(dataset)
    scored = scored_items(
        items,
        language=language,
        quarantined=quarantined,
        skip_continuation=any(item.suite == "lookup" for item in items),
    )
    validation = validate_items(
        scored,
        published_for_hash=snapshot["published_for_hash"],
        texts_for_doc=snapshot["texts_for_doc"],
        held_out=dataset.name in HELD_OUT_FILES,
    )
    unpublished = [row["id"] for row in validation["items"] if "unpublished" in row["reasons"]]
    missing_quotes = [row["id"] for row in validation["items"] if "quote_missing" in row["reasons"]]
    if unpublished:
        issues.append(f"unpublished evidence: {unpublished[:10]}")
    if missing_quotes:
        issues.append(f"quote coverage below {CHUNK_COVERAGE}: {missing_quotes[:10]}")

    missing_critical = missing_critical_errors(scored)
    if missing_critical and dataset.name in {"scenarios.jsonl", "fresh_client.jsonl"}:
        issues.append(f"high-risk items missing critical_error: {missing_critical}")

    review_issues = review_status_issues(dataset_dir, dataset.name, items)
    if review_issues:
        issues.append(f"review sidecar: {review_issues[:8]}")

    named = {}
    for name in (live_manifest.get("datasets") or {}):
        path = dataset_dir / name
        if path.exists():
            named[name] = load_items(path)
    overlaps = overlap_report(named)
    if overlaps["unexpected_id_overlap"] or overlaps["unexpected_question_overlap"]:
        issues.append("unexpected dataset overlap")

    qdrant = snapshot.get("qdrant") or {}
    if qdrant.get("synced") is False:
        issues.append("PostgreSQL published chunks and dense index counts differ")
    elif qdrant.get("error"):
        warnings.append(f"index sync check unavailable: {qdrant['error']}")

    near = near_duplicate_questions(scored)
    if near:
        warnings.append(f"near-duplicate questions: {len(near)}")

    blocking = list(issues)
    if diagnostic:
        warnings.extend(blocking)
        blocking = []
    return {
        "ok": not blocking,
        "diagnostic": diagnostic,
        "dataset": dataset.name,
        "eligible": len(scored),
        "issues": issues,
        "blocking": blocking,
        "warnings": warnings,
        "overlaps": overlaps,
        "validation_ok": validation["ok"],
        "validation_n": validation["n"],
        "corpus_fingerprint": snapshot["fingerprint"],
        "published_docs": snapshot["published_docs"],
        "chunks": snapshot["chunks"],
        "qdrant": {k: v for k, v in qdrant.items() if k != "error" or v},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset-dir", default="evaluation/datasets/fsm_kit_v1")
    parser.add_argument("--dataset")
    parser.add_argument("--username", default="manager")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--diagnostic", action="store_true")
    parser.add_argument("--out")
    args = parser.parse_args(argv)

    dataset_dir = Path(args.dataset_dir)
    snapshot = load_corpus_snapshot(args.username)
    live = build_manifest(
        dataset_dir,
        published_docs=snapshot["published_docs"],
        chunks=snapshot["chunks"],
        fingerprint=snapshot["fingerprint"],
        processing_fingerprint=snapshot.get("processing_fingerprint"),
    )
    if args.write:
        payload = json.dumps(live, ensure_ascii=False, indent=2) + "\n"
        (dataset_dir / MANIFEST_NAME).write_text(payload, encoding="utf-8")
        print(f"wrote {dataset_dir / MANIFEST_NAME}")
        print(f"corpus {live['corpus_fingerprint']} docs {live['published_docs']} chunks {live['chunks']}")

    report: dict[str, Any] = {"manifest": live, "qdrant": snapshot["qdrant"]}
    exit_code = 0
    if args.check:
        dataset = Path(args.dataset) if args.dataset else dataset_dir / "scenarios.jsonl"
        report = preflight(
            dataset,
            snapshot=snapshot,
            manifest=live if args.write else None,
            diagnostic=args.diagnostic,
        )
        print(f"{dataset.name}: {'ok' if report['ok'] else 'BLOCKED'} eligible {report['eligible']}")
        for issue in report["issues"]:
            print(f"  issue: {issue}")
        for warning in report["warnings"]:
            print(f"  warning: {warning}")
        if not report["ok"]:
            exit_code = 1
    if args.out:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    elif not args.write and not args.check:
        summary = {k: live[k] for k in ("schema_version", "corpus_fingerprint", "published_docs", "chunks")}
        print(json.dumps(summary, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
