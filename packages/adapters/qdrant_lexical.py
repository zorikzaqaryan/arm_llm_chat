"""Keyword search in Qdrant: BM25-style sparse vectors in a dedicated collection, plus the PostgreSQL
exact-reference branch.

The collection is independent of the embedding profile (it is rebuilt from PostgreSQL chunk text without
re-embedding) and its name carries the encoder fingerprint, so an encoding change starts a new, empty
collection that `python -m api.cli rebuild-lexical` fills. IDF statistics are collection-wide (all
workspaces); filters scope every search, and candidates are re-validated against PostgreSQL before any
text is loaded.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from uuid import UUID

from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse
from sqlalchemy import Engine, text

from adapters.qdrant_index import _unavailable
from application.rag import rrf_fuse
from application.sparse import SparseEncoder
from domain.errors import ScopeMissing, ServiceUnavailable
from domain.models import AuthorizedScope, LexicalPoint, SearchHit
from domain.ports import LexicalIndex

_VECTOR = "text"
_KEYWORD_FIELDS = ("knowledge_base_id", "document_id", "document_version_id", "chunk_id")
_ERRORS = (UnexpectedResponse, ResponseHandlingException, OSError)


class QdrantLexicalIndex:
    def __init__(self, url: str, encoder: SparseEncoder, *, api_key: str | None = None, timeout: int = 30) -> None:
        self.client = QdrantClient(
            url=url, api_key=api_key, timeout=timeout, prefer_grpc=False, check_compatibility=False
        )
        self.encoder = encoder
        self.collection = f"chunks_lexical_{encoder.fingerprint}"
        self._ensured = False

    def ping(self) -> None:
        try:
            exists = self.client.collection_exists(self.collection)
        except _ERRORS as exc:
            raise _unavailable(exc) from exc
        if not exists:
            raise ServiceUnavailable("Բառային ինդեքսը պատրաստ չէ։", code="lexical_index_missing")

    def ensure_collection(self) -> None:
        if self._ensured:
            return
        name = self.collection
        try:
            if not self.client.collection_exists(name):
                self.client.create_collection(
                    name,
                    vectors_config={},
                    sparse_vectors_config={_VECTOR: models.SparseVectorParams(modifier=models.Modifier.IDF)},
                )
                self.client.create_payload_index(
                    name,
                    "workspace_id",
                    field_schema=models.KeywordIndexParams(type=models.KeywordIndexType.KEYWORD, is_tenant=True),
                )
                for field in _KEYWORD_FIELDS:
                    self.client.create_payload_index(name, field, field_schema=models.PayloadSchemaType.KEYWORD)
                self.client.create_payload_index(
                    name, "processing_revision", field_schema=models.PayloadSchemaType.INTEGER
                )
        except _ERRORS as exc:
            raise _unavailable(exc) from exc
        self._ensured = True

    def upsert(self, points: Sequence[LexicalPoint]) -> None:
        if not points:
            return
        structs = [
            models.PointStruct(
                id=str(p.chunk_id),
                vector={_VECTOR: models.SparseVector(indices=list(p.vector.indices), values=list(p.vector.values))},
                payload={
                    "workspace_id": str(p.workspace_id),
                    "knowledge_base_id": str(p.knowledge_base_id),
                    "document_id": str(p.document_id),
                    "document_version_id": str(p.document_version_id),
                    "chunk_id": str(p.chunk_id),
                    "processing_revision": p.processing_revision,
                },
            )
            for p in points
        ]
        try:
            self.client.upsert(self.collection, points=structs, wait=True)
        except _ERRORS as exc:
            raise _unavailable(exc) from exc

    @staticmethod
    def _scope_filter(scope: AuthorizedScope) -> models.Filter:
        must: list[models.Condition] = [
            models.FieldCondition(key="workspace_id", match=models.MatchValue(value=str(scope.workspace_id))),
            models.FieldCondition(
                key="knowledge_base_id", match=models.MatchAny(any=sorted(str(k) for k in scope.knowledge_base_ids))
            ),
        ]
        if scope.document_ids is not None:
            must.append(
                models.FieldCondition(
                    key="document_id", match=models.MatchAny(any=sorted(str(d) for d in scope.document_ids))
                )
            )
        return models.Filter(must=must)

    def search(self, scope: AuthorizedScope, query: str, limit: int) -> list[SearchHit]:
        if not isinstance(scope, AuthorizedScope):
            raise ScopeMissing()
        if scope.is_empty:
            return []
        vector = self.encoder.encode_query(query)
        if not vector.indices:
            return []
        try:
            res = self.client.query_points(
                self.collection,
                query=models.SparseVector(indices=list(vector.indices), values=list(vector.values)),
                using=_VECTOR,
                query_filter=self._scope_filter(scope),
                limit=limit,
                with_payload=["chunk_id", "workspace_id", "knowledge_base_id", "document_id"],
                with_vectors=False,
            )
        except _ERRORS as exc:
            raise _unavailable(exc) from exc
        hits: list[SearchHit] = []
        kb_ids = {str(k) for k in scope.knowledge_base_ids}
        for point in res.points:
            payload = point.payload or {}
            # Defense in depth: never trust that the server applied the filter.
            if payload.get("workspace_id") != str(scope.workspace_id) or payload.get("knowledge_base_id") not in kb_ids:
                continue
            if scope.document_ids is not None and UUID(payload["document_id"]) not in scope.document_ids:
                continue
            hits.append(
                SearchHit(
                    chunk_id=UUID(payload["chunk_id"]), rank=len(hits) + 1, score=float(point.score), branch="sparse"
                )
            )
        return hits

    def _delete(self, conditions: list[models.Condition]) -> None:
        try:
            if not self.client.collection_exists(self.collection):
                return
            self.client.delete(
                self.collection, points_selector=models.FilterSelector(filter=models.Filter(must=conditions)), wait=True
            )
        except _ERRORS as exc:
            raise _unavailable(exc) from exc

    @staticmethod
    def _match(key: str, value: UUID) -> models.FieldCondition:
        return models.FieldCondition(key=key, match=models.MatchValue(value=str(value)))

    def delete_version(self, workspace_id: UUID, version_id: UUID) -> None:
        self._delete([self._match("workspace_id", workspace_id), self._match("document_version_id", version_id)])

    def delete_document(self, workspace_id: UUID, document_id: UUID) -> None:
        self._delete([self._match("workspace_id", workspace_id), self._match("document_id", document_id)])

    def count_version(self, workspace_id: UUID, version_id: UUID) -> int:
        flt = models.Filter(
            must=[self._match("workspace_id", workspace_id), self._match("document_version_id", version_id)]
        )
        try:
            if not self.client.collection_exists(self.collection):
                return 0
            return int(self.client.count(self.collection, count_filter=flt, exact=True).count)
        except _ERRORS as exc:
            raise _unavailable(exc) from exc

    def iter_version_ids(self, workspace_id: UUID) -> Iterator[UUID]:
        try:
            if not self.client.collection_exists(self.collection):
                return
            facets = self.client.facet(
                self.collection,
                key="document_version_id",
                facet_filter=models.Filter(must=[self._match("workspace_id", workspace_id)]),
                limit=1_000_000,
                exact=True,
            )
        except _ERRORS as exc:
            raise _unavailable(exc) from exc
        for hit in facets.hits:
            yield UUID(str(hit.value))


_CURRENT_CHUNKS = text(
    "SELECT c.id, c.knowledge_base_id, c.document_id, c.version_id, c.processing_revision, c.lexical_text, "
    "d.display_name "
    "FROM chunks c JOIN documents d ON d.current_version_id = c.version_id AND d.deleted_at IS NULL "
    "JOIN document_versions v ON v.id = c.version_id AND v.processing_revision = c.processing_revision "
    "AND v.index_status = 'published' WHERE c.workspace_id = :ws ORDER BY c.version_id, c.ordinal"
)


def fill_from_postgres(store: QdrantLexicalIndex, engine: Engine, workspace_id: UUID, *, batch: int = 500) -> int:
    """Upsert every current published chunk of a workspace (streamed). Idempotent."""
    store.ensure_collection()
    count = 0
    with engine.connect() as conn:
        result = conn.execution_options(stream_results=True, yield_per=batch).execute(
            _CURRENT_CHUNKS, {"ws": workspace_id}
        )
        for part in result.partitions(batch):
            store.upsert(
                [
                    LexicalPoint(
                        r.id,
                        store.encoder.encode_document(r.lexical_text, r.display_name),
                        workspace_id,
                        r.knowledge_base_id,
                        r.document_id,
                        r.version_id,
                        r.processing_revision,
                    )
                    for r in part
                ]
            )
            count += len(part)
    return count


class ReferenceAndSparseIndex:
    """LexicalIndex over two branches: Qdrant sparse (words) and PostgreSQL exact references
    (substrings such as law numbers and quoted phrases). Exact references weigh double, as in the
    PostgreSQL-only index, but only when they are selective: fewer matches than the requested limit."""

    def __init__(self, sparse: LexicalIndex, references: LexicalIndex, *, reference_weight: float = 2.0) -> None:
        self.sparse = sparse
        self.references = references
        self.weights = {"ref": reference_weight, "sparse": 1.0}

    def search(self, scope: AuthorizedScope, query: str, limit: int) -> list[SearchHit]:
        if not isinstance(scope, AuthorizedScope):
            raise ScopeMissing()
        if scope.is_empty:
            return []
        references = self.references.search(scope, query, limit)
        if len(references) >= limit:
            # A year or a common quoted name matches more chunks than fit: the hits are in no useful order.
            references = []
        branches = {"sparse": self.sparse.search(scope, query, limit), "ref": references}
        fused = rrf_fuse(branches, k=60, weights=self.weights)[:limit]
        return [SearchHit(f.chunk_id, i, f.rrf_score, "lexical") for i, f in enumerate(fused, 1)]
