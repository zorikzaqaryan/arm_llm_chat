from __future__ import annotations

import uuid

import pytest

from application.query_terms import (
    ActRef,
    PrecedentRef,
    disambiguate_acts,
    fled_scene,
    foreign_precedents,
    legal_wording,
    list_item_ref,
    missing_precedents,
    named_acts,
    named_precedents,
    named_short_laws,
    needs_armenian_query,
    opening_matches_act,
    quoted_span,
    title_matches_short_law,
    title_precedent,
)
from domain.models import Evidence


def cited(title: str) -> Evidence:
    ids = [uuid.uuid4() for _ in range(4)]
    return Evidence(
        marker="S1",
        chunk_ids=(ids[0],),
        document_id=ids[1],
        document_version_id=ids[2],
        knowledge_base_id=ids[3],
        title=title,
        location="",
        pages=(),
        anchors=(),
        text="",
    )


@pytest.mark.parametrize(
    ("question", "refs"),
    [
        ("2015 թ. թիվ 16 նախադեպ — Ի՞նչ է խնդրվել", [(2015, 16)]),
        ("2017 թվականի N 26 նախադեպով ի՞նչ որոշվեց", [(2017, 26)]),
        ("2025-ի թիվ 3 և 4 գործերի համեմատությամբ", [(2025, 3), (2025, 4)]),
        ("Ինչո՞ւ 2023-ի թիվ 2 և 2024-ի թիվ 10 գործերով տարբեր եզրակացություններ եղան", [(2023, 2), (2024, 10)]),
        ("2025 թ. ԿԱՍԿՈ-ի գործով ինչքա՞ն վճարեցին", [(2025, None)]),
        ("Համեմատիր 2023 և 2024 թվականների երկու հակադիր դեպքերը", [(2023, None), (2024, None)]),
        ("2023-ի զեղծարարության գործում ինչո՞ւ", [(2023, None)]),
        ("2025 թ. հունվարի 5-ին վթար եղավ, իմ գործով ի՞նչ անեմ", []),
        ("2017 թվականին գործող կարգով տոկոսը", []),
        ("2008 թ. թիվ 5 որոշումը", []),
        ("19.01.2021 թ. թիվ 2-Ն որոշում — Այն դեպքում, երբ հարաբերակցությունը գերազանցում է", []),
        ("20.07.2018 թ. թիվ 118-Ն որոշում — Ի՞նչ է ասվում այս դեպքի մասին", []),
        (
            "21.02.2020 թ. թիվ 21-Ն որոշում — Ի՞նչ է ասվում այս դեպքի մասին՝ "
            "«պլանավորման գործընթացի արդյունավետությունը և անհրաժեշտության դեպքում»",
            [],
        ),
        (
            "28.07.2009 թ. թիվ 229-Ն որոշում — Ի՞նչ պայման է նշվում՝ "
            "«սույն կետի դրույթները գործում են»",
            [],
        ),
    ],
)
def test_named_precedents(question, refs):
    assert named_precedents(question) == tuple(PrecedentRef(*r) for r in refs)


def test_title_precedent():
    assert title_precedent("Նախադեպեր 2025 — Նախադեպ N 12.docx") == PrecedentRef(2025, 12)
    assert title_precedent("Նախադեպեր 2023 — Նախադեպ N1.pdf") == PrecedentRef(2023, 1)
    assert title_precedent("Բանկ- Գործարար շրջանառության սովորույթներ — Բանկ-2.pdf") is None


def test_missing_precedents_only_for_numbered_references():
    titles = ["Նախադեպեր 2025 — Նախադեպ N 12.docx"]
    refs = [PrecedentRef(2025, 12), PrecedentRef(2025, 40), PrecedentRef(2030)]
    assert missing_precedents(refs, titles) == [PrecedentRef(2025, 40)]


def test_foreign_precedent_is_reported_unless_the_named_one_is_cited():
    asked = [PrecedentRef(2025, 12)]
    old, right, law = (
        cited("Նախադեպեր 2015 — Նախադեպ N 12.pdf"),
        cited("Նախադեպեր 2025 — Նախադեպ N 12.docx"),
        cited("Օրենք.pdf"),
    )
    assert foreign_precedents(asked, [old, law]) == [old.title]
    assert foreign_precedents(asked, [old, right]) == []
    assert foreign_precedents(asked, [law]) == []
    assert foreign_precedents([], [old]) == []


def test_legal_wording():
    assert legal_wording("Վարկս ուզում եմ մարել") == "կրեդիտս ուզում եմ մարել"
    assert legal_wording("վարկառուն և վարկային պայմանագիրը") == "կրեդիտառուն եվ կրեդիտային պայմանագիրը"
    assert legal_wording("վարկային պատմությունս ուր է") is None
    assert legal_wording("Ավանդ ունեմ") is None
    assert legal_wording("լքել դեպքի վայրը") == "լքել պատահարի վայրը"
    assert legal_wording("այս դեպքի մասին") is None


