from pathlib import Path
from uuid import uuid4

from evaluation.kit import KitItem
from evaluation.kit_manifest import (
    build_manifest,
    chunk_digest,
    compare_manifest,
    corpus_fingerprint,
    duplicate_ids,
    eligible_counts,
    exact_duplicate_questions,
    missing_critical_errors,
    overlap_report,
    preflight,
    quote_coverage_failures,
)

QUOTE = "Սպառողն իրավունք ունի միակողմանիորեն լուծելու պայմանագիրը 7 աշխատանքային օրվա ընթացքում առանց պատճառաբանության"


def item(**kw) -> KitItem:
    evidence = {
        "doc_id": "D1",
        "source": "KB/a.pdf",
        "unit": "page",
        "number": 1,
        "quote": QUOTE,
        "file_sha256": ["hash-a"],
    }
    base = {
        "id": "S1",
        "suite": "scenario",
        "topic": "credit",
        "task": "deadline",
        "language": "hy",
        "behavior": "answer",
        "question": "Քանի՞ օր ունի սպառողը",
        "expected_answer": "7",
        "required_points": ["7"],
        "critical_error": "սխալ ժամկետ",
        "evidence": [evidence],
        "family": "S1",
        "reference_type": "authored",
    }
    return KitItem.model_validate({**base, **kw})


def test_corpus_fingerprint_ignores_document_ids_and_detects_chunk_text_changes():
    a = [{"file_sha256": "bbb", "chunks": 1, "text_sha256": chunk_digest(["մեկ"])}]
    b = [{"file_sha256": "aaa", "chunks": 1, "text_sha256": chunk_digest(["մեկ"])}]
    assert corpus_fingerprint(a + b) == corpus_fingerprint(b + a)
    changed = [{"file_sha256": "aaa", "chunks": 1, "text_sha256": chunk_digest(["երկու"])}]
    assert corpus_fingerprint(b) != corpus_fingerprint(changed)


def test_eligible_counts_drop_continuation_and_latin_rows():
    rows = [
        item(id="D1", suite="lookup", task="amount"),
        item(id="D2", suite="lookup", task="continuation"),
        item(id="D3", suite="lookup", task="amount", language="hy-Latn"),
    ]
    counts = eligible_counts(rows, lookup=True)
    assert counts == {"rows": 3, "hy": 2, "eligible": 1, "continuation": 1, "out_of_scope_language": 1}


def test_duplicate_ids_and_questions_are_reported():
    rows = [item(id="S1"), item(id="S1", question="Այլ հարց"), item(id="S2")]
    assert duplicate_ids(rows) == ["S1"]
    twins = [item(id="S1"), item(id="S2", question="Քանի՞ օր ունի սպառողը")]
    assert exact_duplicate_questions(twins) == [["S1", "S2"]]


def test_lookup_subset_overlap_is_intentional_but_fresh_client_overlap_is_not():
    lookup = [item(id="D1-01", suite="lookup", task="amount", question="Գումարը որքա՞ն է")]
    sample = [item(id="D1-01", suite="lookup", task="amount", question="Գումարը որքա՞ն է")]
    client = [item(id="F1", question="Գումարը որքա՞ն է")]
    report = overlap_report(
        {
            "lookup.jsonl": lookup,
            "lookup_sample.jsonl": sample,
            "fresh_client.jsonl": client,
        }
    )
    assert report["intentional_lookup_subsets"]
    assert report["unexpected_question_overlap"]
    subset_overlap = overlap_report(
        {
            "tune_lookup.jsonl": lookup,
            "lookup_500.jsonl": sample,
        }
    )
    assert subset_overlap["intentional_lookup_subsets"]
    assert not subset_overlap["unexpected_id_overlap"]


def test_high_risk_scenario_needs_a_critical_error():
    assert missing_critical_errors([item(critical_error="")]) == ["S1"]
    assert missing_critical_errors([item()]) == []


def test_quote_coverage_failure_uses_published_chunks():
    doc = uuid4()
    failed = quote_coverage_failures(
        [item()],
        published_for_hash={"hash-a": {doc}},
        texts_for_doc={doc: ["Այլ տեքստ"]},
    )
    assert failed == ["S1"]


def test_compare_manifest_detects_fingerprint_drift(tmp_path: Path):
    dataset_dir = tmp_path
    row = item()
    (dataset_dir / "scenarios.jsonl").write_text(row.model_dump_json() + "\n", encoding="utf-8")
    for n, name in enumerate(
        (
            "lookup_sample.jsonl",
            "fresh_client.jsonl",
            "fresh_lookup.jsonl",
            "tune_lookup.jsonl",
            "lookup.jsonl",
            "lookup_500.jsonl",
        ),
        start=1,
    ):
        lookup = name != "fresh_client.jsonl"
        payload = item(
            id=f"D{n}-01" if lookup else "F1",
            suite="lookup" if lookup else "scenario",
            task="amount" if lookup else "client_question",
            question=f"Հարց {name}",
        )
        (dataset_dir / name).write_text(payload.model_dump_json() + "\n", encoding="utf-8")
    (dataset_dir / "quarantine.jsonl").write_text("", encoding="utf-8")
    live = build_manifest(dataset_dir, published_docs=2, chunks=3, fingerprint="abc")
    stored = dict(live)
    stored["corpus_fingerprint"] = "changed"
    issues = compare_manifest(stored, live)
    assert "manifest corpus_fingerprint differs" in issues


def test_preflight_blocks_fingerprint_mismatch_unless_diagnostic(tmp_path: Path):
    dataset_dir = tmp_path
    row = item()
    (dataset_dir / "scenarios.jsonl").write_text(row.model_dump_json() + "\n", encoding="utf-8")
    for n, name in enumerate(
        (
            "lookup_sample.jsonl",
            "fresh_client.jsonl",
            "fresh_lookup.jsonl",
            "tune_lookup.jsonl",
            "lookup.jsonl",
            "lookup_500.jsonl",
        ),
        start=1,
    ):
        lookup = "lookup" in name
        payload = item(
            id=f"D{n}-01" if lookup else "F1",
            suite="lookup" if lookup else "scenario",
            task="amount" if lookup else "procedure",
            question=f"Հարց {name}",
            critical_error="",
        )
        (dataset_dir / name).write_text(payload.model_dump_json() + "\n", encoding="utf-8")
    (dataset_dir / "quarantine.jsonl").write_text("", encoding="utf-8")
    (dataset_dir / "scenarios.review.jsonl").write_text(
        '{"id": "S1", "review_status": "accepted"}\n', encoding="utf-8"
    )
    live = build_manifest(dataset_dir, published_docs=1, chunks=1, fingerprint="live")
    (dataset_dir / "MANIFEST.json").write_text("{}", encoding="utf-8")
    doc = uuid4()
    snapshot = {
        "published_docs": 1,
        "chunks": 1,
        "fingerprint": "live",
        "processing_fingerprint": "proc",
        "published_for_hash": {"hash-a": {doc}},
        "texts_for_doc": {doc: [QUOTE]},
        "qdrant": {"synced": True, "dense_points": 1, "lexical_points": 1},
    }
    stale = dict(live)
    stale["corpus_fingerprint"] = "stale"
    blocked = preflight(dataset_dir / "scenarios.jsonl", snapshot=snapshot, manifest=stale)
    assert not blocked["ok"]
    diagnostic = preflight(
        dataset_dir / "scenarios.jsonl", snapshot=snapshot, manifest=stale, diagnostic=True
    )
    assert diagnostic["ok"]
    assert diagnostic["diagnostic"] is True
