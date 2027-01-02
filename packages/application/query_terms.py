"""What a question says about *where* to look: client words versus the words of the law, the script it is
written in, and precedents named by year and number. Pure text rules, no I/O.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from uuid import UUID

from domain.models import Evidence
from domain.text import lexical_text

# =========================================================================== everyday words -> terms of the law

# Clients say «վարկ»; the consumer credit law says «կրեդիտ». Longer stems first. «վարկային պատմություն»,
# «վարկային բյուրո» and similar are terms of their own and stay as they are.
_KEEP_VARKAYIN = r"(?!\s+(?:պատմ|զեկ|բյուրո|կազմակերպ|տեղեկ|ռեգիստր|միավոր))"
_TERMS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bվարկատու"), "կրեդիտավորող"),
    (re.compile(r"\bվարկառու"), "կրեդիտառու"),
    (re.compile(r"\bվարկավոր"), "կրեդիտավոր"),
    (re.compile(rf"\bվարկային\b{_KEEP_VARKAYIN}"), "կրեդիտային"),
    (re.compile(r"\bվարկ(?=(?:ս|դ|ը|ն|ի|ին|ից|ով|եր\w*|իս|իդ|ում)?\b)"), "կրեդիտ"),
    (re.compile(r"\bապառիկ"), "սպառողական կրեդիտ"),
    # Clients say «դեպքի վայր»; the APPA law says «պատահարի վայր».
    (re.compile(r"դեպքի\s+վայր"), "պատահարի վայր"),
)


_QUOTED = re.compile(r"«([^»]{8,})»")
_LIST_ITEM = re.compile(r"(\d+)-րդ էջի թվարկման\s*«(\d+)\)»")


def list_item_ref(question: str) -> tuple[int, str] | None:
    """A lookup that names a page and a numbered list item, such as page 3 item 5)."""
    match = _LIST_ITEM.search(question)
    if not match:
        return None
    return int(match[1]), f"{match[2]})"


def quoted_span(question: str) -> str | None:
    """The passage a question quotes, without the blank or the trailing ellipsis.

    Lookup questions and some client questions paste the sentence they ask about. Searching that
    sentence finds the clause when the surrounding question wording does not.
    """
    spans: list[str] = []
    for match in _QUOTED.finditer(question):
        span = match[1].replace("[…]", " ").replace("…", " ").replace("...", " ")
        span = " ".join(span.split())
        if len(span) >= 12:
            spans.append(span)
    return " ".join(spans) if spans else None


def legal_wording(question: str) -> str | None:
    """The question with everyday words replaced by the terms of the law; None when nothing changes."""
    text = lexical_text(question)
    out = text
    for pattern, term in _TERMS:
        out = pattern.sub(term, out)
    return out if out != text else None


# =========================================================================== script

_ARMENIAN = re.compile(r"[\u0531-\u0556\u0561-\u0587]")
_LATIN = re.compile(r"[A-Za-z]")
_CYRILLIC = re.compile(r"[\u0400-\u04FF]")


def needs_armenian_query(question: str) -> bool:
    """Armenian written in Latin letters. The multilingual embedder already matches Russian questions,
    and a rewritten Russian query retrieved the wrong passages on the scenario set."""
    latin = len(_LATIN.findall(question))
    return latin >= 8 and latin > 3 * len(_ARMENIAN.findall(question)) and latin >= len(_CYRILLIC.findall(question))


# =========================================================================== precedents


@dataclass(frozen=True, slots=True)
class PrecedentRef:
    year: int
    number: int | None = None  # None: only the year is known

    def matches(self, title: PrecedentRef) -> bool:
        return self.year == title.year and self.number in (None, title.number)

    @property
    def label(self) -> str:
        return f"{self.year} թ." + (f" թիվ {self.number}" if self.number is not None else "")


_YEAR = r"(?<!\d)((?:19|20)\d\d)(?!\d)\s*(?:[-֊]?\s*ի\b|թվական\w*|թ\b\.?|թ\.)?\s*,?\s*"
_NUMBER = r"(?:թիվ|համար|№|n)\s*\.?\s*(\d{1,3})(?!\d)"
# «դեպքում» means "in the event" and is not a case reference. «դեպքերը» is.
_CASE_WORD = r"(?:նախադեպ\w*|գործ(?:ը|ի|ում|ով|ից|եր\w*)?|դեպք(?:ը|ի|ով|ից|եր\w*)?)\b"
_CASE = re.compile(_CASE_WORD)
_NAMED = re.compile(
    _YEAR + _NUMBER + r"((?:\s*(?:,|եվ|ու)\s*(?:(?:թիվ|№|n)\s*)?\d{1,3}(?!\d)(?!\s*[-֊]?\s*(?:ի\b|թ)))*)"
)
_TITLE = re.compile(r"նախադեպ\D*((?:19|20)\d\d)\D+?(\d{1,3})(?!\d)")
_MONTH = "հունվար|փետրվար|մարտ|ապրիլ|մայիս|հունիս|հուլիս|օգոստոս|սեպտեմբեր|հոկտեմբեր|նոյեմբեր|դեկտեմբեր"
# "the 2025 CASCO case": a year followed within one clause by a case word, not a date.
_YEAR_ONLY = re.compile(_YEAR + rf"(?!(?:{_MONTH}))([^.։,?\d]{{0,60}}?)" + _CASE_WORD)
# "compare the 2023 and 2024 cases": both years, then a case word, with no other year between.
_YEAR_PAIR = re.compile(
    r"(?<!\d)((?:19|20)\d\d)(?!\d)\s*(?:եվ|և|ու|,)\s*((?:19|20)\d\d)(?!\d)[^։?]{0,80}?" + _CASE_WORD
)


def named_precedents(question: str) -> tuple[PrecedentRef, ...]:
    """Precedents the question names: by year and number, or by year alone («2025-ի ԿԱՍԿՈ-ի գործով»)."""
    text = lexical_text(question)
    if not _CASE.search(text):
        return ()
    # A numbered decision or law is not a precedent. Quoted regulation text often contains
    # «դեպքի», «գործում» or «գործընթաց», which are not case names.
    if named_acts(question) and "նախադեպ" not in text:
        return ()
    # Same rule when the act number was not parsed, but only if no real case word is present.
    if re.search(r"որոշում|օրենք", text) and not re.search(rf"նախադեպ|{_CASE_WORD}", text):
        return ()
    refs: list[PrecedentRef] = []
    for m in _NAMED.finditer(text):
        year = int(m[1])
        refs += [PrecedentRef(year, int(n)) for n in (m[2], *re.findall(r"\d+", m[3]))]
    numbered_years = {r.year for r in refs}
    for m in _YEAR_PAIR.finditer(text):
        refs += [PrecedentRef(int(y)) for y in (m[1], m[2]) if int(y) not in numbered_years]
        numbered_years.update(int(y) for y in (m[1], m[2]))
    refs += [PrecedentRef(int(m[1])) for m in _YEAR_ONLY.finditer(text) if int(m[1]) not in numbered_years]
    return tuple(dict.fromkeys(refs))


def title_precedent(title: str) -> PrecedentRef | None:
    """«Նախադեպեր 2025 — Նախադեպ N 12.docx» -> 2025, 12."""
    m = _TITLE.search(lexical_text(title))
    return PrecedentRef(int(m[1]), int(m[2])) if m else None


def missing_precedents(refs: Sequence[PrecedentRef], titles: Iterable[str]) -> list[PrecedentRef]:
    """Named by year and number, but no such document among ``titles``."""
    known = {t for t in map(title_precedent, titles) if t is not None}
    return [r for r in refs if r.number is not None and not any(r.matches(k) for k in known)]


# =========================================================================== decisions and laws named by number

# Lookup questions and some client questions name the act: «20.07.2018 թ. թիվ 118-Ն որոշում»,
# «ՀՕ-124-Ն օրենք». Titles of those files usually omit the number; the opening chunk usually has it.


@dataclass(frozen=True, slots=True)
class ActRef:
    kind: str  # "decision" or "law"
    number: str  # lexical form, e.g. "118-ն", "1/302", "հօ-124-ն"
    year: int | None = None
    date: str | None = None  # dd.mm.yyyy when the question gives one

    @property
    def label(self) -> str:
        if self.kind == "law":
            return self.number.replace("հօ", "ՀՕ").replace("-ն", "-Ն")
        shown = self.number.replace("-ն", "-Ն")
        when = self.date or (str(self.year) if self.year else "")
        return f"թիվ {shown}" + (f" ({when})" if when else "")


_LAW = re.compile(r"հօ\s*-?\s*(\d{1,3})\s*-?\s*ն?")
_DECISION = re.compile(
    r"(?:թիվ|համար|№|n)\s*\.?\s*(\d{1,4}(?:/\d{1,4})?)\s*(?:-\s*ն)?\s*(?:լ\s*)?որոշում"
)
_DATE = re.compile(r"(?<!\d)(\d{2}\.\d{2}\.((?:19|20)\d{2}))(?!\d)")
_YEAR_IN = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")


# Clients name the compulsory motor insurance law by its acronym. The file title and page 1 omit ԱՊՊԱ.
# Case endings use a hyphen (ԱՊՊԱ-ի); a study file such as Ապպա-2 does not.
_APPA = re.compile(r"(?<![\w-])ապպա(?:-(?!\d)\w*)?(?![\w-])")
_APPA_TITLE = "պարտադիր ապահովագրության"


def named_short_laws(question: str) -> tuple[str, ...]:
    """Title needles of laws the question names by a short name, not by ՀՕ-number."""
    return (_APPA_TITLE,) if _APPA.search(lexical_text(question)) else ()


def title_matches_short_law(needle: str, title: str) -> bool:
    """The short-law needle appears in the document title."""
    return needle in lexical_text(title)


def fled_scene(question: str) -> bool:
    """The question says the driver left the scene of the accident."""
    text = lexical_text(question)
    return bool(re.search(r"լք\w*", text) and "վայր" in text)


def named_acts(question: str) -> tuple[ActRef, ...]:
    """Decisions and laws the question names by number. Precedent numbers are left to ``named_precedents``."""
    text = lexical_text(question)
    refs: list[ActRef] = []
    date_m = _DATE.search(text)
    year_m = _YEAR_IN.search(text)
    date = date_m[1] if date_m else None
    year = int(date_m[2]) if date_m else (int(year_m[1]) if year_m else None)
    for m in _LAW.finditer(text):
        refs.append(ActRef("law", f"հօ-{int(m[1])}-ն", year, date))
    if "որոշում" in text:
        for m in _DECISION.finditer(text):
            raw = m[1]
            suffix = "-ն" if re.search(rf"{re.escape(raw)}\s*-\s*ն", text) else ""
            refs.append(ActRef("decision", raw + suffix, year, date))
    return tuple(dict.fromkeys(refs))


def opening_matches_act(act: ActRef, title: str, opening: str) -> bool:
    """The act number appears in the document title or its first page."""
    blob = lexical_text(f"{title} {opening}")
    if act.kind == "law":
        digits = act.number.split("-")[1]
        return bool(re.search(rf"հօ\s*-?\s*{digits}\s*-?\s*ն?", blob))
    number = re.escape(act.number.removesuffix("-ն"))
    if act.number.endswith("-ն"):
        return bool(re.search(rf"(?<!\d){number}\s*-\s*ն(?!\w)", blob))
    return bool(re.search(rf"(?:թիվ|համար|№|n)\s*\.?\s*{number}(?!\d)", blob))


def disambiguate_acts(act: ActRef, matches: Sequence[tuple[UUID, str, str]]) -> list[UUID]:
    """When several openings share a number, keep those whose opening also has the question's date or year."""
    if len(matches) <= 1:
        return [doc_id for doc_id, _, _ in matches]
    exact: list[UUID] = []
    year_hits: list[UUID] = []
    for doc_id, title, opening in matches:
        blob = lexical_text(f"{title} {opening}")
        if act.date and act.date in blob:
            exact.append(doc_id)
        elif act.year and str(act.year) in blob:
            year_hits.append(doc_id)
    return exact or year_hits or [doc_id for doc_id, _, _ in matches]


def foreign_precedents(refs: Sequence[PrecedentRef], cited: Sequence[Evidence]) -> list[str]:
    """Titles of cited precedents the question did not name, when no named one is cited beside them.

    Laws and regulations may always be cited, and so may another case next to the named one (comparison).
    """
    if not refs:
        return []
    others: list[str] = []
    for ev in cited:
        case = title_precedent(ev.title)
        if case is None:
            continue
        if any(r.matches(case) for r in refs):
            return []
        others.append(ev.title)
    return list(dict.fromkeys(others))
