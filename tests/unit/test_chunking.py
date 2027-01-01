import pytest

from application.chunking import ArmenianChunker
from domain.errors import PermanentJobError
from domain.models import BlockKind, ExtractedBlock, ExtractedDocument, ExtractedPage, PageMethod
from tests.fakes import FakeTokenizer


def doc(blocks):
    pages = sorted({b.page for b in blocks if b.page})
    return ExtractedDocument(
        mime_type="application/pdf",
        pages=tuple(ExtractedPage(p, PageMethod.NATIVE, "") for p in pages),
        blocks=tuple(blocks),
        engine={},
    )


def para(text, page, anchor, path=("Հոդված 1",)):
    return ExtractedBlock(BlockKind.PARAGRAPH, text, page, anchor, path)


def chunker(target=40, overlap=8, max_tokens=60):
    return ArmenianChunker(FakeTokenizer(max_tokens=max_tokens), target_tokens=target, overlap_tokens=overlap)


SENT = "Ապահովագրողը պարտավոր է վճարել հատուցումը տասը աշխատանքային օրվա ընթացքում։"


def test_no_chunk_exceeds_effective_limit_including_header():
    long_text = " ".join([SENT] * 30)
    drafts = chunker().split(doc([para(long_text, 1, "p1.b1")]), title="Շատ երկար վերնագիր " * 3)
    tok = FakeTokenizer(60)
    assert drafts
    assert all(tok.count("passage", [d.retrieval_text])[0] <= 60 for d in drafts)
    assert all(d.token_count <= 60 for d in drafts)


def test_single_overlong_sentence_is_split_by_words_not_truncated():
    giant = " ".join(["բառ"] * 200) + "։"
    drafts = chunker().split(doc([para(giant, 1, "p1.b1")]), title="T")
    joined = " ".join(d.raw_text for d in drafts)
    assert joined.count("բառ") >= 200  # nothing dropped
    assert all(d.token_count <= 60 for d in drafts)


def test_page_boundary_sentence_is_merged_and_carries_both_pages():
    blocks = [
        para("Պայմանագիրը լուծվում է, եթե ապահովադիրը", 3, "p3.b9"),
        para("չի վճարում ապահովագրավճարը։", 4, "p4.b1"),
    ]
    drafts = chunker(target=100, max_tokens=200).split(doc(blocks), title="T")
    assert len(drafts) == 1
    assert drafts[0].pages == (3, 4)
    assert "ապահովադիրը չի վճարում" in drafts[0].raw_text


def test_chunks_do_not_cross_sections_and_keep_section_path():
    blocks = [
        ExtractedBlock(BlockKind.HEADING, "Հոդված 1", 1, "p1.b1", ("Հոդված 1",), 2),
        para("Առաջին հոդվածի տեքստը։", 1, "p1.b2", ("Հոդված 1",)),
        ExtractedBlock(BlockKind.HEADING, "Հոդված 2", 1, "p1.b3", ("Հոդված 2",), 2),
        para("Երկրորդ հոդվածի տեքստը։", 1, "p1.b4", ("Հոդված 2",)),
    ]
    drafts = chunker(target=100, max_tokens=200).split(doc(blocks), title="Օրենք")
    assert [d.section_path for d in drafts] == [("Հոդված 1",), ("Հոդված 2",)]
    assert drafts[0].parent_key != drafts[1].parent_key
    assert "Օրենք" in drafts[0].retrieval_text and "Հոդված 1" in drafts[0].retrieval_text
    assert "Օրենք" not in drafts[0].raw_text  # document title is retrieval context, not source text
    assert drafts[0].raw_text.startswith("Հոդված 1")
    assert "Հոդված 2" in drafts[1].raw_text


def test_overlap_is_sentence_level_and_recorded():
    sentences = [f"Նախադասություն համար {i} բավական երկար բառերով։" for i in range(12)]
    drafts = chunker(target=30, overlap=10, max_tokens=60).split(
        doc([para(" ".join(sentences), 1, "p1.b1")]), title="T"
    )
    assert len(drafts) > 1
    second = drafts[1]
    assert second.overlap_chars > 0
    overlap_text = second.raw_text[: second.overlap_chars].strip()
    assert overlap_text.endswith("։")  # a complete sentence, never a fragment
    assert overlap_text in drafts[0].raw_text


def test_table_rows_keep_headers_and_mark_table_chunks():
    table = ExtractedBlock(
        BlockKind.TABLE,
        "",
        2,
        "p2.b1",
        ("Սակագներ",),
        None,
        None,
        {
            "header": ["Տեսակ", "Գումար (դրամ)"],
            "rows": [["Մարդատար", "36 000"], ["Բեռնատար", "52 000"]],
            "caption": "Աղյուսակ 1",
        },
    )
    drafts = chunker(target=100, max_tokens=200).split(doc([table]), title="T")
    assert drafts[0].has_table
    assert "Տեսակ: Բեռնատար; Գումար (դրամ): 52 000" in drafts[0].raw_text
    assert drafts[0].pages == (2,)


def test_verification_rejects_over_limit_chunks():
    c = chunker()
    from domain.models import ChunkDraft

    bad = ChunkDraft(0, (), "k", "x", " ".join(["w"] * 100), "x", (1,), ("a",), 999, 0, "h")
    with pytest.raises(PermanentJobError):
        c._verify([bad])


def test_chunk_fingerprint_depends_on_settings_and_tokenizer():
    assert chunker(target=40).fingerprint != chunker(target=41).fingerprint