def test_named_short_laws_reads_appa_but_not_the_study_file():
    assert named_short_laws("հատուցում ստանալ ԱՊՊԱ-ի շրջանակներում") == ("պարտադիր ապահովագրության",)
    assert named_short_laws("ԱՊՊԱ-ով մեկ տուժողի անձնական վնաս") == ("պարտադիր ապահովագրության",)
    assert named_short_laws("ԱՊՊԱ-ից գումար ստացել եմ") == ("պարտադիր ապահովագրության",)
    assert named_short_laws("«Ապպա-2» ուսումնասիրության մեջ") == ()
    assert named_short_laws("Սպառողական վարկի ժամկետը") == ()
    assert title_matches_short_law(
        "պարտադիր ապահովագրության",
        "ՀՀ ՕՐԵՆՔԸ ... ՊԱՐՏԱԴԻՐ ԱՊԱՀՈՎԱԳՐՈՒԹՅԱՆ ՄԱՍԻՆ.pdf",
    )
    assert fled_scene("վարորդը լքել է դեպքի վայրը")
    assert not fled_scene("ԱՊՊԱ պայմանագրի ժամկետը")


def test_named_acts_reads_decision_and_law_numbers():
    assert named_acts("20.07.2018 թ. թիվ 118-Ն որոշում — Ո՞ր ամսաթիվն է") == (
        ActRef("decision", "118-ն", 2018, "20.07.2018"),
    )
    assert named_acts("16.08.2005 թ. N 422-Ն որոշում") == (ActRef("decision", "422-ն", 2005, "16.08.2005"),)
    assert named_acts("31.05.2001 թ. թիվ 146 որոշում") == (ActRef("decision", "146", 2001, "31.05.2001"),)
    assert named_acts("ԿԲ նախագահի 19.06.2023 թ. թիվ 1/302 Լ որոշում") == (
        ActRef("decision", "1/302", 2023, "19.06.2023"),
    )
    assert named_acts("17.06.2008 թ. ՀՕ-124-Ն օրենք — Ի՞նչ է կարգավորում") == (
        ActRef("law", "հօ-124-ն", 2008, "17.06.2008"),
    )
    assert named_acts("2015 թ. թիվ 16 նախադեպ — Ի՞նչ է խնդրվել") == ()
    assert named_acts("Սպառողական վարկի ժամկետը") == ()


def test_opening_matches_act_uses_the_number_in_the_opening_chunk():
    act = ActRef("decision", "118-ն", 2018, "20.07.2018")
    assert opening_matches_act(act, "Կանոնակարգեր — որոշում.pdf", "20.07.2018 թ. թիվ 118-Ն որոշում")
    assert not opening_matches_act(act, "Կանոնակարգեր — որոշում.pdf", "թիվ 119-Ն որոշում")
    law = ActRef("law", "հօ-124-ն", 2008, None)
    assert opening_matches_act(law, "Օրենքներ — օրենք.pdf", "ՀՕ-124-Ն")
    bare = ActRef("decision", "146", 2001, None)
    assert opening_matches_act(bare, "որոշում.pdf", "թիվ 146 որոշում")
    assert not opening_matches_act(bare, "որոշում.pdf", "թիվ 1460 որոշում")


def test_disambiguate_acts_prefers_the_date_in_the_question():
    a, b = uuid.uuid4(), uuid.uuid4()
    act = ActRef("decision", "39-ն", 2021, "30.03.2021")
    matches = [
        (a, "a.pdf", "30.03.2021 թիվ 39-Ն"),
        (b, "b.pdf", "09.02.2007 թիվ 39-Ն"),
    ]
    assert disambiguate_acts(act, matches) == [a]
    same_year = [
        (a, "a.pdf", "25.04.2000 թիվ 97"),
        (b, "b.pdf", "2000 թիվ 97"),
    ]
    assert disambiguate_acts(ActRef("decision", "97", 2000, "25.04.2000"), same_year) == [a]


def test_list_item_ref_reads_page_and_marker():
    question = "19.07.2011 թ. թիվ 190-Ն որոշում — 3-րդ էջի թվարկման «5)» ենթակետում ի՞նչ է նշվում։"
    assert list_item_ref(question) == (3, "5)")
    assert list_item_ref("Ի՞նչ է նշվում 3-րդ էջում") is None


def test_quoted_span_drops_the_blank_and_keeps_the_clause():
    question = (
        "21.02.2020 թ. թիվ 21-Ն որոշում — Ի՞նչ է ասվում՝ "
        "«Գործադիր մարմինը և խորհուրդը պարբերաբար պետք է քննարկեն […] գործընթացը…»։"
    )
    assert quoted_span(question) == "Գործադիր մարմինը և խորհուրդը պարբերաբար պետք է քննարկեն գործընթացը"
    assert quoted_span("Սպառողական վարկի ժամկետը") is None
    assert quoted_span("Ի՞նչ է ասվում՝ «կարճ»։") is None


def test_needs_armenian_query():
    assert needs_armenian_query("Sparoghakan vark em vercrel, poshmanel em")
    assert not needs_armenian_query("Сколько дней после подписания?")
    assert not needs_armenian_query("Բանկի POS-ով վճարել եմ սրճարանում")
