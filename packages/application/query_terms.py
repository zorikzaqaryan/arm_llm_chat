"""What a question says about *where* to look: client words versus the words of the law, the script it is
written in, and precedents named by year and number. Pure text rules, no I/O.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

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
)


def legal_wording(question: str) -> str | None:
    """The question with everyday credit words replaced by the terms of the law; None when nothing changes."""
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
_CASE_WORD = r"(?:նախադեպ\w*|գործ(?:ը|ի|ում|ով|ից|եր\w*)?\b)"
_CASE = re.compile(_CASE_WORD)
_NAMED = re.compile(
    _YEAR + _NUMBER + r"((?:\s*(?:,|եվ|ու)\s*(?:(?:թիվ|№|n)\s*)?\d{1,3}(?!\d)(?!\s*[-֊]?\s*(?:ի\b|թ)))*)"
)
_TITLE = re.compile(r"նախադեպ\D*((?:19|20)\d\d)\D+?(\d{1,3})(?!\d)")
_MONTH = "հունվար|փետրվար|մարտ|ապրիլ|մայիս|հունիս|հուլիս|օգոստոս|սեպտեմբեր|հոկտեմբեր|նոյեմբեր|դեկտեմբեր"
# "the 2025 CASCO case": a year followed within one clause by a case word, not a date.
_YEAR_ONLY = re.compile(_YEAR + rf"(?!(?:{_MONTH}))([^.։,?\d]{{0,60}}?)" + _CASE_WORD)


def named_precedents(question: str) -> tuple[PrecedentRef, ...]:
    """Precedents the question names: by year and number, or by year alone («2025-ի ԿԱՍԿՈ-ի գործով»)."""
    text = lexical_text(question)
    if not _CASE.search(text):
        return ()
    refs: list[PrecedentRef] = []
    for m in _NAMED.finditer(text):
        year = int(m[1])
        refs += [PrecedentRef(year, int(n)) for n in (m[2], *re.findall(r"\d+", m[3]))]
    numbered_years = {r.year for r in refs}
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
