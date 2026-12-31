"""BM25-style sparse keyword vectors built with the project's Armenian-aware tokenizer (pure Python).

Document vectors hold BM25-saturated term frequencies (k1, b, fixed average length). The index applies
IDF at query time (Qdrant ``Modifier.IDF``), so the dot product of a query and a document vector is a
BM25 score. There is no Armenian stemmer: like the prefix terms of the PostgreSQL ``simple`` FTS branch,
a prefix token ``~`` + first letters lets an inflected query word match other forms of the same stem.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from domain.models import SparseVector
from domain.text import STOPWORDS, lexical_text, words

# Bump when tokenization changes in a way the fingerprint cannot see (e.g. domain.text.words).
SPARSE_VERSION = "v2"  # v2: the document title is part of the text

_REF = re.compile(r"[0-9]|[-/.](?=\w)")
_PARTS = re.compile(r"[^0-9\w]+")
PREFIX_MARK = "~"


def token_id(term: str) -> int:
    """Stable uint32 id of a term (Python's ``hash`` is salted per process)."""
    return int.from_bytes(hashlib.blake2b(term.encode("utf-8"), digest_size=4).digest(), "big")


def _vector(weights: dict[int, float]) -> SparseVector:
    ids = sorted(weights)
    return SparseVector(indices=tuple(ids), values=tuple(round(weights[i], 6) for i in ids))


@dataclass(frozen=True, slots=True)
class SparseEncoder:
    k1: float = 1.2
    # Weaker length normalisation than the textbook 0.75: +1.5 points hybrid R@10 on the FSM set
    # (evaluation/sparse_tuning.py, docs/improvements.md); chunk lengths are already bounded by the chunker.
    b: float = 0.5
    # Content tokens (stopwords removed) per chunk; measured mean 137 on the FSM corpus (2,657 chunks).
    avg_length: float = 135.0
    prefix_lens: tuple[int, ...] = (5,)
    # Query side only (no re-indexing needed to change): same rule as the FTS prefix terms.
    query_prefix_min_len: int = 6
    prefix_weight: float = 0.5

    @property
    def fingerprint(self) -> str:
        """Identifies the document-side encoding; documents must be re-indexed when it changes."""
        doc_side = [SPARSE_VERSION, self.k1, self.b, self.avg_length, list(self.prefix_lens), sorted(STOPWORDS)]
        return hashlib.sha256(json.dumps(doc_side, ensure_ascii=False).encode()).hexdigest()[:12]

    # ------------------------------------------------------------------ terms
    @staticmethod
    def _content(tokens: Iterable[str]) -> Iterator[str]:
        """Content words; references (digits, ``-`` ``/`` ``.`` inside a token) also yield their parts."""
        for w in tokens:
            if w in STOPWORDS:
                continue
            if _REF.search(w):
                yield w
                parts = [p for p in _PARTS.split(w) if p and p != w]
                for p in parts:
                    if p not in STOPWORDS and (len(p) > 1 or p.isdigit()):
                        yield p
            elif len(w) > 1:
                yield w

    def _prefixes(self, word: str, *, query: bool) -> list[str]:
        """Documents: every prefix length the word covers. Queries: only prefixes shorter than the word
        (the exact word is already a term), and only for words of ``query_prefix_min_len`` letters."""
        if not word.isalpha() or (query and len(word) < self.query_prefix_min_len):
            return []
        return [PREFIX_MARK + word[:n] for n in self.prefix_lens if len(word) > n or (not query and len(word) == n)]

    def document_terms(self, text: str) -> tuple[Counter[str], int]:
        """Term counts (words and prefix tokens) and the document length in content words."""
        counts: Counter[str] = Counter()
        length = 0
        for w in self._content(words(text)):
            length += 1
            counts[w] += 1
            counts.update(self._prefixes(w, query=False))
        return counts, length

    # ------------------------------------------------------------------ vectors
    def encode_document(self, text: str, title: str = "") -> SparseVector:
        """``title``: every chunk of a document can be found by its name (year, number, law)."""
        counts, length = self.document_terms(f"{lexical_text(title)}\n{text}" if title else text)
        norm = self.k1 * (1 - self.b + self.b * length / self.avg_length)
        weights: dict[int, float] = {}
        for term, tf in counts.items():
            tid = token_id(term)
            weights[tid] = weights.get(tid, 0.0) + tf * (self.k1 + 1) / (tf + norm)
        return _vector(weights)

    def encode_query(self, text: str) -> SparseVector:
        weights: dict[int, float] = {}
        for w in dict.fromkeys(self._content(words(text))):
            tid = token_id(w)
            weights[tid] = max(weights.get(tid, 0.0), 1.0)
            for prefix in self._prefixes(w, query=True):
                pid = token_id(prefix)
                weights[pid] = max(weights.get(pid, 0.0), self.prefix_weight)
        return _vector(weights)
