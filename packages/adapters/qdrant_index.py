"""Qdrant VectorIndex adapter. Filters are built here, only from an AuthorizedScope.

Qdrant filters scope the search; they are not authentication. Candidates are re-validated
against PostgreSQL before any text is loaded.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from uuid import UUID

from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import ResponseHandlingException, UnexpectedResponse

from domain.errors import ScopeMissing, ServiceUnavailable
from domain.models import AuthorizedScope, EmbeddingProfile, SearchHit, VectorPoint

_DISTANCE = {"cosine": models.Distance.COSINE, "dot": models.Distance.DOT, "euclid": models.Distance.EUCLID}
_KEYWORD_FIELDS = ("knowledge_base_id", "document_id", "document_version_id", "chunk_id", "embedding_profile_id")


def _unavailable(exc: Exception) -> ServiceUnavailable:
    return ServiceUnavailable("Որոնման ծառայությունը անհասանելի է։", code="search_unavailable")


class QdrantVectorIndex:
    def __init__(self, url: str, *, api_key: str | None = None, timeout: int = 30) -> None:
        self.client = QdrantClient(
            url=url, api_key=api_key, timeout=timeout, prefer_grpc=False, check_compatibility=False
        )
        self._ensured: set[str] = set()

    def ping(self) -> None:
        try:
            self.client.get_collections()
        except (UnexpectedResponse, ResponseHandlingException, OSError) as exc:
            raise _unavailable(exc) from exc

    def ensure_collection(self, profile: EmbeddingProfile) -> None:
        name = profile.collection_name
        if name in self._ensured:
            return
        try:
            if not self.client.collection_exists(name):
                self.client.create_collection(
                    name,
                    vectors_config=models.VectorParams(size=profile.dimensions, distance=_DISTANCE[profile.distance]),
                    hnsw_config=models.HnswConfigDiff(payload_m=16, m=16),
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
            info = self.client.get_collection(name)
        except (UnexpectedResponse, ResponseHandlingException, OSError) as exc:
            raise _unavailable(exc) from exc
        params = info.config.params.vectors
        size = getattr(params, "size", None)
        distance = getattr(params, "distance", None)
        if size != profile.dimensions or distance != _DISTANCE[profile.distance]:
            raise ServiceUnavailable(
                f"collection {name} has size={size} distance={distance}, profile expects "
                f"{profile.dimensions}/{profile.distance}",
                code="vector_collection_mismatch",
            )
        self._ensured.add(name)

    def upsert(self, profile: EmbeddingProfile, points: Sequence[VectorPoint]) -> None:
        if not points:
            return
        structs = [
            models.PointStruct(
                id=str(p.point_id),
                vector=list(p.vector),
                payload={
                    "workspace_id": str(p.workspace_id),
                    "knowledge_base_id": str(p.knowledge_base_id),
                    "document_id": str(p.document_id),
                    "document_version_id": str(p.document_version_id),
                    "chunk_id": str(p.chunk_id),
                    "embedding_profile_id": str(p.embedding_profile_id),
                    "processing_revision": p.processing_revision,
                },
            )
            for p in points
        ]
        try:
            self.client.upsert(profile.collection_name, points=structs, wait=True)
        except (UnexpectedResponse, ResponseHandlingException, OSError) as exc:
            raise _unavailable(exc) from exc

    @staticmethod
    def _scope_filter(profile: EmbeddingProfile, scope: AuthorizedScope) -> models.Filter:
        must: list[models.Condition] = [
            models.FieldCondition(key="workspace_id", match=models.MatchValue(value=str(scope.workspace_id))),
            models.FieldCondition(
                key="knowledge_base_id", match=models.MatchAny(any=sorted(str(k) for k in scope.knowledge_base_ids))
            ),
            models.FieldCondition(key="embedding_profile_id", match=models.MatchValue(value=str(profile.id))),
        ]
        if scope.document_ids is not None:
            must.append(
                models.FieldCondition(
                    key="document_id", match=models.MatchAny(any=sorted(str(d) for d in scope.document_ids))
                )
            )
        return models.Filter(must=must)

    def search(
        self, profile: EmbeddingProfile, scope: AuthorizedScope, vector: Sequence[float], limit: int
    ) -> list[SearchHit]:
        if not isinstance(scope, AuthorizedScope):
            raise ScopeMissing()
        if scope.is_empty:
            return []
        try:
            res = self.client.query_points(
                profile.collection_name,
                query=list(vector),
                query_filter=self._scope_filter(profile, scope),
                limit=limit,
                with_payload=["chunk_id", "workspace_id", "knowledge_base_id", "document_id"],
                with_vectors=False,
            )
        except (UnexpectedResponse, ResponseHandlingException, OSError) as exc:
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
                    chunk_id=UUID(payload["chunk_id"]), rank=len(hits) + 1, score=float(point.score), branch="dense"
                )
            )
        return hits

    def _delete(self, profile: EmbeddingProfile, conditions: list[models.Condition]) -> None:
        try:
            if not self.client.collection_exists(profile.collection_name):
                return
            self.client.delete(
                profile.collection_name,
                points_selector=models.FilterSelector(filter=models.Filter(must=conditions)),
                wait=True,
            )
        except (UnexpectedResponse, ResponseHandlingException, OSError) as exc:
            raise _unavailable(exc) from exc

    def delete_version(self, profile: EmbeddingProfile, workspace_id: UUID, version_id: UUID) -> None:
        self._delete(
            profile,
            [
                models.FieldCondition(key="workspace_id", match=models.MatchValue(value=str(workspace_id))),
                models.FieldCondition(key="document_version_id", match=models.MatchValue(value=str(version_id))),
            ],
        )

    def delete_document(self, profile: EmbeddingProfile, workspace_id: UUID, document_id: UUID) -> None:
        self._delete(
            profile,
            [
                models.FieldCondition(key="workspace_id", match=models.MatchValue(value=str(workspace_id))),
                models.FieldCondition(key="document_id", match=models.MatchValue(value=str(document_id))),
            ],
        )

    def count_version(self, profile: EmbeddingProfile, workspace_id: UUID, version_id: UUID) -> int:
        try:
            res = self.client.count(
                profile.collection_name,
                count_filter=models.Filter(
                    must=[
                        models.FieldCondition(key="workspace_id", match=models.MatchValue(value=str(workspace_id))),
                        models.FieldCondition(
                            key="document_version_id", match=models.MatchValue(value=str(version_id))
                        ),
                    ]
                ),
                exact=True,
            )
        except (UnexpectedResponse, ResponseHandlingException, OSError) as exc:
            raise _unavailable(exc) from exc
        return int(res.count)

    def iter_version_ids(self, profile: EmbeddingProfile, workspace_id: UUID) -> Iterator[UUID]:
        if not self.client.collection_exists(profile.collection_name):
            return
        seen: set[str] = set()
        offset = None
        flt = models.Filter(
            must=[models.FieldCondition(key="workspace_id", match=models.MatchValue(value=str(workspace_id)))]
        )
        while True:
            points, offset = self.client.scroll(
                profile.collection_name,
                scroll_filter=flt,
                limit=1000,
                offset=offset,
                with_payload=["document_version_id"],
                with_vectors=False,
            )
            for p in points:
                vid = (p.payload or {}).get("document_version_id")
                if vid and vid not in seen:
                    seen.add(vid)
                    yield UUID(vid)
            if offset is None:
                break
