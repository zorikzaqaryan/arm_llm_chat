"""The FSM evaluation kit: item schema, conversion from the original kit, and evidence matching.

The kit (written by another LLM from the same documents, no legal sign-off) has two suites that must never
be pooled: `scenario` (72 realistic questions with required points and a critical error) and `lookup` (2,800
extractive checks with strong word overlap, good for measuring search).

Documents are identified by file SHA-256, so the datasets survive a re-import: document ids are resolved at
run time from PostgreSQL, and a duplicate file or duplicate text resolves to the document that is indexed.

    .venv/bin/python -m evaluation.kit --kit <FSM-Eval-Kit folder> --out evaluation/datasets/fsm_kit_v1
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from evaluation.qa_common import norm_numbers

CHUNK_COVERAGE = 0.5  # share of the quote a single chunk must contain to count as an evidence hit
PROMPT_COVERAGE = 0.7  # share of the quote all chunks in the prompt must contain together
# Lookup rows for paid generation runs: rows per topic, at most one per document while enough remain.
SAMPLE = {"precedent": 60, "regulation": 36, "business_practice": 12, "law": 12}
SAMPLE_SKIP_TASKS = {"continuation"}  # "how does this sentence continue": not a question a client asks


class KitEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    doc_id: str
    source: str
    unit: Literal["page", "paragraph"]
    number: int
    quote: str
    file_sha256: list[str] = Field(description="the file and every same-text copy of it")


class KitItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    suite: Literal["scenario", "lookup"]
    topic: str
    task: str
    language: Literal["hy", "hy-Latn", "ru"]
    behavior: Literal["answer", "clarify", "abstain"]
    question: str
    expected_answer: str
    required_points: list[str]
    critical_error: str = ""
    evidence: list[KitEvidence]
    family: str
    variant_of: str | None = Field(default=None, description="same question in Russian or Latin script")
    reference_type: str


def load_items(path: Path) -> list[KitItem]:
    return [KitItem.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


# --------------------------------------------------------------------------- evidence matching

_WORD = re.compile(r"\w+")


def shingles(text: str, n: int = 3) -> set[tuple[str, ...]]:
    words = _WORD.findall(norm_numbers(text))
    n = min(n, len(words))
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)} if words else set()


def coverage(quote: str, texts: Iterable[str]) -> float:
    """Share of the quote's word triples found in the texts (robust to line breaks and OCR slips)."""
    wanted = shingles(quote)
    if not wanted:
        return 0.0
    n = len(next(iter(wanted)))
    found: set[tuple[str, ...]] = set()
    for text in texts:
        found |= wanted & shingles(text, n)
    return len(found) / len(wanted)


def is_hit(quote: str, text: str) -> bool:
    """The chunk holds at least half of the quote, or is itself a substantial piece of a longer quote."""
    if coverage(quote, [text]) >= CHUNK_COVERAGE:
        return True
    own, wanted = shingles(text), shingles(quote)
    shared = len(own & wanted)
    return shared >= 8 and shared / len(own) >= CHUNK_COVERAGE


# --------------------------------------------------------------------------- conversion


def stratified(items: Sequence[KitItem], per_topic: Mapping[str, int]) -> list[KitItem]:
    """Deterministic sample: fixed count per topic, spread over documents and tasks."""
    by_topic: dict[str, list[KitItem]] = defaultdict(list)
    for item in sorted(items, key=lambda i: hashlib.sha256(i.id.encode()).hexdigest()):
        if item.task not in SAMPLE_SKIP_TASKS:
            by_topic[item.topic].append(item)
    out: list[KitItem] = []
    for topic, wanted in per_topic.items():
        docs: Counter[str] = Counter()
        tasks: Counter[str] = Counter()
        pool = by_topic[topic]
        for _ in range(min(wanted, len(pool))):
            best = min(pool, key=lambda i: (docs[i.evidence[0].doc_id], tasks[i.task]))
            pool.remove(best)
            docs[best.evidence[0].doc_id] += 1
            tasks[best.task] += 1
            out.append(best)
    return sorted(out, key=lambda i: i.id)


def convert(kit: Path) -> dict[str, list[KitItem]]:
    def rows(name: str) -> list[dict[str, Any]]:
        return [json.loads(x) for x in (kit / name).read_text(encoding="utf-8").splitlines() if x.strip()]

    manifest = {m["doc_id"]: m for m in rows("manifest.jsonl")}
    hashes = {doc: [manifest[a]["sha256"] for a in m["aliases"]] for doc, m in manifest.items()}

    def item(row: dict[str, Any]) -> KitItem:
        for ev in row["evidence"]:
            ev["file_sha256"] = hashes[ev["doc_id"]]
        return KitItem.model_validate(row)

    lookup = [item(r) for r in rows("lookup.jsonl")]
    return {
        "scenarios": [item(r) for r in rows("scenarios.jsonl")],
        "lookup": lookup,
        "lookup_sample": stratified(lookup, SAMPLE),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--kit", required=True)
    p.add_argument("--out", required=True)
    args = p.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, items in convert(Path(args.kit)).items():
        (out / f"{name}.jsonl").write_text("".join(i.model_dump_json() + "\n" for i in items), encoding="utf-8")
        print(name, len(items), dict(Counter(i.topic for i in items)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
