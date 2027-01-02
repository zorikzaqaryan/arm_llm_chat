"""Haystack-backed RagEngine. Components wrap project ports; no Haystack type leaves this module.

Retrieval pipeline:  query_embedder -> dense -> fuse <- lexical ; fuse -> authorized_loader -> rerank -> select
Generation pipeline: pack -> generate -> validate (one bounded repair)

Every retrieval component receives the same server-computed AuthorizedScope. There is no
unfiltered fallback anywhere: an empty scope yields no candidates.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any
from uuid import UUID

os.environ.setdefault("HAYSTACK_TELEMETRY_ENABLED", "False")

from haystack import Pipeline, component

from application.query_terms import (
    PrecedentRef,
    disambiguate_acts,
    fled_scene,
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
from application.rag import (
    MISSING_CASE_TEXT,
    NO_EVIDENCE_TEXT,
    REWRITE_SCHEMA,
    EvidenceGroup,
    InvalidModelOutput,
    PromptSet,
    answer_schema,
    build_evidence,
    check_named_precedents,
    complete_document,
    drop_near_duplicates,
    expand_short_hits,
    insufficient_evidence_answer,
    looks_like_follow_up,
    pack_evidence,
    parse_and_validate,
    prefer_named,
    rrf_fuse,
    select_evidence,
)
from application.timing import record_llm, stage
from domain.errors import DomainError, ScopeMissing, ServiceUnavailable
from domain.models import (
    Answer,
    AuthorizedScope,
    EmbeddingProfile,
    Evidence,
    FusedHit,
    GenerationOptions,
    LLMMessage,
    Passage,
    Principal,
    RankedPassage,
    SearchHit,
)
from domain.ports import (
    ChatModel,
    EmbeddingClient,
    LexicalIndex,
    ProgressCallback,
    RagRequest,
    Reranker,
    TokenCounter,
    UnitOfWorkFactory,
    VectorIndex,
)

log = logging.getLogger(__name__)

PRECEDENT_TITLE = "ախադեպ"  # part of every precedent title, in either letter case


@dataclass(frozen=True, slots=True)
class RagSettings:
    dense_top_k: int
    lexical_top_k: int
    retry_limits: tuple[int, ...]
    rrf_k: int
    rerank_top_k: int
    evidence_target: int
    evidence_max: int
    evidence_per_document: int
    expand_below_tokens: int
    context_tokens: int
    max_output_tokens: int
    available_input_tokens: int
    temperature: float
    timeout_seconds: float
    query_rewrite: bool
    embedding_max_tokens: int = 512
    rrf_lexical_weight: float = 1.0
    query_terms: bool = False  # also search with the wording of the law («վարկ» -> «կրեդիտ»)
    armenian_query: bool = False  # the model writes an Armenian query for questions in another script
    named_precedents: bool = False  # search a case named by year/number first and check that it is the one cited
    named_acts: bool = False  # search a decision or law named by number first
    complete_document_max_chunks: int = 0


@dataclass(frozen=True, slots=True)
class Retrieved:
    evidence: list[Evidence]
    degraded: tuple[str, ...]
    refs: tuple[PrecedentRef, ...]
    missing: tuple[PrecedentRef, ...]
    diagnostics: dict[str, Any]


def _run_pipeline(pipeline: Pipeline, data: dict[str, Any], include: set[str]) -> dict[str, Any]:
    """Run a pipeline, re-raising project errors that Haystack wraps in PipelineRuntimeError.

    Infrastructure failures (e.g. inference timeout) must surface with their own code, not as a
    generic internal error.
    """
    try:
        return pipeline.run(data, include_outputs_from=include)
    except DomainError:
        raise
    except Exception as exc:
        cause: BaseException | None = exc
        while cause is not None:
            if isinstance(cause, DomainError):
                raise cause from exc
            cause = cause.__cause__ or cause.__context__
        raise


def _require_scope(scope: Any) -> AuthorizedScope:
    if not isinstance(scope, AuthorizedScope):
        raise ScopeMissing()
    return scope


# =========================================================================== components


@component
class QueryEmbedder:
    def __init__(self, embedder: EmbeddingClient) -> None:
        self.embedder = embedder

    @component.output_types(vectors=list[list[float]])
    def run(self, queries: list[str]) -> dict[str, Any]:
        with stage("embed_query"):
            batch = self.embedder.embed_queries(queries)
        return {"vectors": [list(v) for v in batch.vectors]}


@component
class DenseRetriever:
    def __init__(self, vectors: VectorIndex) -> None:
        self.vectors = vectors

    @component.output_types(hits=list[SearchHit])
    def run(
        self, scope: AuthorizedScope, profile: EmbeddingProfile, vectors: list[list[float]], limit: int
    ) -> dict[str, Any]:
        scope = _require_scope(scope)
        hits: list[SearchHit] = []
        seen: set[UUID] = set()
        with stage("vector_search"):
            per_query = [self.vectors.search(profile, scope, v, limit) for v in vectors]
        # Interleave per-query results so the original question keeps its top ranks.
        for i in range(limit):
            for result in per_query:
                if i < len(result) and result[i].chunk_id not in seen:
                    seen.add(result[i].chunk_id)
                    hits.append(SearchHit(result[i].chunk_id, len(hits) + 1, result[i].score, "dense"))
        return {"hits": hits[:limit]}


@component
class LexicalRetriever:
    def __init__(self, lexical: LexicalIndex) -> None:
        self.lexical = lexical

    @component.output_types(hits=list[SearchHit])
    def run(self, scope: AuthorizedScope, queries: list[str], limit: int) -> dict[str, Any]:
        scope = _require_scope(scope)
        with stage("lexical_search"):
            branches = {f"q{i}": self.lexical.search(scope, q, limit) for i, q in enumerate(queries)}
        fused = rrf_fuse(branches, k=60)[:limit]
        return {"hits": [SearchHit(f.chunk_id, i, f.rrf_score, "lexical") for i, f in enumerate(fused, 1)]}


@component
class RankFuser:
    def __init__(self, k: int, lexical_weight: float = 1.0) -> None:
        self.k = k
        self.weights = {"dense": 1.0, "lexical": lexical_weight}

    @component.output_types(fused=list[FusedHit])
    def run(self, dense: list[SearchHit], lexical: list[SearchHit]) -> dict[str, Any]:
        return {"fused": rrf_fuse({"dense": dense, "lexical": lexical}, k=self.k, weights=self.weights)}


@component
class AuthorizedPassageLoader:
    """Re-checks every candidate against PostgreSQL ACLs, active versions and tombstones
    before any text is loaded. Stale/staged/superseded/deleted vectors are dropped here."""

    def __init__(self, uow: UnitOfWorkFactory) -> None:
        self.uow = uow

    @component.output_types(passages=list[RankedPassage], raw_candidates=int, authorized=int)
    def run(self, scope: AuthorizedScope, fused: list[FusedHit], keep: int) -> dict[str, Any]:
        scope = _require_scope(scope)
        ids = [f.chunk_id for f in fused]
        with stage("acl_check"), self.uow() as uow:
            loaded = {p.chunk_id: p for p in uow.chunks.load_authorized_passages(scope, ids)}
        ranked: list[RankedPassage] = []
        for rank, hit in enumerate(fused, start=1):
            passage = loaded.get(hit.chunk_id)
            if passage is not None:
                ranked.append(RankedPassage(passage=passage, score=hit.rrf_score, fused_rank=rank))
        ranked = drop_near_duplicates(ranked)
        return {"passages": ranked[:keep], "raw_candidates": len(ids), "authorized": len(ranked)}


@component
class RerankStep:
    def __init__(self, reranker: Reranker) -> None:
        self.reranker = reranker

    @component.output_types(passages=list[RankedPassage], degraded=list[str])
    def run(self, query: str, passages: list[RankedPassage]) -> dict[str, Any]:
        if self.reranker.name == "none" or not passages:
            return {"passages": passages, "degraded": []}
        try:
            with stage("rerank"):
                return {"passages": self.reranker.rank(query, passages), "degraded": []}
        except ServiceUnavailable:
            log.warning("reranker unavailable; using fused order (degraded)")
            return {"passages": passages, "degraded": ["reranker_unavailable"]}


@component
class EvidenceSelector:
    def __init__(self, target: int, maximum: int, per_document: int) -> None:
        self.target, self.maximum, self.per_document = target, maximum, per_document

    @component.output_types(selected=list[RankedPassage])
    def run(self, passages: list[RankedPassage], named: list[RankedPassage] | None = None) -> dict[str, Any]:
        selected = select_evidence(passages, target=self.target, maximum=self.maximum, per_document=self.per_document)
        if named:
            selected = prefer_named(named, selected, target=self.target, maximum=self.maximum)
        return {"selected": selected}


@component
class ContextExpander:
    def __init__(self, uow: UnitOfWorkFactory, min_tokens: int, complete_max_chunks: int = 0) -> None:
        self.uow = uow
        self.min_tokens = min_tokens
        self.complete_max_chunks = complete_max_chunks

    @component.output_types(evidence=list[Evidence])
    def run(self, scope: AuthorizedScope, selected: list[RankedPassage]) -> dict[str, Any]:
        scope = _require_scope(scope)

        def neighbors(version_id: UUID, ordinals: Sequence[int]) -> Any:
            with self.uow() as uow:
                return uow.chunks.load_neighbors(scope, version_id, ordinals)

        with stage("context_expand"):
            selected = complete_document(selected, neighbors, max_chunks=self.complete_max_chunks)
            groups = expand_short_hits(selected, neighbors, min_tokens=self.min_tokens)
        return {"evidence": build_evidence(groups)}


@component
class EvidencePacker:
    def __init__(self, counter: TokenCounter, prompts: PromptSet, available_input_tokens: int) -> None:
        self.counter = counter
        self.prompts = prompts
        self.available = available_input_tokens

    @component.output_types(evidence=list[Evidence], messages=list[LLMMessage], prompt_tokens=int, notes=list[str])
    def run(self, question: str, evidence: list[Evidence], history: list[LLMMessage]) -> dict[str, Any]:
        with stage("prompt_pack"):
            kept, messages, tokens, notes = pack_evidence(
                self.counter, self.prompts, question, evidence, history, available_input_tokens=self.available
            )
        return {"evidence": kept, "messages": messages, "prompt_tokens": tokens, "notes": notes}


@component
class StructuredGenerator:
    def __init__(self, model: ChatModel, options: GenerationOptions) -> None:
        self.model = model
        self.options = options

    @component.output_types(raw=str, usage=dict[str, Any])
    def run(self, messages: list[LLMMessage], evidence: list[Evidence]) -> dict[str, Any]:
        opts = GenerationOptions(
            max_output_tokens=self.options.max_output_tokens,
            temperature=self.options.temperature,
            timeout_seconds=self.options.timeout_seconds,
            context_tokens=self.options.context_tokens,
            json_schema=answer_schema([e.marker for e in evidence]),
        )
        with stage("llm_generate"):
            result = self.model.generate(messages, opts)
        record_llm("generate", result)
        return {
            "raw": result.text,
            "usage": {
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
                "duration_ms": result.duration_ms,
                "finish_reason": result.finish_reason,
                "model": result.model,
            },
        }


@component
class AnswerValidator:
    """Pydantic validation + source allowlist; at most one repair attempt, then safe abstention."""

    def __init__(self, model: ChatModel, prompts: PromptSet, options: GenerationOptions) -> None:
        self.model = model
        self.prompts = prompts
        self.options = options

    @component.output_types(answer=Answer, repair_attempted=bool, repair_usage=dict)
    def run(
        self,
        raw: str,
        evidence: list[Evidence],
        messages: list[LLMMessage],
        usage: dict[str, Any] | None = None,
        refs: list[PrecedentRef] | None = None,
    ) -> dict[str, Any]:
        def check(text: str) -> Answer:
            return check_named_precedents(parse_and_validate(text, evidence), refs or [])

        try:
            return {"answer": check(raw), "repair_attempted": False, "repair_usage": {}}
        except InvalidModelOutput as first:
            markers = ", ".join(e.marker for e in evidence) or "—"
            if (usage or {}).get("finish_reason") == "length":
                # Truncated output: echoing it back would truncate again; ask for a shorter answer.
                reason = (
                    "պատասխանը չափազանց երկար էր և կտրվեց։ Գրիր զգալիորեն ավելի կարճ՝ առավելագույնը 3 պարբերություն"
                )
                repair_messages = [
                    *messages,
                    LLMMessage("user", self.prompts.repair.format(error=reason, markers=markers)),
                ]
            else:
                repair_messages = [
                    *messages,
                    LLMMessage("assistant", raw[:4000]),
                    LLMMessage("user", self.prompts.repair.format(error=first.reason, markers=markers)),
                ]
            opts = GenerationOptions(
                max_output_tokens=self.options.max_output_tokens,
                temperature=0.0,
                timeout_seconds=self.options.timeout_seconds,
                context_tokens=self.options.context_tokens,
                json_schema=answer_schema([e.marker for e in evidence]),
            )
            with stage("llm_repair"):
                result = self.model.generate(repair_messages, opts)
            record_llm("repair", result)
            usage = {
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
                "duration_ms": result.duration_ms,
            }
            try:
                return {
                    "answer": check(result.text),
                    "repair_attempted": True,
                    "repair_usage": usage,
                }
            except InvalidModelOutput as second:
                log.warning("model output invalid after repair: %s", second.reason)
                answer = insufficient_evidence_answer(second.user_text)
                return {
                    "answer": Answer(
                        answer.status, answer.paragraphs, answer.limitations, (), degraded=("invalid_model_output",)
                    ),
                    "repair_attempted": True,
                    "repair_usage": usage,
                }


# =========================================================================== engine


class HaystackRagEngine:
    def __init__(
        self,
        *,
        uow: UnitOfWorkFactory,
        embedder: EmbeddingClient,
        vectors: VectorIndex,
        lexical: LexicalIndex,
        reranker: Reranker,
        model: ChatModel,
        counter: TokenCounter,
        prompts: PromptSet,
        settings: RagSettings,
    ) -> None:
        self.uow = uow
        self.embedder = embedder
        self.lexical = lexical
        self.model = model
        self.prompts = prompts
        self.settings = settings
        self.counter = counter
        options = GenerationOptions(
            max_output_tokens=settings.max_output_tokens,
            temperature=settings.temperature,
            timeout_seconds=settings.timeout_seconds,
            context_tokens=settings.context_tokens,
        )
        self.options = options

        r = Pipeline()
        r.add_component("query_embedder", QueryEmbedder(embedder))
        r.add_component("dense", DenseRetriever(vectors))
        r.add_component("lexical", LexicalRetriever(lexical))
        r.add_component("fuse", RankFuser(settings.rrf_k, settings.rrf_lexical_weight))
        r.add_component("authorized_loader", AuthorizedPassageLoader(uow))
        r.add_component("rerank", RerankStep(reranker))
        r.add_component(
            "select", EvidenceSelector(settings.evidence_target, settings.evidence_max, settings.evidence_per_document)
        )
        r.add_component(
            "expand", ContextExpander(uow, settings.expand_below_tokens, settings.complete_document_max_chunks)
        )
        r.connect("query_embedder.vectors", "dense.vectors")
        r.connect("dense.hits", "fuse.dense")
        r.connect("lexical.hits", "fuse.lexical")
        r.connect("fuse.fused", "authorized_loader.fused")
        r.connect("authorized_loader.passages", "rerank.passages")
        r.connect("rerank.passages", "select.passages")
        r.connect("select.selected", "expand.selected")
        self.retrieval = r

        g = Pipeline()
        g.add_component("pack", EvidencePacker(counter, prompts, settings.available_input_tokens))
        g.add_component("generate", StructuredGenerator(model, options))
        g.add_component("validate", AnswerValidator(model, prompts, options))
        g.connect("pack.messages", "generate.messages")
        g.connect("pack.evidence", "generate.evidence")
        g.connect("generate.raw", "validate.raw")
        g.connect("generate.usage", "validate.usage")
        g.connect("pack.evidence", "validate.evidence")
        g.connect("pack.messages", "validate.messages")
        self.generation = g

    # ------------------------------------------------------------------ rewrite
    def _rewrite(self, question: str, history: Sequence[LLMMessage]) -> str | None:
        if not self.settings.query_rewrite or not history or not looks_like_follow_up(question):
            return None
        transcript = "\n".join(f"{m.role}: {m.content[:800]}" for m in history[-4:])
        messages = [
            LLMMessage("system", self.prompts.rewrite_system),
            LLMMessage("user", f"Զրույց.\n{transcript}\n\nՎերջին հարցը. {question}"),
        ]
        return self._search_query(messages, question, "rewrite")

    def _armenian(self, question: str) -> str | None:
        """Transliterated or foreign-language question -> Armenian search query (None: use the original)."""
        if not self.settings.armenian_query or not self.prompts.search_query or not needs_armenian_query(question):
            return None
        messages = [LLMMessage("system", self.prompts.search_query), LLMMessage("user", question)]
        return self._search_query(messages, question, "armenian_query")

    def _search_query(self, messages: list[LLMMessage], question: str, kind: str) -> str | None:
        options = GenerationOptions(
            max_output_tokens=256,
            temperature=0.0,
            timeout_seconds=self.settings.timeout_seconds,
            context_tokens=self.settings.context_tokens,
            json_schema=REWRITE_SCHEMA,
        )
        result = self.model.generate(messages, options)
        record_llm(kind, result)
        try:
            query = str(json.loads(result.text).get("query", "")).strip()
        except (ValueError, AttributeError):
            return None
        if not query or query == question:
            return None
        if self.embedder.count_tokens("query", [query])[0] > self.settings.embedding_max_tokens:
            return None  # fall back to the valid original query
        return query

    # ------------------------------------------------------------------ retrieve
    def _search(
        self,
        scope: AuthorizedScope,
        profile: EmbeddingProfile,
        queries: list[str],
        named: list[RankedPassage],
        diagnostics: dict[str, Any],
    ) -> dict[str, Any]:
        limits = (self.settings.dense_top_k, *self.settings.retry_limits)
        out: dict[str, Any] = {}
        for attempt, limit in enumerate(limits):
            out = _run_pipeline(
                self.retrieval,
                {
                    "query_embedder": {"queries": queries},
                    "dense": {"scope": scope, "profile": profile, "limit": max(limit, self.settings.dense_top_k)},
                    "lexical": {
                        "scope": scope,
                        "queries": queries,
                        "limit": max(limit, self.settings.lexical_top_k),
                    },
                    "authorized_loader": {"scope": scope, "keep": self.settings.rerank_top_k},
                    "rerank": {"query": queries[0]},
                    "select": {"named": named},
                    "expand": {"scope": scope},
                },
                {"authorized_loader", "rerank", "dense", "lexical"},
            )
            authorized = out["authorized_loader"]["authorized"]
            raw = out["authorized_loader"]["raw_candidates"]
            saturated = len(out["dense"]["hits"]) >= limit or len(out["lexical"]["hits"]) >= limit
            diagnostics[f"retrieval_attempt_{attempt}"] = {"limit": limit, "raw": raw, "authorized": authorized}
            if authorized >= self.settings.evidence_target or not saturated:
                break  # enough authorized evidence, or the index has nothing more to give
        return out

    def retrieve(
        self,
        question: str,
        scope: AuthorizedScope,
        profile: EmbeddingProfile,
        history: Sequence[LLMMessage] = (),
    ) -> Retrieved:
        """Everything between the question and the evidence. The evaluation calls this too."""
        scope = _require_scope(scope)
        diagnostics: dict[str, Any] = {}
        with stage("query_rewrite"):
            rewritten = self._rewrite(question, history)
            armenian = self._armenian(question)
        # The Armenian version leads: the documents are Armenian and dense results keep its top ranks.
        queries = ([armenian] if armenian else []) + [question] + ([rewritten] if rewritten else [])
        terms = legal_wording(armenian or question) if self.settings.query_terms else None
        if terms:
            queries.append(terms)
        quoted = quoted_span(armenian or question)
        if quoted:
            queries.append(quoted)
        diagnostics["rewritten_query_used"] = bool(rewritten)
        diagnostics["armenian_query_used"] = bool(armenian)
        diagnostics["legal_wording_used"] = bool(terms)
        diagnostics["quoted_span_used"] = bool(quoted)

        refs: tuple[PrecedentRef, ...] = ()
        missing: tuple[PrecedentRef, ...] = ()
        named: list[RankedPassage] = []
        named_versions: list[UUID] = []
        act_versions: list[UUID] = []
        act_docs: list[UUID] = []
        if self.settings.named_precedents:
            refs = named_precedents(armenian or question)
        if refs:
            with self.uow() as uow:
                titles = uow.chunks.document_titles(scope, PRECEDENT_TITLE)
            cases = {doc_id: title_precedent(title) for doc_id, title in titles}
            wanted = [d for d, case in cases.items() if case and any(r.matches(case) for r in refs)]
            if any(cases.values()):  # otherwise this library does not name its files that way
                missing = tuple(missing_precedents(refs, [title for _, title in titles]))
            else:
                refs = ()
            if wanted:
                out = self._search(scope.narrowed_to(wanted), profile, queries, [], {})
                named = out["rerank"]["passages"]
                named_versions = list(dict.fromkeys(rp.passage.document_version_id for rp in named))
            diagnostics["named_precedents"] = {"asked": len(refs), "found": len(wanted), "missing": len(missing)}
        if missing and not named:
            return Retrieved([], (), refs, missing, diagnostics)

        if self.settings.named_acts:
            acts = named_acts(armenian or question)
            if acts:
                with self.uow() as uow:
                    openings = uow.chunks.document_openings(scope)
                for act in acts:
                    hits = [
                        (doc_id, title, opening)
                        for doc_id, title, opening in openings
                        if "նախադեպ" not in title.lower() and opening_matches_act(act, title, opening)
                    ]
                    if act.year:
                        dated = [
                            hit
                            for hit in hits
                            if str(act.year) in f"{hit[1]} {hit[2]}"
                        ]
                        if dated:
                            hits = dated
                    act_docs.extend(disambiguate_acts(act, hits))
                act_docs = list(dict.fromkeys(act_docs))
                diagnostics["named_acts"] = {"asked": len(acts), "found": len(act_docs)}
                if act_docs:
                    out = self._search(scope.narrowed_to(act_docs), profile, queries, [], {})
                    named = [*named, *out["rerank"]["passages"]]
                    act_versions = list(
                        dict.fromkeys(rp.passage.document_version_id for rp in out["rerank"]["passages"])
                    )
            shorts = named_short_laws(armenian or question)
            if shorts:
                with self.uow() as uow:
                    openings = uow.chunks.document_openings(scope)
                short_docs = [
                    doc_id
                    for doc_id, title, _opening in openings
                    if "նախադեպ" not in title.lower()
                    and any(title_matches_short_law(needle, title) for needle in shorts)
                ]
                short_docs = list(dict.fromkeys(short_docs))
                diagnostics["named_short_laws"] = {"asked": len(shorts), "found": len(short_docs)}
                if short_docs:
                    out = self._search(scope.narrowed_to(short_docs), profile, queries, [], {})
                    # Keep a few law passages, not the whole evidence budget: a CASCO
                    # question can mention ԱՊՊԱ and still need the precedent.
                    named = [*named, *out["rerank"]["passages"][:3]]
                    act_docs = list(dict.fromkeys([*act_docs, *short_docs]))
                    act_versions = list(
                        dict.fromkeys(
                            [
                                *act_versions,
                                *(rp.passage.document_version_id for rp in out["rerank"]["passages"]),
                            ]
                        )
                    )

        out = self._search(scope, profile, queries, named, diagnostics)
        diagnostics["dense_hits"] = len(out["dense"]["hits"])
        diagnostics["lexical_hits"] = len(out["lexical"]["hits"])
        evidence = out["expand"]["evidence"]
        # One named case: keep its title and its ruling. A year alone can match several cases;
        # adding every opening and closing then crowds the answering passage out of the prompt.
        if len(named_versions) == 1:
            with self.uow() as uow:
                ends = uow.chunks.document_ends(scope, named_versions[0])
            evidence = self._evidence_with_ends(evidence, ends)
            diagnostics["named_ends"] = len(ends)
        # A page-and-item lookup names the decision, not the list text. Pin the matching page chunk.
        item_ref = list_item_ref(question)
        if item_ref and act_versions:
            page, marker = item_ref
            pinned: list[Passage] = []
            with self.uow() as uow:
                for version_id in act_versions:
                    pinned.extend(
                        p for p in uow.chunks.document_page_chunks(scope, version_id, page) if marker in p.text
                    )
            # Several decisions can share a number. Pin only when one of them has this page item.
            if pinned and len({p.document_id for p in pinned}) == 1:
                evidence = self._evidence_with_ends(evidence, pinned)
                diagnostics["list_item_pins"] = len(pinned)
        # A regulation title can run past the first chunk. Keep the opening when the question asks for it.
        if len(act_versions) == 1 and "վերնագր" in question:
            with self.uow() as uow:
                prefix = uow.chunks.load_neighbors(scope, act_versions[0], [0, 1, 2])
            evidence = self._evidence_with_ends(evidence, prefix)
            diagnostics["named_act_opening"] = len(prefix)
        # Fusion can bury the one chunk that contains a pasted clause. Pin that lexical hit.
        if quoted:
            pin_scope = scope.narrowed_to(act_docs) if act_docs else scope
            hits = self.lexical.search(pin_scope, quoted, 2)
            if hits:
                with self.uow() as uow:
                    loaded = {
                        p.chunk_id: p
                        for p in uow.chunks.load_authorized_passages(pin_scope, [h.chunk_id for h in hits])
                    }
                pinned = [loaded[h.chunk_id] for h in hits if h.chunk_id in loaded]
                if pinned and not evidence:
                    evidence = build_evidence([EvidenceGroup((p,), 0) for p in pinned])
                else:
                    evidence = self._evidence_with_ends(evidence, pinned)
                diagnostics["quoted_pins"] = len(pinned)
        # Leaving the scene is «պատահարի վայր» in the law, and an unidentified vehicle is paid
        # from the Guarantee Fund. Those clauses share few words with the client question.
        if act_docs and fled_scene(armenian or question):
            pin_scope = scope.narrowed_to(act_docs)
            pinned = []
            with self.uow() as uow:
                for phrase in (
                    "լքել պատահարի վայրը",
                    "անհայտ ավտոտրանսպորտային միջոց",
                    "եռամսյա ժամկետում",
                ):
                    hits = self.lexical.search(pin_scope, phrase, 2)
                    loaded = {
                        p.chunk_id: p
                        for p in uow.chunks.load_authorized_passages(pin_scope, [h.chunk_id for h in hits])
                    }
                    pinned.extend(loaded[h.chunk_id] for h in hits if h.chunk_id in loaded)
            if pinned and not evidence:
                evidence = build_evidence([EvidenceGroup((p,), 0) for p in pinned])
            else:
                evidence = self._evidence_with_ends(evidence, pinned)
            diagnostics["fled_scene_pins"] = len(pinned)
        return Retrieved(evidence, tuple(out["rerank"]["degraded"]), refs, missing, diagnostics)

    def _evidence_with_ends(self, evidence: list[Evidence], ends: Sequence[Passage]) -> list[Evidence]:
        """Insert missing first/last chunks of a named case just after the first source."""
        if not evidence or not ends:
            return evidence
        present = {cid for ev in evidence for cid in ev.chunk_ids}
        extra = [p for p in ends if p.chunk_id not in present]
        if not extra:
            return evidence
        added = build_evidence([EvidenceGroup((p,), 0) for p in extra])
        # Keep every previously selected source. Packing drops what does not fit the token budget.
        return [evidence[0], *added, *evidence[1:]]

    # ------------------------------------------------------------------ answer
    def answer(self, request: RagRequest, principal: Principal, progress: ProgressCallback) -> Answer:
        scope = _require_scope(request.scope)
        if scope.is_empty:
            return insufficient_evidence_answer(NO_EVIDENCE_TEXT)

        progress("retrieving", {})
        found = self.retrieve(request.question, scope, request.profile, request.history)
        evidence, degraded, diagnostics = found.evidence, found.degraded, found.diagnostics
        if not evidence:
            text = NO_EVIDENCE_TEXT
            if found.missing:
                text = MISSING_CASE_TEXT.format(asked=", ".join(r.label for r in found.missing))
            ans = insufficient_evidence_answer(text)
            return Answer(ans.status, ans.paragraphs, ans.limitations, (), degraded, diagnostics)

        progress("generating", {"sources": len(evidence)})
        gen = _run_pipeline(
            self.generation,
            {
                "pack": {"question": request.question, "evidence": evidence, "history": list(request.history)},
                "validate": {"refs": list(found.refs)},
            },
            {"pack", "generate"},
        )
        progress("validating", {})
        answer: Answer = gen["validate"]["answer"]
        diagnostics.update(
            {
                "prompt_tokens_local": gen["pack"]["prompt_tokens"],
                "packing_notes": gen["pack"]["notes"],
                "evidence_supplied": [e.marker for e in gen["pack"]["evidence"]],
                "evidence_chunk_ids": [str(cid) for e in gen["pack"]["evidence"] for cid in e.chunk_ids],
                "usage": gen["generate"]["usage"],
                "repair_attempted": gen["validate"]["repair_attempted"],
            }
        )
        return Answer(
            answer.status,
            answer.paragraphs,
            answer.limitations,
            answer.evidence,
            tuple(dict.fromkeys(degraded + answer.degraded)),
            diagnostics,
        )
