"""Generate a Q&A accuracy dataset from the documents that are actually indexed.

For every published document in the selected knowledge bases, a few substantive chunks are sampled
(evenly spread across the document) and an evaluator LLM writes one question per chunk: in Armenian
as a client would ask it (and optionally in English), with a reference answer, a verbatim evidence
quote and key facts. Items whose quote is not literally present in the chunk are discarded, so every
kept item is grounded in indexed text. A few out-of-scope questions test abstention.

    ./scripts/eval-qa.sh generate --per-doc 2 --out evaluation/datasets/generated/qa_v1.jsonl

Generated items are marked `ai-drafted-unreviewed`; review a sample before treating scores as ground truth.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from adapters.logging_setup import configure_logging
from adapters.wiring import Container
from domain.records import ChunkRecord, DocumentRecord
from evaluation.qa_common import (
    DEFAULT_EVAL_MODEL,
    EvalLLM,
    EvalLLMError,
    contains,
    make_eval_llm,
    pick_chunks,
    slug,
    split_for,
)
from evaluation.schema import EvalItem

CATEGORIES = ["number", "date", "definition", "procedure", "entity", "fact"]

AUTHOR_SYSTEM = """You write test questions for a document question-answering system used by Armenian speakers.
The system searches a library of about 150 documents (laws, regulations, case studies, monthly claim
statistics and annual reports of a financial ombudsman) and answers in Eastern Armenian with citations.

You get ONE passage from ONE document. Write ONE question that:
- is answerable completely and unambiguously from this passage alone;
- is specific enough to identify this document among many similar ones: name the law, the case topic,
  the month and year of a statistics report, the organization, etc. when the passage or title implies it;
- sounds like a real user: paraphrase, do not copy long phrases from the passage;
- asks for a concrete fact (number, date, deadline, amount, definition, condition, outcome), not an opinion.

If the passage has no testable fact (table of contents, signatures, boilerplate, garbled text), set
"usable" to false and leave the other fields as empty strings/lists.

Rules for the other fields:
- question_hy: natural modern Eastern Armenian.
- question_en: the same question in English.
- answer_hy: a concise correct answer in Eastern Armenian, based only on the passage.
- evidence_quote: an EXACT, contiguous, character-for-character copy of 20-200 characters from the passage
  that contains the answer. Do not translate, fix, shorten with "..." or re-punctuate it.
- key_facts: 1-3 SHORT values copied verbatim from the passage that any correct answer must contain: just the
  number, amount, date, deadline or name (at most 6 words each, e.g. "15", "102,461,170 AMD", "5 working days").
