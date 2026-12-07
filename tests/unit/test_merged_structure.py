from adapters.extract_pdf import split_merged_structure
from domain.models import BlockKind


def test_article_heading_merged_with_numbered_body_is_split():
    text = (
        "Հոդված 2. Պայմանագրի ժամկետը 1. Պայմանագրի նվազագույն ժամկետը մեկ տարի է։ "
        "2. Ապահովագրավճարը վճարվում է տասը աշխատանքային օրվա ընթացքում։"
    )
    parts = split_merged_structure(text)
    assert parts[0] == (BlockKind.HEADING, 2, "Հոդված 2. Պայմանագրի ժամկետը")
    assert [p[2] for p in parts[1:]] == [
        "1. Պայմանագրի նվազագույն ժամկետը մեկ տարի է։",
        "2. Ապահովագրավճարը վճարվում է տասը աշխատանքային օրվա ընթացքում։",
    ]


def test_chapter_article_and_body_in_one_block():
    text = "ԳԼՈՒԽ 1 ԸՆԴՀԱՆՈՒՐ ԴՐՈՒՅԹՆԵՐ Հոդված 1. Պայմանագրի առարկան 1. Սույն պայմանագրով կողմերը համաձայնում են։"
    kinds = [(k, lvl) for k, lvl, _ in split_merged_structure(text)]
    assert kinds[:2] == [(BlockKind.HEADING, 1), (BlockKind.HEADING, 2)]
    assert split_merged_structure(text)[0][2] == "ԳԼՈՒԽ 1 ԸՆԴՀԱՆՈՒՐ ԴՐՈՒՅԹՆԵՐ"


def test_cross_reference_to_article_inside_sentence_is_not_a_heading():
    text = "Սույն օրենքի 20-րդ հոդվածի 2-րդ մասով նախատեսված դիմումը ստանալուց հետո ընկերությունը որոշում է ընդունում։"
    assert [k for k, _, _ in split_merged_structure(text)] == [BlockKind.PARAGRAPH]
