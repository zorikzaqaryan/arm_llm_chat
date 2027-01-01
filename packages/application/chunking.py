"""Structure-aware, tokenizer-bounded chunker for Armenian documents.

- Sections follow headings; chunks never cross a section boundary.
- Paragraphs split across pages (no terminal punctuation, next block continues in lowercase)
  are merged and carry both page numbers.
- Oversized units are split at Armenian sentence boundaries, then at word boundaries.
- Overlap is carried at sentence granularity inside a section (default ~48 tokens).
- Every chunk's *complete* embedding input (context header + text + prefix + special tokens) is
  verified against the real embedding tokenizer; nothing is silently truncated.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass, field

from application.processing import CHUNKER_VERSION
from domain.errors import PermanentJobError
from domain.models import BlockKind, ChunkDraft, ExtractedBlock, ExtractedDocument
from domain.ports import EmbeddingTokenizer
from domain.text import clean_source_text, lexical_text, retrieval_text, split_sentences

_TERMINAL = ("։", ":", ".", "?", "!", "…", "»", '"', ")", "՝")


@dataclass
class _Unit:
    text: str
    pages: list[int]
    anchors: list[str]
    is_table: bool = False
    tokens: int = 0


@dataclass
class _Section:
    path: tuple[str, ...]
    key: str
    units: list[_Unit] = field(default_factory=list)


def _section_key(index: int, path: tuple[str, ...]) -> str:
    digest = hashlib.sha256(json.dumps([index, *path], ensure_ascii=False).encode()).hexdigest()[:12]
    return f"sec{index:04d}-{digest}"


def _table_lines(block: ExtractedBlock) -> list[str]:
    table = block.table or {}
    header = [str(h).strip() for h in table.get("header") or []]
    rows = table.get("rows") or []
    lines: list[str] = []
    for row in rows:
        cells = [str(c).strip() for c in row]
        if header and len(header) == len(cells):
            lines.append("; ".join(f"{h}: {c}" if h else c for h, c in zip(header, cells, strict=True) if c))
        else:
            lines.append(" | ".join(c for c in cells if c))
    if not lines and block.text.strip():
        lines = [ln for ln in block.text.split("\n") if ln.strip()]
    return [ln for ln in lines if ln.strip()]


class ArmenianChunker:
    def __init__(self, tokenizer: EmbeddingTokenizer, *, target_tokens: int, overlap_tokens: int) -> None:
        self.tok = tokenizer
        self.target = target_tokens
        self.overlap = overlap_tokens
        self.limit = tokenizer.max_tokens

    @property
    def fingerprint(self) -> str:
        return f"{CHUNKER_VERSION}:t{self.target}:o{self.overlap}:{self.tok.fingerprint}"

    # ------------------------------------------------------------------ public
    def split(self, document: ExtractedDocument, *, title: str) -> list[ChunkDraft]:
        sections = self._sections(document.blocks)
        drafts: list[ChunkDraft] = []
        for section in sections:
            header = self._header(title, section.path)
            header_tokens = self._count([header])[0]  # includes prefix + special tokens
            budget = self.limit - header_tokens - 2
            if budget < 32:
                header = self._header(title[:80], section.path[-1:])
                header_tokens = self._count([header])[0]
                budget = self.limit - header_tokens - 2
            target = min(self.target, budget)
            # Split oversized units below the target so the next chunk has room for overlap.
            units = self._fit_units(section.units, max(target - self.overlap, target // 2))
            for chunk_units, overlap_chars in self._pack(units, target):
                drafts.append(self._draft(len(drafts), title, section, header, chunk_units, overlap_chars))
        self._verify(drafts)
        return drafts

    # ------------------------------------------------------------------ sections and units
    def _sections(self, blocks: Sequence[ExtractedBlock]) -> list[_Section]:
        sections: list[_Section] = []
        current: _Section | None = None
        pending: _Unit | None = None

        def flush() -> None:
            nonlocal pending
            if pending is not None and current is not None and pending.text.strip():
                current.units.append(pending)
            pending = None

        for block in blocks:
            text = clean_source_text(block.text)
            if not text and block.kind is not BlockKind.TABLE:
                continue
            path = tuple(block.section_path)
            if block.kind is BlockKind.HEADING:
                flush()
                current = _Section(path=path or (text,), key=_section_key(len(sections), path or (text,)))
                sections.append(current)
                # Keep the heading in source text so cover lines and article titles stay searchable.
                page = [block.page] if block.page is not None else []
                current.units.append(_Unit(text, page, [block.anchor]))
                continue
            if current is None or path != current.path:
                flush()
                current = _Section(path=path, key=_section_key(len(sections), path))
                sections.append(current)
            page = [block.page] if block.page is not None else []
            if block.kind is BlockKind.TABLE:
                flush()
                caption = (block.table or {}).get("caption") or ""
                for line in _table_lines(block):
                    row_text = f"{caption}\n{line}" if caption else line
                    current.units.append(_Unit(row_text, list(page), [block.anchor], is_table=True))
                continue
            continues = (
                pending is not None
                and block.page is not None
                and pending.pages
                and block.page != pending.pages[-1]
                and not pending.text.rstrip().endswith(_TERMINAL)
                and text[:1].islower()
            )
            if continues and pending is not None:
                pending.text = f"{pending.text.rstrip()} {text}"
                pending.pages.extend(p for p in page if p not in pending.pages)
                pending.anchors.append(block.anchor)
                continue
            flush()
            pending = _Unit(text, list(page), [block.anchor])
        flush()
        return [s for s in sections if s.units]

    @staticmethod
    def _header(title: str, path: tuple[str, ...]) -> str:
        parts = [title.strip()] + [p.strip() for p in path if p.strip()]
        return "\n".join(dict.fromkeys(parts))

    def _count(self, texts: Sequence[str]) -> list[int]:
        return self.tok.count("passage", list(texts))

    def _fit_units(self, units: list[_Unit], target: int) -> list[_Unit]:
        """Split units larger than the target at sentence, then word, boundaries."""
        counts = self._count([u.text for u in units]) if units else []
        out: list[_Unit] = []
        for unit, n in zip(units, counts, strict=True):
            unit.tokens = n
            if n <= target:
                out.append(unit)
                continue
            sentences = split_sentences(unit.text)
            if len(sentences) <= 1:
                sentences = [unit.text]
            sent_counts = self._count(sentences)
            buf: list[str] = []
            buf_tokens = 0
            for sent, sc in zip(sentences, sent_counts, strict=True):
                if sc > target:
                    if buf:
                        out.append(
                            _Unit(" ".join(buf), list(unit.pages), list(unit.anchors), unit.is_table, buf_tokens)
                        )
                        buf, buf_tokens = [], 0
                    out.extend(self._split_words(sent, unit, target))
                    continue
                if buf and buf_tokens + sc > target:
                    out.append(_Unit(" ".join(buf), list(unit.pages), list(unit.anchors), unit.is_table, buf_tokens))
                    buf, buf_tokens = [], 0
                buf.append(sent)
                buf_tokens += sc
            if buf:
                out.append(_Unit(" ".join(buf), list(unit.pages), list(unit.anchors), unit.is_table, buf_tokens))
        return out

    def _split_words(self, sentence: str, unit: _Unit, target: int) -> list[_Unit]:
        words = sentence.split()
        pieces: list[_Unit] = []
        lo = 0
        while lo < len(words):
            hi = len(words)
            # Binary search for the longest prefix that fits.
            best = lo + 1
            left, right = lo + 1, hi
            while left <= right:
                mid = (left + right) // 2
                if self._count([" ".join(words[lo:mid])])[0] <= target:
                    best = mid
                    left = mid + 1
                else:
                    right = mid - 1
            text = " ".join(words[lo:best])
            pieces.append(_Unit(text, list(unit.pages), list(unit.anchors), unit.is_table, self._count([text])[0]))
            lo = best
        return pieces

    def _pack(self, units: list[_Unit], target: int) -> list[tuple[list[_Unit], int]]:
        chunks: list[tuple[list[_Unit], int]] = []
        current: list[_Unit] = []
        current_tokens = 0
        overlap_chars = 0
        for unit in units:
            if current and current_tokens + unit.tokens > target:
                chunks.append((current, overlap_chars))
                carry = self._overlap_from(current, target - unit.tokens)
                current = [carry] if carry else []
                current_tokens = carry.tokens if carry else 0
                overlap_chars = len(carry.text) + 1 if carry else 0
            current.append(unit)
            current_tokens += unit.tokens
        if current:
            chunks.append((current, overlap_chars))
        return chunks

    def _overlap_from(self, units: list[_Unit], room: int) -> _Unit | None:
        """Carry whole trailing sentences (never fragments, never the entire chunk, never table rows)."""
        if self.overlap <= 0 or room <= 0:
            return None
        tail: list[tuple[str, _Unit]] = []
        for unit in reversed(units):
            if unit.is_table:
                break
            tail.extend((s, unit) for s in reversed(split_sentences(unit.text)))
        total_sentences = sum(len(split_sentences(u.text)) for u in units)
        taken: list[tuple[str, _Unit]] = []
        for sent, unit in tail:
            if len(taken) + 1 >= total_sentences:
                break  # keep at least one sentence that is not overlap
            candidate = [(sent, unit), *taken]
            if self._count([" ".join(s for s, _ in candidate)])[0] > min(self.overlap, room):
                break
            taken = candidate
        if not taken:
            return None
        text = " ".join(s for s, _ in taken)
        pages = sorted({p for _, u in taken for p in u.pages})
        anchors = list(dict.fromkeys(a for _, u in taken for a in u.anchors))
        return _Unit(text, pages, anchors, False, self._count([text])[0])

    # ------------------------------------------------------------------ drafts
    def _draft(
        self, ordinal: int, title: str, section: _Section, header: str, units: list[_Unit], overlap_chars: int
    ) -> ChunkDraft:
        sep = "\n"
        raw = sep.join(u.text for u in units)
        pages = tuple(sorted({p for u in units for p in u.pages}))
        anchors = tuple(dict.fromkeys(a for u in units for a in u.anchors))
        body = retrieval_text(raw)
        retrieval = f"{header}\n\n{body}" if header else body
        tokens = self._count([retrieval])[0]
        return ChunkDraft(
            ordinal=ordinal,
            section_path=section.path,
            parent_key=section.key,
            raw_text=raw,
            retrieval_text=retrieval,
            lexical_text=lexical_text(" ".join([*section.path, raw])),
            pages=pages,
            anchors=anchors,
            token_count=tokens,
            overlap_chars=min(overlap_chars, len(raw)),
            content_hash=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
            has_table=any(u.is_table for u in units),
        )

    def _verify(self, drafts: list[ChunkDraft]) -> None:
        if not drafts:
            return
        exact = self._count([d.retrieval_text for d in drafts])
        for draft, n in zip(drafts, exact, strict=True):
            if n > self.limit:
                raise PermanentJobError(
                    f"chunk {draft.ordinal} has {n} embedding tokens (limit {self.limit})", code="chunk_over_limit"
                )
