"""Armenian-aware text normalization and sentence segmentation (pure Python).

Three representations are kept apart:
- source text: NFC only; used for quotations and display;
- retrieval text: NFC plus conservative whitespace/hyphenation cleanup; embedded;
- lexical text: retrieval text, lowercased, with in-word intonation marks and the
  "և" ligature normalized; used only for lexical matching, never shown to the LLM.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections.abc import Iterable

ARMENIAN_FULL_STOP = "\u0589"  # ։
ARMENIAN_QUESTION = "\u055e"  # ՞ (placed on the stressed vowel, inside the word)
ARMENIAN_EXCLAMATION = "\u055c"  # ՜
ARMENIAN_EMPHASIS = "\u055b"  # ՛
ARMENIAN_COMMA_PAUSE = "\u055d"  # ՝ (բութ)
ARMENIAN_HYPHEN = "\u058a"  # ֊
ECH_YIWN = "\u0587"  # և

_ZERO_WIDTH = dict.fromkeys(map(ord, "\u00ad\u200b\u200c\u200d\u2060\ufeff"), None)
_SPACES = re.compile(r"[ \t\u00a0\u2000-\u200a\u202f\u205f\u3000]+")
_ARM_LETTER = "\u0531-\u0556\u0561-\u0587"
_LINE_HYPHEN = re.compile(rf"([{_ARM_LETTER}])[-{ARMENIAN_HYPHEN}]\n([\u0561-\u0587])")
_MANY_NEWLINES = re.compile(r"\n{3,}")
_INTONATION = dict.fromkeys(map(ord, ARMENIAN_QUESTION + ARMENIAN_EXCLAMATION + ARMENIAN_EMPHASIS), None)


def nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def clean_source_text(text: str) -> str:
    """Source representation: NFC, invisible characters removed, line endings unified."""
    text = nfc(text).translate(_ZERO_WIDTH).replace("\r\n", "\n").replace("\r", "\n")
    lines = [_SPACES.sub(" ", line).strip() for line in text.split("\n")]
    return _MANY_NEWLINES.sub("\n\n", "\n".join(lines)).strip()


def retrieval_text(text: str) -> str:
    """Retrieval representation: join hyphenated line breaks and soft-wrapped lines."""
    text = clean_source_text(text)
    text = _LINE_HYPHEN.sub(r"\1\2", text)
    paragraphs = [" ".join(p.split("\n")) for p in text.split("\n\n")]
    return "\n\n".join(_SPACES.sub(" ", p).strip() for p in paragraphs if p.strip())


def lexical_text(text: str) -> str:
    """Lexical representation used for full-text and trigram matching only."""
    text = retrieval_text(text).translate(_INTONATION).lower()
    text = text.replace(ECH_YIWN, "եվ").replace("եւ", "եվ")
    return text


def text_sha256(parts: Iterable[str]) -> str | None:
    """Content identity of a document: SHA-256 of its text without case, ligature, invisible-character and
    whitespace differences. Punctuation and digits count. None when there is no text to compare."""
    normalized = " ".join(lexical_text("\n".join(parts)).split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest() if normalized else None


# Sentence boundary: Armenian full stop, or ASCII ':' / '?' / '!' / '…' followed by whitespace
# or end of text. ASCII ':' is widely typed in place of '։' in Armenian documents. '.' is not a
# boundary in Armenian text (abbreviations, numbering, միջակետ), except between Latin sentences.
_BOUNDARY = re.compile(rf"(?:{ARMENIAN_FULL_STOP}|:|[?!…]|(?<=[A-Za-z])\.(?=\s+[A-Z]))[\"»”)\]]*(?=\s|$)")


def split_sentences(text: str) -> list[str]:
    """Split text into sentences, keeping punctuation attached. Never splits on ՞ or ՜."""
    sentences: list[str] = []
    start = 0
    for match in _BOUNDARY.finditer(text):
        end = match.end()
        piece = text[start:end].strip()
        if piece:
            sentences.append(piece)
        start = end
    tail = text[start:].strip()
    if tail:
        sentences.append(tail)
    return sentences


_WORD = re.compile(rf"[{_ARM_LETTER}A-Za-z\u0400-\u04FF0-9]+(?:[-{ARMENIAN_HYPHEN}/.][{_ARM_LETTER}A-Za-z0-9]+)*")

# Very common Eastern Armenian function words; removing them keeps keyword queries discriminative.
STOPWORDS = frozenset(
    """
    և եվ ու կամ թե որ որը որի որին որոնք ինչ ինչը ինչի ինչպես ինչու երբ որտեղ ով ովքեր քանի
    է են էր էին եմ ես ենք եք լինել լինում եղել կա կան չէ չի ոչ այո
    այս այդ այն սույն նույն մի մեկ բոլոր ամեն յուրաքանչյուր իր իրենց նրա նրանց
    համար մասին հետ մեջ վրա տակ մոտ առաջ հետո միջև դեպի առանց ըստ նաև նաեւ միայն արդեն
    իսկ բայց սակայն եթե ապա քանզի քան
    """.split()
)


def words(text: str) -> list[str]:
    return _WORD.findall(lexical_text(text))


def armenian_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    arm = sum(1 for c in letters if "\u0531" <= c <= "\u0587" or "\ufb13" <= c <= "\ufb17")
    return arm / len(letters)
