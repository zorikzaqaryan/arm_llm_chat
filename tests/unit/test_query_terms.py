from __future__ import annotations

import uuid

import pytest

from application.query_terms import (
    PrecedentRef,
    foreign_precedents,
    legal_wording,
    missing_precedents,
    named_precedents,
    needs_armenian_query,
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
        ("2025 թ. հունվարի 5-ին վթար եղավ, իմ գործով ի՞նչ անեմ", []),
        ("2017 թվականին գործող կարգով տոկոսը", []),
        ("2008 թ. թիվ 5 որոշումը", []),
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


def test_needs_armenian_query():
    assert needs_armenian_query("Sparoghakan vark em vercrel, poshmanel em")
    assert not needs_armenian_query("Сколько дней после подписания?")
    assert not needs_armenian_query("Բանկի POS-ով վճարել եմ սրճարանում")
