"""PostgreSQL lexical index: `simple` full-text search + exact-reference + trigram branches.

With ``LEXICAL_PROVIDER=qdrant`` only the exact-reference branch runs here (see ``adapters.qdrant_lexical``).

`simple` performs no Armenian stemming; prefix terms are a measured heuristic for inflection,
not a linguistic stemmer. Every branch receives the same AuthorizedScope and only matches the
active published version of non-deleted documents.
"""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import Engine, text

from domain.errors import ScopeMissing
from domain.models import AuthorizedScope, SearchHit
from domain.text import STOPWORDS, lexical_text, words

_REF = re.compile(r"[0-9]|[-/.](?=\w)")
_QUOTED = re.compile(r"[\"«“„]([^\"»”]{2,80})[\"»”]")


def _like_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")


def _ts_term(word: str) -> str:
    return "'" + word.replace("'", "''").replace("\\", "\\\\") + "'"


class PostgresLexicalIndex:
    """``fts=False, min_ref_len=3`` keeps only the exact-reference branch: the mode used next to the
    Qdrant sparse index, which already covers words and short numbers. References shorter than three
    characters cannot use the trigram index and would scan every chunk."""

    def __init__(
        self,
        engine: Engine,
        *,
        prefix_min_len: int = 6,
        trigram_words: int = 6,
        fts: bool = True,
        min_ref_len: int = 1,
        numeric_refs: bool = True,
    ) -> None:
        self.engine = engine
        self.prefix_min_len = prefix_min_len
        self.trigram_words = trigram_words
        self.fts = fts
        self.min_ref_len = min_ref_len
        self.numeric_refs = numeric_refs

    # ------------------------------------------------------------------ query analysis
    def analyze(self, query: str) -> dict[str, list[str]]:
        tokens = words(query)
        refs = [w for w in tokens if _REF.search(w)]
        refs += [lexical_text(m) for m in _QUOTED.findall(query)]
        refs = [r for r in refs if len(r) >= self.min_ref_len and (self.numeric_refs or not r.isdigit())]
        content = [w for w in tokens if w not in STOPWORDS and not _REF.search(w) and len(w) > 1]
        fts_terms: list[str] = []
        for w in dict.fromkeys(content) if self.fts else ():
            fts_terms.append(_ts_term(w))
            if len(w) >= self.prefix_min_len:
                fts_terms.append(_ts_term(w[: max(5, len(w) - 3)]) + ":*")
        for r in refs if self.fts else ():
            for part in re.split(r"[^0-9\w]+", r):
                if part:
                    fts_terms.append(_ts_term(part))
        trigram = sorted({w for w in content if len(w) >= 5}, key=len, reverse=True)[: self.trigram_words]
        return {"fts": list(dict.fromkeys(fts_terms)), "refs": list(dict.fromkeys(refs)), "trigram": trigram}

    # ------------------------------------------------------------------ search
    def search(self, scope: AuthorizedScope, query: str, limit: int) -> list[SearchHit]:
        if not isinstance(scope, AuthorizedScope):
            raise ScopeMissing()
        if scope.is_empty:
            return []
        analysis = self.analyze(query)
        params: dict[str, Any] = {
            "ws": scope.workspace_id,
            "kbs": [str(k) for k in scope.knowledge_base_ids],
            "lim": limit,
        }
        scope_sql = (
            "c.workspace_id = :ws AND c.knowledge_base_id = ANY(CAST(:kbs AS uuid[])) "
            "AND d.deleted_at IS NULL AND d.current_version_id = c.version_id "
            "AND v.index_status = 'published' AND c.processing_revision = v.processing_revision "
            "AND k.status = 'active'"
        )
        if scope.document_ids is not None:
            scope_sql += " AND c.document_id = ANY(CAST(:docs AS uuid[]))"
            params["docs"] = [str(d) for d in scope.document_ids]
        joins = (
            "FROM chunks c JOIN documents d ON d.id = c.document_id AND d.workspace_id = c.workspace_id "
            "JOIN document_versions v ON v.id = c.version_id AND v.workspace_id = c.workspace_id "
            "JOIN knowledge_bases k ON k.id = c.knowledge_base_id AND k.workspace_id = c.workspace_id"
        )
        base = f"{joins} WHERE {scope_sql}"
        branches: dict[str, list[tuple[Any, float]]] = {}
        with self.engine.connect() as conn:
            if analysis["fts"]:
                params["tsq"] = " | ".join(analysis["fts"])
                sql = (
                    "SELECT c.id, ts_rank_cd(c.tsv, q, 1) AS score "
                    f"{joins} CROSS JOIN to_tsquery('simple', :tsq) AS q WHERE {scope_sql} "
                    "AND c.tsv @@ q ORDER BY score DESC, c.id LIMIT :lim"
                )
                branches["fts"] = [(r.id, float(r.score)) for r in conn.execute(text(sql), params)]
            if analysis["refs"]:
                conds, scores = [], []
                for i, ref in enumerate(analysis["refs"][:8]):
                    params[f"ref{i}"] = "%" + _like_escape(ref) + "%"
                    conds.append(f"c.lexical_text ILIKE :ref{i}")
                    scores.append(f"(c.lexical_text ILIKE :ref{i})::int")
                sql = (
                    f"SELECT c.id, ({' + '.join(scores)}) AS score {base} AND ({' OR '.join(conds)}) "
                    "ORDER BY score DESC, c.id LIMIT :lim"
                )
                branches["ref"] = [(r.id, float(r.score)) for r in conn.execute(text(sql), params)]
            if analysis["trigram"]:
                conds, scores = [], []
                for i, w in enumerate(analysis["trigram"]):
                    params[f"tw{i}"] = w
                    conds.append(f":tw{i} <% c.lexical_text")
                    scores.append(f"word_similarity(:tw{i}, c.lexical_text)")
                sql = (
                    f"SELECT c.id, ({' + '.join(scores)}) AS score {base} AND ({' OR '.join(conds)}) "
                    "ORDER BY score DESC, c.id LIMIT :lim"
                )
                branches["trigram"] = [(r.id, float(r.score)) for r in conn.execute(text(sql), params)]

        # Reciprocal-rank merge inside the lexical branch; exact references weigh double.
        weights = {"ref": 2.0, "fts": 1.0, "trigram": 0.5}
        fused: dict[Any, float] = {}
        for name, rows in branches.items():
            for rank, (cid, _score) in enumerate(rows, start=1):
                fused[cid] = fused.get(cid, 0.0) + weights[name] / (60 + rank)
        ordered = sorted(fused.items(), key=lambda kv: (-kv[1], str(kv[0])))[:limit]
        return [SearchHit(chunk_id=cid, rank=i, score=s, branch="lexical") for i, (cid, s) in enumerate(ordered, 1)]
