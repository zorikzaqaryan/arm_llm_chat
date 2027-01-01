from uuid import uuid4

from evaluation.kit import KitItem
from evaluation.kit_validate import classify_item, load_quarantine, scored_items, validate_items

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
        "question": "Քանի՞ օր",
        "expected_answer": "7",
        "required_points": ["7"],
        "evidence": [evidence],
        "family": "S1",
        "reference_type": "authored",
    }
    return KitItem.model_validate({**base, **kw})


def test_armenian_item_with_the_quote_in_a_published_chunk_is_ok():
    doc = uuid4()
    row = classify_item(
        item(),
        published_for_hash={"hash-a": {doc}},
        texts_for_doc={doc: [QUOTE]},
    )
    assert row["ok"] and row["reasons"] == []


def test_latin_and_russian_are_out_of_headline_scope():
    doc = uuid4()
    for language in ("hy-Latn", "ru"):
        row = classify_item(
            item(language=language),
            published_for_hash={"hash-a": {doc}},
            texts_for_doc={doc: [QUOTE]},
        )
        assert not row["ok"]
        assert "language_out_of_scope" in row["reasons"]


def test_missing_published_document_is_unpublished_not_quote_missing():
    row = classify_item(item(), published_for_hash={}, texts_for_doc={})
    assert row["reasons"] == ["unpublished"]


def test_quote_absent_from_published_chunks_is_quote_missing():
    doc = uuid4()
    row = classify_item(
        item(),
        published_for_hash={"hash-a": {doc}},
        texts_for_doc={doc: ["Այլ տեքստ, որում այս մեջբերումը չկա։"]},
    )
    assert row["reasons"] == ["quote_missing"]


def test_abstain_without_evidence_can_be_ok():
    row = classify_item(
        item(behavior="abstain", evidence=[]),
        published_for_hash={},
        texts_for_doc={},
    )
    assert row["ok"]


def test_scored_slice_keeps_armenian_letters_and_drops_quarantine():
    rows = [item(id="S1"), item(id="S066", language="hy-Latn"), item(id="S026")]
    kept = scored_items(rows, quarantined={"S026": {}})
    assert [row.id for row in kept] == ["S1"]
    assert [row.id for row in scored_items(rows, language="all", include_quarantine=True)] == ["S1", "S066", "S026"]
    lookup = [item(id="D1-01", suite="lookup", task="continuation"), item(id="D1-02", suite="lookup", task="amount")]
    assert [row.id for row in scored_items(lookup, skip_continuation=True)] == ["D1-02"]


def test_quarantine_sidecar_loads_ids(tmp_path):
    path = tmp_path / "quarantine.jsonl"
    path.write_text('{"id": "D249-05", "reason": "unpublished", "until": "publish:8_05"}\n', encoding="utf-8")
    rows = load_quarantine(tmp_path / "lookup_sample.jsonl")
    assert rows["D249-05"]["reason"] == "unpublished"
    assert load_quarantine(tmp_path / "missing" / "lookup.jsonl") == {}


def test_continuation_and_held_out_are_reported_without_failing_a_good_item():
    doc = uuid4()
    report = validate_items(
        [item(task="continuation")],
        published_for_hash={"hash-a": {doc}},
        texts_for_doc={doc: [QUOTE]},
        held_out=True,
    )
    assert report["ok"] == 1
    assert report["items"][0]["reasons"] == ["continuation", "held_out"]
