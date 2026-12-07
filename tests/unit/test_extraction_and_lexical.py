import pytest

from adapters.db.lexical import PostgresLexicalIndex
from adapters.extract_pdf import _classify_line, _parse_tsv, assess_native_text
from domain.models import BlockKind, PageMethod

GOOD = "Սույն օրենքը կարգավորում է ավտոտրանսպորտային միջոցների օգտագործման հետևանքով " * 3


@pytest.mark.parametrize(
    "text, ink, expected",
    [
        (GOOD, 0.1, PageMethod.NATIVE),
        ("", 0.0, PageMethod.EMPTY),
        ("", 0.2, PageMethod.OCR),  # scanned page: ink but no text layer
        ("", 0.003, PageMethod.OCR),  # sparse scanned page (a few short lines) must still be OCR'd
        ("", 0.0001, PageMethod.EMPTY),
        ("²ÛëÇ Ñ³Ù³ñ ûñ»ÝùÁ ³í»ÉÇ ÉáõÛë" * 5, 0.1, PageMethod.OCR),  # ArmSCII legacy font garbage
        ("\ufffd" * 50 + GOOD, 0.1, PageMethod.OCR),
        ("12 345 678 910 1112 1314 1516 1718 1920 2122 2324 2526", 0.05, PageMethod.NATIVE),  # numeric page is legit
    ],
)
def test_native_text_routing(text, ink, expected):
    route, quality, _ = assess_native_text(text, ink, min_chars=40)
    assert route is expected
    assert "armenian_ratio" in quality


def test_heading_classification():
    assert _classify_line("Հոդված 12. Ապահովագրական գումարը") == (BlockKind.HEADING, 2)
    assert _classify_line("Գ Լ ՈՒ Խ 3")[0] is BlockKind.HEADING
    assert _classify_line("1) ավտոտրանսպորտային միջոցների")[0] is BlockKind.LIST_ITEM
    assert _classify_line("Սովորական պարբերություն է։")[0] is BlockKind.PARAGRAPH


def test_tesseract_tsv_parsing_groups_paragraphs_and_confidence():
    tsv = (
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n"
        "5\t1\t1\t1\t1\t1\t0\t0\t1\t1\t95.0\tԱռաջին\n"
        "5\t1\t1\t1\t1\t2\t0\t0\t1\t1\t91.0\tտող։\n"
        "4\t1\t1\t1\t2\t0\t0\t0\t1\t1\t-1\t\n"
        "5\t1\t2\t1\t1\t1\t0\t0\t1\t1\t80.0\tԵրկրորդ\n"
    )
    paragraphs, conf = _parse_tsv(tsv)
    assert paragraphs == ["Առաջին տող։", "Երկրորդ"]
    assert conf == [95.0, 91.0, 80.0]


def test_lexical_analysis_keeps_references_and_adds_prefix_terms():
    idx = PostgresLexicalIndex(engine=None)  # analysis does not touch the database
    a = idx.analyze("Ի՞նչ է ասում ՀՕ-63-Ն օրենքը ապահովագրության մասին «պարտադիր ապահովագրություն»")
    assert "հօ-63-ն" in a["refs"]
    assert "պարտադիր ապահովագրություն" in a["refs"]
    assert "'ապահովագրության'" in a["fts"]
    assert any(t.startswith("'ապահովագր") and t.endswith(":*") for t in a["fts"])
    assert "'մասին'" not in a["fts"]  # stopword


def test_trigram_branch_can_be_disabled():
    question = "How many claims did natural persons file against money transfer organizations?"
    assert PostgresLexicalIndex(engine=None).analyze(question)["trigram"]
    off = PostgresLexicalIndex(engine=None, trigram_words=0).analyze(question)
    assert off["trigram"] == []
    assert off["fts"]  # full-text terms are unaffected


def test_lexical_search_requires_scope_object():
    from domain.errors import ScopeMissing

    with pytest.raises(ScopeMissing):
        PostgresLexicalIndex(engine=None).search({"workspace_id": "x"}, "q", 5)  # type: ignore[arg-type]
