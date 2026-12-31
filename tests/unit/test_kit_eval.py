import json

import pytest
from evaluation import kit_evaluate
from evaluation.kit import KitItem, coverage, is_hit, stratified
from evaluation.kit_compare import paired
from evaluation.kit_evaluate import grade, judge_record, summarize_answers, summarize_retrieval

from application.rag import NO_EVIDENCE_TEXT

QUOTE = "Սպառողն իրավունք ունի միակողմանիորեն լուծելու պայմանագիրը 7 աշխատանքային օրվա ընթացքում առանց պատճառաբանության"


def _item(behavior="answer", **kw):
    ev = {"doc_id": "D1", "source": "KB/a.pdf", "unit": "page", "number": 5, "quote": QUOTE, "file_sha256": ["h"]}
    base = {
        "id": "S1",
        "suite": "scenario",
        "topic": "credit",
        "task": "deadline",
        "language": "hy",
        "behavior": behavior,
        "question": "Քանի՞ օր",
        "expected_answer": "7",
        "required_points": ["7"],
        "evidence": [ev] if behavior == "answer" else [],
        "family": "S1",
        "reference_type": "authored",
    }
    return KitItem.model_validate({**base, **kw})


def _row(**kw):
    base = {"status": "answered", "answer": "7 աշխատանքային օր [S1]", "limitations": [], "citations": []}
    return {**base, "text_is_canned": False, "invalid_output": False, "behavior": "answer", **kw}


class _Judge:
    def __init__(self, **verdict):
        self.verdict = {
            "verdict": "full",
            "critical": False,
            "unsupported": False,
            "citation": "valid",
            "review": False,
            "language": "good",
            **verdict,
        }

    def json_call(self, _system, _user, _schema):
        return self.verdict


class _Ctx:
    judge_system = ""

    def __init__(self, judge):
        self.judge = judge


def test_evidence_matching_survives_line_breaks_and_partial_chunks():
    words = QUOTE.split()
    assert is_hit(QUOTE, "Հոդված 9\n" + "\n".join(words) + "\nայլ տեքստ")
    assert not is_hit(QUOTE, "Սպառողն իրավունք ունի ստանալ տեղեկություն վարկի պայմանների մասին")
    first, second = " ".join(words[:7]), " ".join(words[5:])
    assert coverage(QUOTE, [first]) < 0.7 <= coverage(QUOTE, [first, second])
    assert coverage("", ["x"]) == 0


def test_critical_error_scores_zero_even_with_a_full_verdict():
    row = _row(prompt_coverage=[1.0])
    grade(_Ctx(_Judge(critical=True)), _item(), row)
    assert (row["points"], row["outcome"], row["correct"]) == (0.0, "critical", False)
    assert row["failure_stage"] == "generation"


def test_correct_answer_without_valid_citation_is_not_grounded():
    row = _row()
    grade(_Ctx(_Judge(citation="invalid")), _item(), row)
    assert row["correct"] and not row["grounded"] and row["points"] == 1.0


@pytest.mark.parametrize(("behavior", "points"), [("abstain", 1.0), ("answer", 0.0), ("clarify", 0.0)])
def test_fixed_refusal_is_right_only_when_the_archive_has_no_answer(behavior, points):
    row = _row(status="insufficient_evidence", answer=NO_EVIDENCE_TEXT, text_is_canned=True, prompt_coverage=[0.1])
    grade(_Ctx(None), _item(behavior), row)
    assert row["points"] == points


def test_invalid_model_output_is_never_a_correct_abstention():
    row = _row(status="insufficient_evidence", text_is_canned=True, invalid_output=True)
    grade(_Ctx(None), _item("abstain"), row)
    assert row["points"] == 0.0


def test_judge_is_blind_to_the_model():
    record = json.loads(judge_record(_item(), _row(model="qwen", prompt_tokens=5, seconds=2)))
    assert set(record["candidate"]) == {"status", "answer", "limitations", "citations"}
    assert set(kit_evaluate.JUDGE_SCHEMA["required"]) == set(kit_evaluate.JUDGE_SCHEMA["properties"])


def test_retrieval_summary_needs_every_required_source():
    ranks = {"document_ranks": [1, 2], "evidence_ranks": [1, None]}
    rows = [{"retrieval": {v: ranks for v in ("dense", "lexical", "hybrid")}, "prompt_coverage": [1.0, 0.2]}]
    s = summarize_retrieval(rows)
    assert s["hybrid"]["evidence_recall@5"] == 0.5 and s["hybrid"]["document_recall@5"] == 1.0
    assert s["hybrid"]["all_evidence@10"] == 0 and s["all_evidence_in_prompt"] == 0


def test_answer_summary_ignores_unscored_rows():
    good = {**_row(), "points": 1.0, "correct": True, "grounded": True, "critical": False, "judge": None}
    assert summarize_answers([good, {**good, "points": None}])["n"] == 1


def test_sample_is_deterministic_and_spreads_over_documents():
    items = []
    for d in range(6):
        for n in range(4):
            raw = _item(id=f"D{d}-{n}", topic="law", suite="lookup").model_dump()
            raw["evidence"][0]["doc_id"] = f"D{d}"
            items.append(KitItem.model_validate(raw))
    picked = stratified(items, {"law": 6})
    assert picked == stratified(list(reversed(items)), {"law": 6})
    assert len({i.evidence[0].doc_id for i in picked}) == 6


def test_paired_comparison_counts_only_differences():
    a = {"1": 1.0, "2": 1.0, "3": 0.5, "4": 0.0}
    b = {"1": 0.0, "2": 1.0, "3": 0.0, "5": 1.0}
    assert paired(a, b) == (2, 0, 0.5)
