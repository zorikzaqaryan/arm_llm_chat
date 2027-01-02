"""Check FSM kit items against the live corpus before a scored run.

Prints ids, reasons, and counts. Does not print quotes, answers, or document text.

    PYTHONPATH=. python -m evaluation.kit_validate --dataset evaluation/datasets/fsm_kit_v1/lookup_sample.jsonl
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from uuid import UUID

from evaluation.kit import CHUNK_COVERAGE, KitItem, coverage, load_items

HEADLINE_LANGUAGE = "hy"
HELD_OUT_FILES = {"fresh_client.jsonl", "fresh_lookup.jsonl"}
BLOCKING = ("unpublished", "quote_missing", "language_out_of_scope")


def classify_item(
    item: KitItem,
    *,
    published_for_hash: Mapping[str, set[UUID]],
    texts_for_doc: Mapping[UUID, Sequence[str]],
    held_out: bool = False,
) -> dict[str, Any]:
    """Reasons for one item. ``ok`` is false when a blocking reason is present."""
    reasons: list[str] = []
    if item.language != HEADLINE_LANGUAGE:
        reasons.append("language_out_of_scope")
    if item.task == "continuation":
        reasons.append("continuation")
    if held_out:
        reasons.append("held_out")

    unpublished = False
    quote_missing = False
    coverages: list[float] = []
    if item.evidence:
        for evidence in item.evidence:
            docs = set().union(*(published_for_hash.get(h, set()) for h in evidence.file_sha256))
            if not docs:
                unpublished = True
                continue
            texts = [text for doc in docs for text in texts_for_doc.get(doc, ())]
            cov = coverage(evidence.quote, texts)
            coverages.append(round(cov, 3))
            if cov < CHUNK_COVERAGE:
                quote_missing = True
        if unpublished:
            reasons.append("unpublished")
        elif quote_missing:
            reasons.append("quote_missing")

    blocking = [r for r in reasons if r in BLOCKING]
    return {
        "id": item.id,
        "ok": not blocking,
        "reasons": reasons,
        "language": item.language,
        "task": item.task,
        "behavior": item.behavior,
        "quote_coverage": coverages,
    }


def scored_items(
    items: Sequence[KitItem],
    *,
    language: str = "hy",
    quarantined: Mapping[str, object] | None = None,
    include_quarantine: bool = False,
    skip_continuation: bool = False,
) -> list[KitItem]:
    """Headline slice: Armenian letters, and not quarantined unless asked."""
    blocked = set() if include_quarantine or not quarantined else set(quarantined)
    return [
        item
        for item in items
        if (language == "all" or item.language == language)
        and item.id not in blocked
        and not (skip_continuation and item.task == "continuation")
    ]


def load_quarantine(dataset: Path) -> dict[str, dict[str, str]]:
    """Quarantine rows next to the dataset. Empty when the sidecar is absent."""
    path = dataset.parent / "quarantine.jsonl"
    if not path.exists():
        return {}
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            rows[row["id"]] = row
    return rows


def validate_items(
    items: Sequence[KitItem],
    *,
    published_for_hash: Mapping[str, set[UUID]],
    texts_for_doc: Mapping[UUID, Sequence[str]],
    held_out: bool = False,
) -> dict[str, Any]:
    rows = [
        classify_item(
            item,
            published_for_hash=published_for_hash,
            texts_for_doc=texts_for_doc,
            held_out=held_out,
        )
        for item in items
    ]
    counts = Counter(reason for row in rows for reason in row["reasons"])
    return {
        "n": len(rows),
        "ok": sum(1 for row in rows if row["ok"]),
        "counts": dict(counts),
        "items": rows,
    }


def load_corpus(username: str) -> tuple[dict[str, set[UUID]], dict[UUID, list[str]]]:
    """Published document ids by file hash, and published chunk texts by document id."""
    from sqlalchemy import text

    from adapters.wiring import Container
    from api.cli import _principal

    container = Container()
    principal = _principal(container, username)
    published_for_hash: dict[str, set[UUID]] = {}
    texts_for_doc: dict[UUID, list[str]] = {}
    with container.engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT v.checksum_sha256, COALESCE(v.duplicate_of_document_id, v.document_id) AS document_id, "
                "pub.index_status "
                "FROM document_versions v "
                "JOIN documents d ON d.id = v.document_id "
                "JOIN documents pd ON pd.id = COALESCE(v.duplicate_of_document_id, v.document_id) "
                "JOIN document_versions pub ON pub.id = pd.current_version_id "
                "WHERE d.workspace_id = :ws AND d.deleted_at IS NULL AND pd.deleted_at IS NULL"
            ),
            {"ws": principal.workspace_id},
        ).all()
        for row in rows:
            if row.index_status != "published":
                continue
            published_for_hash.setdefault(row.checksum_sha256, set()).add(row.document_id)
        doc_ids = sorted({doc for docs in published_for_hash.values() for doc in docs})
        if doc_ids:
            chunks = conn.execute(
                text(
                    "SELECT d.id AS document_id, c.raw_text "
                    "FROM chunks c "
                    "JOIN documents d ON d.current_version_id = c.version_id "
                    "WHERE d.id = ANY(CAST(:ids AS uuid[]))"
                ),
                {"ids": [str(i) for i in doc_ids]},
            ).all()
            for chunk in chunks:
                texts_for_doc.setdefault(chunk.document_id, []).append(chunk.raw_text)
    return published_for_hash, texts_for_doc


CorpusLoader = Callable[[str], tuple[dict[str, set[UUID]], dict[UUID, list[str]]]]


def main(argv: list[str] | None = None, corpus_loader: CorpusLoader | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--username", default="manager")
    parser.add_argument("--out")
    args = parser.parse_args(argv)

    dataset = Path(args.dataset)
    items = load_items(dataset)
    loader = corpus_loader or load_corpus
    published_for_hash, texts_for_doc = loader(args.username)
    report = validate_items(
        items,
        published_for_hash=published_for_hash,
        texts_for_doc=texts_for_doc,
        held_out=dataset.name in HELD_OUT_FILES,
    )
    report["dataset"] = str(dataset)
    if args.out:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"{dataset.name}: {report['ok']} ok of {report['n']}")
    for reason, count in sorted(report["counts"].items()):
        print(f"  {reason}: {count}")
    for row in report["items"]:
        blocking = [r for r in row["reasons"] if r in BLOCKING]
        if blocking:
            print(f"  {row['id']}: {', '.join(blocking)}")
    return 0 if report["ok"] == report["n"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