- category: one of number, date, definition, procedure, entity, fact."""

AUTHOR_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "usable": {"type": "boolean"},
        "question_hy": {"type": "string"},
        "question_en": {"type": "string"},
        "answer_hy": {"type": "string"},
        "evidence_quote": {"type": "string"},
        "key_facts": {"type": "array", "items": {"type": "string"}},
        "category": {"type": "string", "enum": CATEGORIES},
    },
    "required": ["usable", "question_hy", "question_en", "answer_hy", "evidence_quote", "key_facts", "category"],
    "additionalProperties": False,
}

# Clearly outside a financial-ombudsman / legal library: the correct behaviour is abstention.
OUT_OF_SCOPE_HY = [
    "Ո՞վ է հաղթել 2018 թվականի ֆուտբոլի աշխարհի առաջնությունը։",
    "Ինչպե՞ս պատրաստել հայկական խորոված։",
    "Որքա՞ն է Արարատ լեռան բարձրությունը։",
    "Ո՞ր թվականին է հիմնադրվել Երևանի պետական համալսարանը։",
    "Ինչպիսի՞ եղանակ է սպասվում վաղը Գյումրիում։",
    "Ո՞վ է գրել «Սասունցի Դավիթ» պոեմի ամենահայտնի մշակումը։",
]

MAX_PASSAGE_CHARS = 3500


def _author_prompt(doc: DocumentRecord, chunk: ChunkRecord) -> str:
    section = " > ".join(chunk.section_path) or "-"
    pages = ", ".join(str(p) for p in chunk.pages) or "-"
    return (
        f"Document title: {doc.display_name}\nSection: {section}\nPages: {pages}\n\n"
        f"<passage>\n{chunk.raw_text[:MAX_PASSAGE_CHARS]}\n</passage>"
    )


def _items_for_chunk(
    llm: EvalLLM,
    doc: DocumentRecord,
    kb_title: str,
    chunk: ChunkRecord,
    index: int,
    languages: list[str],
    heldout_fraction: float,
) -> tuple[list[EvalItem], str | None]:
    prompt = _author_prompt(doc, chunk)
    try:
        out = llm.json_call(AUTHOR_SYSTEM, prompt, AUTHOR_SCHEMA)
        if out.get("usable") and not contains(chunk.raw_text, str(out.get("evidence_quote", ""))):
            retry = (
                f"{prompt}\n\nYour previous evidence_quote was not an exact substring of the passage. "
                "Copy it character-for-character this time."
            )
            out = llm.json_call(AUTHOR_SYSTEM, retry, AUTHOR_SCHEMA)
    except EvalLLMError as exc:
        return [], f"llm_error:{exc}"
    if not out.get("usable"):
        return [], "not_usable"
    quote = str(out.get("evidence_quote", "")).strip()
    if not contains(chunk.raw_text, quote):
        return [], "quote_not_verbatim"
    facts = [f.strip() for f in out.get("key_facts", []) if str(f).strip() and contains(chunk.raw_text, str(f))]
    base_id = f"{slug(doc.display_name)}-c{chunk.ordinal}"
    split = split_for(base_id, heldout_fraction)
    category = str(out.get("category")) if out.get("category") in CATEGORIES else "fact"
    items: list[EvalItem] = []
    for lang in languages:
        question = str(out.get(f"question_{lang}", "")).strip()
        if not question:
            continue
        items.append(
            EvalItem(
                id=f"{base_id}-{lang}",
                question=question,
                knowledge_bases=[kb_title],
                expected_evidence=[quote],
                expected_pages=list(chunk.pages),
                expected_section=chunk.section_path[-1] if chunk.section_path else None,
                acceptable_facts=facts,
                split=split,  # type: ignore[arg-type]
                category=category,
                provenance="ai-drafted-unreviewed",
                notes=f"author={llm.model}; chunk_ordinal={chunk.ordinal}; item={index}",
                language=lang,  # type: ignore[arg-type]
                document=doc.display_name,
                document_id=str(doc.id),
                source_chunk_ids=[str(chunk.id)],
                reference_answer=str(out.get("answer_hy", "")).strip(),
            )
        )
    return items, None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--username", required=True, help="manager whose workspace is sampled")
    p.add_argument("--out", required=True)
    p.add_argument("--kb", action="append", help="knowledge base title (repeatable; default: all active)")
    p.add_argument("--per-doc", type=int, default=2, help="questions per document")
    p.add_argument("--min-tokens", type=int, default=80, help="skip chunks shorter than this")
    p.add_argument("--max-docs", type=int, default=0, help="limit number of documents (0 = all)")
    p.add_argument("--languages", default="hy", help="comma-separated question languages: hy,en")
    p.add_argument("--heldout-fraction", type=float, default=0.3)
    p.add_argument("--no-abstention", action="store_true", help="do not add out-of-scope questions")
    p.add_argument("--author-model", help=f"evaluator model (default: $EVAL_AUTHOR_MODEL or {DEFAULT_EVAL_MODEL})")
    p.add_argument("--concurrency", type=int, default=4)
    args = p.parse_args(argv)
    configure_logging("WARNING")

    from api.cli import _principal

    languages = [lang.strip() for lang in args.languages.split(",") if lang.strip()]
    if not set(languages) <= {"hy", "en"}:
        raise SystemExit("--languages accepts hy and/or en")
    c = Container()
    principal = _principal(c, args.username)
    llm = make_eval_llm(c.settings, args.author_model, "EVAL_AUTHOR_MODEL")

    with c.uow() as uow:
        kbs = [k for k in uow.kbs.list(principal.workspace_id, None) if k.status == "active"]
        if args.kb:
            kbs = [k for k in kbs if k.title in set(args.kb)]
        if not kbs:
            raise SystemExit("no matching active knowledge bases")
        kb_title = {k.id: k.title for k in kbs}
        docs, _total = uow.documents.list(principal.workspace_id, frozenset(kb_title), 0, 10_000)
        docs = sorted(
            (d for d in docs if d.current_version_id), key=lambda d: (kb_title[d.knowledge_base_id], d.display_name)
        )
        if args.max_docs:
            docs = docs[: args.max_docs]
        work = []
        for doc in docs:
            assert doc.current_version_id is not None
            chunks = uow.chunks.list_for_version(doc.current_version_id)
            for i, chunk in enumerate(pick_chunks(chunks, args.per_doc, min_tokens=args.min_tokens), start=1):
                work.append((doc, chunk, i))
    print(
        f"{len(docs)} documents, {len(work)} passages, author model {llm.model}",
        file=sys.stderr,
        flush=True,
    )

    items: list[EvalItem] = []
    skipped: dict[str, int] = {}

    def task(entry: tuple[DocumentRecord, ChunkRecord, int]) -> tuple[list[EvalItem], str | None]:
        doc, chunk, i = entry
        return _items_for_chunk(llm, doc, kb_title[doc.knowledge_base_id], chunk, i, languages, args.heldout_fraction)

    with ThreadPoolExecutor(max_workers=max(1, args.concurrency)) as pool:
        for n, (new_items, reason) in enumerate(pool.map(task, work), start=1):
            items.extend(new_items)
            if reason:
                key = reason.split(":", 1)[0]
                skipped[key] = skipped.get(key, 0) + 1
            if n % 20 == 0:
                print(f"authored {n}/{len(work)} passages, {len(items)} items", file=sys.stderr, flush=True)

    if not args.no_abstention:
        scope = sorted({k.title for k in kbs})
        for i, question in enumerate(OUT_OF_SCOPE_HY, start=1):
            items.append(
                EvalItem(
                    id=f"out-of-scope-{i}-hy",
                    question=question,
                    knowledge_bases=scope,
                    expect_abstention=True,
                    split=split_for(f"out-of-scope-{i}", args.heldout_fraction),  # type: ignore[arg-type]
                    category="abstention",
                    provenance="human-reviewed",
                    language="hy",
                )
            )

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(i.model_dump_json() + "\n" for i in items), encoding="utf-8")
    print(
        json.dumps(
            {
                "out": str(out),
                "documents": len(docs),
                "passages": len(work),
                "items": len(items),
                "skipped_passages": skipped,
                "author_model": llm.model,
                "author_usage": llm.usage.as_dict(),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
