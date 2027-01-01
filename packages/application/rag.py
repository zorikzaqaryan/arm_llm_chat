"""Framework-free RAG stage logic: fusion, selection, expansion, packing, prompting, validation.

The Haystack adapter only wires these functions into pipeline components; replacing the
framework must not change behaviour.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from application.query_terms import PrecedentRef, foreign_precedents
from domain.models import (
    Answer,
    AnswerParagraph,
    AnswerStatus,
    Evidence,
    FusedHit,
    LLMMessage,
    Passage,
    RankedPassage,
    SearchHit,
)
from domain.ports import TokenCounter
from domain.text import words

# =========================================================================== prompts

PROMPT_VERSION = "v3"


@dataclass(frozen=True, slots=True)
class PromptSet:
    answer_system: str
    answer_user: str
    repair: str
    rewrite_system: str
    version: str
    sha256: str
    search_query: str = ""  # since v3: Armenian search query for questions in another script

    @classmethod
    def load(cls, directory: Path, version: str = PROMPT_VERSION) -> PromptSet:
        parts = {
            name: (directory / f"{name}.{version}.md").read_text(encoding="utf-8").strip()
            for name in ("answer_system", "answer_user", "repair", "rewrite_system")
        }
        optional = directory / f"search_query.{version}.md"
        if optional.exists():
            parts["search_query"] = optional.read_text(encoding="utf-8").strip()
        digest = hashlib.sha256(json.dumps(parts, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        return cls(version=version, sha256=digest, **parts)


def answer_schema(markers: Sequence[str]) -> dict[str, Any]:
    source_item: dict[str, Any] = {"type": "string"}
    if markers:
        source_item["enum"] = list(markers)
    return {
        "type": "object",
        "properties": {
            "status": {"type": "string", "enum": [s.value for s in AnswerStatus]},
            "paragraphs": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {"text": {"type": "string"}, "source_ids": {"type": "array", "items": source_item}},
                    "required": ["text", "source_ids"],
                    "additionalProperties": False,
                },
            },
            "limitations": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["status", "paragraphs", "limitations"],
        "additionalProperties": False,
    }


REWRITE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"query": {"type": "string"}},
    "required": ["query"],
    "additionalProperties": False,
}

_FOLLOW_UP = re.compile(
    r"^(իսկ|և|եվ|ու|ինչ վերաբերում|այդ|այն|դա|նա|նրա|նրանց|դրա|դրանց|իսկ եթե|հապա|նաև|էլի)\b", re.IGNORECASE
)


_SMALLTALK_WORDS = frozenset(
    """
    բարև բարեվ բարեւ ողջույն ողջույններ բարի օր երեկո առավոտ լույս շնորհակալություն շնորհակալ մերսի
    ինչով ինչպես կարող կարողեք եք ես ենք ինձ մեզ օգնել օգնեք օգնություն դու դուք ով ովքեր ինչ է
    ցտեսություն հաջող hello hi hey thanks thank you help
    """.split()
)


def is_smalltalk(question: str) -> bool:
    """Greetings / help requests / punctuation-only messages that cannot be answered from documents."""
    return all(w in _SMALLTALK_WORDS for w in words(question))


def looks_like_follow_up(question: str) -> bool:
    q = question.strip()
    return bool(_FOLLOW_UP.match(q)) or len(words(q)) <= 3


# =========================================================================== fusion and selection


def rrf_fuse(
    branches: Mapping[str, Sequence[SearchHit]], k: int = 60, weights: Mapping[str, float] | None = None
) -> list[FusedHit]:
    """Weighted reciprocal rank fusion: sum(w_branch / (k + rank)), ranks start at 1, weights default to 1.

    Scores are rank weights only."""
    scores: dict[UUID, float] = defaultdict(float)
    ranks: dict[UUID, dict[str, int]] = defaultdict(dict)
    for branch, hits in branches.items():
        weight = 1.0 if weights is None else weights.get(branch, 1.0)
        for position, hit in enumerate(hits, start=1):
            if branch in ranks[hit.chunk_id]:
                continue  # one contribution per branch per chunk
            scores[hit.chunk_id] += weight / (k + position)
            ranks[hit.chunk_id][branch] = position
    ordered = sorted(scores.items(), key=lambda kv: (-kv[1], str(kv[0])))
    return [FusedHit(chunk_id=cid, rrf_score=score, branch_ranks=dict(ranks[cid])) for cid, score in ordered]


def _shingles(text: str, n: int = 5) -> set[tuple[str, ...]]:
    toks = words(text)
    return {tuple(toks[i : i + n]) for i in range(max(len(toks) - n + 1, 1))}


def drop_near_duplicates(passages: Sequence[RankedPassage], threshold: float = 0.85) -> list[RankedPassage]:
    """Remove near-identical passages *within the same document version* only.

    Similar text from different documents is corroborating evidence and is kept.
    """
    kept: list[RankedPassage] = []
    sigs: list[tuple[UUID, set[tuple[str, ...]]]] = []
    for rp in passages:
        sig = _shingles(rp.passage.text)
        duplicate = False
        for version_id, other in sigs:
            if version_id != rp.passage.document_version_id or not sig or not other:
                continue
            inter = len(sig & other)
            if inter / min(len(sig), len(other)) >= threshold:
                duplicate = True
                break
        if not duplicate:
            kept.append(rp)
            sigs.append((rp.passage.document_version_id, sig))
    return kept


def select_evidence(
    passages: Sequence[RankedPassage], *, target: int, maximum: int, per_document: int
) -> list[RankedPassage]:
    """Fill up to ``target`` by rank (respecting a per-document cap); use the slots between
    ``target`` and ``maximum`` only for documents not yet represented (diversity)."""
    selected: list[RankedPassage] = []
    per_doc: dict[UUID, int] = defaultdict(int)
    for rp in passages:
        if len(selected) >= target:
            break
        if per_doc[rp.passage.document_id] < per_document:
            selected.append(rp)
            per_doc[rp.passage.document_id] += 1
    for rp in passages:
        if len(selected) >= maximum:
            break
        if rp.passage.document_id not in per_doc:
            selected.append(rp)
            per_doc[rp.passage.document_id] += 1
    return selected


def prefer_named(
    named: Sequence[RankedPassage], general: Sequence[RankedPassage], *, target: int, maximum: int
) -> list[RankedPassage]:
    """Evidence when the question names a case: its own passages up to ``target``, then other *kinds* of
    passages (the general selection) in the remaining slots up to ``maximum``."""
    selected = list(named[:target])
    seen = {rp.passage.chunk_id for rp in selected}
    for rp in general:
        if len(selected) >= maximum:
            break
        if rp.passage.chunk_id not in seen:
            selected.append(rp)
            seen.add(rp.passage.chunk_id)
    return selected


def with_document_ends(
    selected: Sequence[RankedPassage],
    ends: Sequence[Passage],
    *,
    maximum: int,
) -> list[RankedPassage]:
    """Keep the first and last chunk of a named document. Conclusions and titles sit there, and the
    top-ranked passages of a long case often skip them. Extra passages from other documents are dropped
    first so the prompt stays within ``maximum``."""
    if not selected or not ends:
        return list(selected)
    seen = {rp.passage.chunk_id for rp in selected}
    last = selected[-1]
    extra = [
        RankedPassage(p, last.score, last.fused_rank + i)
        for i, p in enumerate((p for p in ends if p.chunk_id not in seen), 1)
    ]
    if not extra:
        return list(selected)
    # Ends go just after the first hit, so packing drops later extras before the title or the ruling.
    merged = [selected[0], *extra, *selected[1:]]
    if len(merged) <= maximum:
        return merged
    keep_ids = {rp.passage.chunk_id for rp in extra} | {selected[0].passage.chunk_id}
    named_versions = {p.document_version_id for p in ends}
    trimmed: list[RankedPassage] = []
    for rp in merged:
        if len(trimmed) >= maximum and rp.passage.chunk_id not in keep_ids:
            continue
        trimmed.append(rp)
    if len(trimmed) <= maximum:
        return trimmed
    # Still over: drop trailing passages that are not the named document's ends.
    out: list[RankedPassage] = []
    for rp in trimmed:
        if len(out) >= maximum and not (
            rp.passage.chunk_id in keep_ids or rp.passage.document_version_id in named_versions
        ):
            continue
        if len(out) >= maximum:
            break
        out.append(rp)
    return out[:maximum]


def complete_document(
    selected: Sequence[RankedPassage],
    load_ordinals: Callable[[UUID, Sequence[int]], Sequence[Passage]],
    *,
    max_chunks: int,
) -> list[RankedPassage]:
    """Append the missing chunks of the best document when it is small and was found more than once.

    A mediator decision is 3-8 chunks: facts, claim and ruling sit in different ones. The additions go last,
    so the token budget drops them first.
    """
    if not selected or max_chunks <= 0:
        return list(selected)
    top = selected[0].passage
    if sum(rp.passage.document_version_id == top.document_version_id for rp in selected) < 2:
        return list(selected)
    chunks = load_ordinals(top.document_version_id, range(max_chunks + 1))
    if len(chunks) > max_chunks:
        return list(selected)
    seen = {rp.passage.chunk_id for rp in selected}
    extra = [p for p in chunks if p.chunk_id not in seen]
    last = selected[-1]
    return [*selected, *(RankedPassage(p, last.score, last.fused_rank + i) for i, p in enumerate(extra, 1))]


# =========================================================================== expansion and evidence


@dataclass(frozen=True, slots=True)
class EvidenceGroup:
    passages: tuple[Passage, ...]  # contiguous chunks of one version, ordered by ordinal
    rank: int


def merge_passage_texts(passages: Sequence[Passage]) -> str:
    parts: list[str] = []
    for i, p in enumerate(sorted(passages, key=lambda x: x.ordinal)):
        text = p.text
        if i > 0 and p.overlap_chars:
            text = text[p.overlap_chars :].lstrip()
        parts.append(text)
    return "\n".join(t for t in parts if t)


def expand_short_hits(
    selected: Sequence[RankedPassage],
    load_neighbors: Callable[[UUID, Sequence[int]], Sequence[Passage]],
    *,
    min_tokens: int,
) -> list[EvidenceGroup]:
    """Attach adjacent chunks of the same section to short hits (same authorized, active version)."""
    groups: list[EvidenceGroup] = []
    used: set[UUID] = {rp.passage.chunk_id for rp in selected}
    for rank, rp in enumerate(selected, start=1):
        p = rp.passage
        members = [p]
        if min_tokens and p.token_count < min_tokens:
            neighbors = load_neighbors(p.document_version_id, [p.ordinal - 1, p.ordinal + 1])
            for n in neighbors:
                if n.parent_key == p.parent_key and n.chunk_id not in used:
                    members.append(n)
                    used.add(n.chunk_id)
        groups.append(EvidenceGroup(tuple(sorted(members, key=lambda x: x.ordinal)), rank))
    return groups


def location_label(pages: Sequence[int], anchors: Sequence[str], section_path: Sequence[str], mime: str) -> str:
    parts: list[str] = []
    if mime == "application/pdf" and pages:
        lo, hi = min(pages), max(pages)
        parts.append(f"էջ {lo}" if lo == hi else f"էջեր {lo}–{hi}")
    if section_path:
        parts.append(section_path[-1][:120])
    if mime != "application/pdf" and anchors:
        paras = [a.split(".p", 1)[-1] for a in anchors if a.startswith("docx.p")]
        if paras:
            parts.append(f"պարբերություն {paras[0]}" if len(paras) == 1 else f"պարբերություններ {paras[0]}–{paras[-1]}")
        tables = [a.split(".t", 1)[-1] for a in anchors if a.startswith("docx.t")]
        if tables:
            parts.append(f"աղյուսակ {tables[0]}")
    return ", ".join(parts) or "փաստաթուղթ"


def build_evidence(groups: Sequence[EvidenceGroup]) -> list[Evidence]:
    evidence: list[Evidence] = []
    for i, group in enumerate(groups, start=1):
        first = group.passages[0]
        pages = tuple(sorted({pg for p in group.passages for pg in p.pages}))
        anchors = tuple(dict.fromkeys(a for p in group.passages for a in p.anchors))
        evidence.append(
            Evidence(
                marker=f"S{i}",
                chunk_ids=tuple(p.chunk_id for p in group.passages),
                document_id=first.document_id,
                document_version_id=first.document_version_id,
                knowledge_base_id=first.knowledge_base_id,
                title=first.title,
                location=location_label(pages, anchors, first.section_path, first.mime_type),
                pages=pages,
                anchors=anchors,
                text=merge_passage_texts(group.passages),
            )
        )
    return evidence


# =========================================================================== packing

_UNSAFE_ATTR = re.compile(r"[<>\"\n\r\t]")


def _attr(value: str) -> str:
    return _UNSAFE_ATTR.sub(" ", value)[:200]


def format_evidence(evidence: Sequence[Evidence]) -> str:
    blocks = []
    for ev in evidence:
        body = ev.text.replace("</source>", "</ source>")
        blocks.append(
            f'<source id="{ev.marker}" title="{_attr(ev.title)}" location="{_attr(ev.location)}">\n{body}\n</source>'
        )
    return "\n\n".join(blocks)


def build_messages(
    prompts: PromptSet, question: str, evidence: Sequence[Evidence], history: Sequence[LLMMessage]
) -> list[LLMMessage]:
    markers = ", ".join(ev.marker for ev in evidence) or "—"
    user = prompts.answer_user.format(
        evidence=format_evidence(evidence) or "(ապացույցներ չկան)", question=question, markers=markers
    )
    return [LLMMessage("system", prompts.answer_system), *history, LLMMessage("user", user)]


def _reduce_at_block_boundary(text: str, keep_fraction: float) -> str:
    blocks = text.split("\n")
    keep = max(1, int(len(blocks) * keep_fraction))
    return "\n".join(blocks[:keep])


def pack_evidence(
    counter: TokenCounter,
    prompts: PromptSet,
    question: str,
    evidence: Sequence[Evidence],
    history: Sequence[LLMMessage],
    *,
    available_input_tokens: int,
) -> tuple[list[Evidence], list[LLMMessage], int, list[str]]:
    """Greedily keep evidence by rank while the real generator prompt fits the budget.

    Counting uses the generator's own tokenizer + chat template on the complete message list,
    including the schema instructions in the system prompt. Oversized evidence is reduced at a
    recorded block boundary; nothing relies on silent server-side truncation.
    """
    notes: list[str] = []
    hist = list(history)
    base = counter.count_messages(build_messages(prompts, question, [], hist))
    while hist and base > available_input_tokens // 2:
        hist = hist[2:]  # drop oldest exchange first
        base = counter.count_messages(build_messages(prompts, question, [], hist))
        notes.append("history_trimmed")
    if base > available_input_tokens:
        raise ValueError("question and instructions alone exceed the generation budget")
    kept: list[Evidence] = []
    for ev in evidence:
        candidate = [*kept, ev]
        n = counter.count_messages(build_messages(prompts, question, candidate, hist))
        if n <= available_input_tokens:
            kept = candidate
            continue
        reduced = ev
        for fraction in (0.75, 0.5, 0.3):
            text = _reduce_at_block_boundary(ev.text, fraction)
            if text == reduced.text:
                continue
            reduced = Evidence(**{**_evidence_dict(ev), "text": text, "reduced": True})
            n = counter.count_messages(build_messages(prompts, question, [*kept, reduced], hist))
            if n <= available_input_tokens:
                kept = [*kept, reduced]
                notes.append(f"reduced:{ev.marker}")
                break
        else:
            notes.append(f"dropped:{ev.marker}")
    # Re-number markers so the prompt contains a contiguous S1..Sn allowlist.
    renumbered = [Evidence(**{**_evidence_dict(ev), "marker": f"S{i}"}) for i, ev in enumerate(kept, start=1)]
    messages = build_messages(prompts, question, renumbered, hist)
    return renumbered, messages, counter.count_messages(messages), notes


def _evidence_dict(ev: Evidence) -> dict[str, Any]:
    return {f: getattr(ev, f) for f in Evidence.__slots__}


# =========================================================================== validation


class _Paragraph(BaseModel):
    model_config = ConfigDict(extra="ignore")
    text: str = Field(min_length=1, max_length=8000)
    source_ids: list[str] = Field(default_factory=list, max_length=20)


class _ModelAnswer(BaseModel):
    model_config = ConfigDict(extra="ignore")
    status: AnswerStatus
    paragraphs: list[_Paragraph] = Field(default_factory=list, max_length=30)
    limitations: list[str] = Field(default_factory=list, max_length=10)


class InvalidModelOutput(Exception):
    """``reason`` goes to the model for the repair attempt, ``user_text`` to the user if that fails too."""

    def __init__(self, reason: str, user_text: str | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.user_text = user_text or INVALID_OUTPUT_TEXT


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def parse_and_validate(raw: str, evidence: Sequence[Evidence]) -> Answer:
    text = _FENCE.sub("", raw.strip())
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()  # never persist hidden reasoning
    try:
        parsed = _ModelAnswer.model_validate_json(text)
    except ValidationError as exc:
        raise InvalidModelOutput("JSON-ը չի համապատասխանում սխեմային") from exc
    allowed = {ev.marker: ev for ev in evidence}
    paragraphs: list[AnswerParagraph] = []
    for para in parsed.paragraphs:
        body = para.text.strip()
        if not body:
            continue
        ids = tuple(dict.fromkeys(s.strip() for s in para.source_ids if s.strip()))
        unknown = [s for s in ids if s not in allowed]
        if unknown:
            raise InvalidModelOutput(f"անհայտ աղբյուրներ՝ {', '.join(unknown)}")
        paragraphs.append(AnswerParagraph(text=body, source_ids=ids))
    limitations = tuple(x.strip() for x in parsed.limitations if x.strip())
    if parsed.status is AnswerStatus.ANSWERED:
        if not paragraphs:
            raise InvalidModelOutput("answered կարգավիճակով պատասխանը դատարկ է")
        uncited = [i + 1 for i, p in enumerate(paragraphs) if not p.source_ids]
        if uncited:
            raise InvalidModelOutput(f"պարբերություններ առանց աղբյուրի՝ {uncited}")
        cited = {s for p in paragraphs for s in p.source_ids}
        used = tuple(ev for ev in evidence if ev.marker in cited)
        return Answer(status=parsed.status, paragraphs=tuple(paragraphs), limitations=limitations, evidence=used)
    # Abstention/clarification: citations optional; any given must still be valid (checked above).
    if not paragraphs:  # never show the user an empty reply
        default = CLARIFY_TEXT if parsed.status is AnswerStatus.NEEDS_CLARIFICATION else NO_EVIDENCE_TEXT
        paragraphs = [AnswerParagraph(text=default, source_ids=())]
    cited = {s for p in paragraphs for s in p.source_ids}
    return Answer(
        status=parsed.status,
        paragraphs=tuple(paragraphs),
        limitations=limitations,
        evidence=tuple(ev for ev in evidence if ev.marker in cited),
    )


def check_named_precedents(answer: Answer, refs: Sequence[PrecedentRef]) -> Answer:
    """Reject an answer about a named case that rests on another case."""
    if answer.status is not AnswerStatus.ANSWERED:
        return answer
    foreign = foreign_precedents(refs, answer.evidence)
    if foreign:
        asked = ", ".join(r.label for r in refs)
        raise InvalidModelOutput(
            f"հարցը վերաբերում է {asked} գործին, իսկ պատասխանը հիմնված է այլ գործի վրա՝ {', '.join(foreign)}",
            WRONG_CASE_TEXT.format(asked=asked),
        )
    return answer


def insufficient_evidence_answer(reason: str) -> Answer:
    return Answer(
        status=AnswerStatus.INSUFFICIENT_EVIDENCE,
        paragraphs=(AnswerParagraph(text=reason, source_ids=()),),
        limitations=(),
        evidence=(),
    )


NO_EVIDENCE_TEXT = (
    "Ընտրված փաստաթղթերում այս հարցին պատասխանող տեղեկություն չի գտնվել։ "
    "Փորձեք վերաձևակերպել հարցը կամ ընտրել այլ գիտելիքների բազա։"
)
WRONG_CASE_TEXT = (
    "Հասանելի փաստաթղթերում {asked} գործի վերաբերյալ այս հարցի հաստատված պատասխան չգտա։ "
    "Այլ գործի տվյալներով չեմ պատասխանում, որպեսզի չշփոթեմ դրանք։"
)
MISSING_CASE_TEXT = (
    "Ձեզ հասանելի փաստաթղթերում {asked} նախադեպ չկա, ուստի դրա մասին պատասխանել չեմ կարող։ Ստուգեք տարեթիվը և համարը։"
)
CLARIFY_TEXT = "Խնդրում եմ հստակեցրեք հարցը՝ նշելով, թե փաստաթղթի որ թեման կամ դրույթն է ձեզ հետաքրքրում։"
HELP_TEXT = (
    "Բարև։ Ես պատասխանում եմ հարցերին՝ միայն ընտրված գիտելիքների բազայի փաստաթղթերի հիման վրա, "
    "և յուրաքանչյուր պատասխանի համար նշում եմ աղբյուրը (փաստաթուղթ, էջ, հոդված)։ "
    "Գրեք կոնկրետ հարց, օրինակ՝ «Ինչ նվազագույն ժամկետով է կնքվում ԱՊՊԱ պայմանագիրը»։"
)
INVALID_OUTPUT_TEXT = "Մոդելը չկարողացավ ձևավորել աղբյուրներով հաստատված վավեր պատասխան։ Փորձեք վերաձևակերպել հարցը։"
