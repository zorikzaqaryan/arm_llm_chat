import uuid

from evaluation.qa_common import contains, mrr, numeric_facts_present, pick_chunks, recall_at, slug, split_for
from evaluation.qa_evaluate import _outcome, summarize
from evaluation.schema import EvalItem

from domain.records import ChunkRecord


def _chunk(ordinal: int, tokens: int) -> ChunkRecord:
    return ChunkRecord(uuid.uuid4(), uuid.uuid4(), ordinal, "p", (), f"text {ordinal}", (1,), (), tokens, 0)


def _item(**kw: object) -> EvalItem:
    return EvalItem(id="x", question="q", knowledge_bases=["KB"], **kw)  # type: ignore[arg-type]


def test_contains_ignores_case_whitespace_and_digit_grouping():
    passage = "In March the Office\nreceived 1,706 claim statements and paid 102 461 170 AMD."
    assert contains(passage, "office received 1706 claim")
    assert contains(passage, "102,461,170 AMD")
    assert not contains(passage, "1,707 claim")
    assert not contains(passage, "")


def test_numeric_facts_compare_numbers_only_across_languages():
    facts = ["Against money transfer organizations; Natural person: 51", "102,461,170 AMD"]
    assert numeric_facts_present(facts, "Ներկայացվել է 51 դիմում, փոխհատուցվել է 102 461 170 դրամ։") is True
    assert numeric_facts_present(facts, "Ներկայացվել է 15 դիմում։") is False
    assert numeric_facts_present(["կնքման օրվանից"], "ցանկացած") is None


def test_pick_chunks_spreads_and_skips_short_chunks():
    chunks = [_chunk(i, 20 if i % 2 else 200) for i in range(10)]
    picked = pick_chunks(chunks, 2, min_tokens=80)
    assert [c.ordinal for c in picked] == [2, 6]
    assert all(c.token_count >= 80 for c in picked)
    tiny = [_chunk(0, 10), _chunk(1, 30)]
    assert [c.ordinal for c in pick_chunks(tiny, 2, min_tokens=80)] == [1]  # longest fallback
    assert pick_chunks([], 2, min_tokens=80) == []


def test_ids_and_splits_are_deterministic():
    assert slug("March 2022.pdf") == slug("March 2022.pdf")
    assert slug("March 2022.pdf") != slug("March 2023.pdf")
    assert slug("March 2022.pdf").startswith("march-2022-")
    assert split_for("a", 0.3) == split_for("a", 0.3)
    assert {split_for(str(i), 0.3) for i in range(50)} == {"tuning", "heldout"}


def test_rank_metrics():
    ranks = [1, 3, None, 12]
    assert recall_at(ranks, 1) == 0.25
    assert recall_at(ranks, 10) == 0.5
    assert mrr(ranks) == round((1 + 1 / 3 + 1 / 12) / 4, 3)


def test_outcome_scoring():
    answerable, oos = _item(), _item(expect_abstention=True)
    assert _outcome(answerable, "answered", {"correctness": "correct"}) == ("correct", 1.0)
    assert _outcome(answerable, "answered", {"correctness": "partially_correct"}) == ("partially_correct", 0.5)
    assert _outcome(answerable, "insufficient_evidence", None) == ("false_abstention", 0.0)
    assert _outcome(answerable, "answered", None) == ("unjudged", None)
    assert _outcome(oos, "insufficient_evidence", None) == ("correct_abstention", 1.0)
    assert _outcome(oos, "answered", None) == ("answered_out_of_scope", 0.0)


def _row(rid: str, outcome: str, score: float | None, status: str = "answered", rank: int | None = 1, **kw: object):
    retrieval = {v: {"evidence_rank": rank, "document_rank": rank} for v in ("dense", "lexical", "hybrid")}
    return {
        "id": rid,
        "document": "D",
        "knowledge_bases": ["KB"],
        "language": "hy",
        "category": "number",
        "split": "tuning",
        "expect_abstention": False,
        "status": status,
        "outcome": outcome,
        "score": score,
        "retrieval": retrieval,
        "seconds": 2.0,
        "judge": {"faithfulness": "faithful", "language": "good"} if status == "answered" else None,
        **kw,
    }


def test_summarize_separates_errors_and_abstentions():
    rows = [
        _row("a", "correct", 1.0, cites_source_document=True),
        _row("b", "partially_correct", 0.5, cites_source_document=False),
        _row("c", "false_abstention", 0.0, status="insufficient_evidence", rank=None),
        {**_row("d", "correct_abstention", 1.0, status="insufficient_evidence"), "expect_abstention": True},
        {**_row("e", "error", None, status="error"), "retrieval": None},
    ]
    s = summarize(rows)
    o = s["overall"]
    assert o["n_answerable"] == 3
    assert o["accuracy"] == 0.5
    assert o["strict_accuracy"] == 0.333
    assert o["false_abstention_rate"] == 0.333
    assert o["correct_abstention_rate"] == 1.0
    assert o["infrastructure_errors"] == 1
    assert o["cites_source_document_rate"] == 0.5
    assert s["retrieval"]["hybrid"]["evidence"]["recall@1"] == 0.667
    assert s["outcomes"]["error"] == 1
