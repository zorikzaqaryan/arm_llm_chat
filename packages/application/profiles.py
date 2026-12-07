"""Embedding profiles: one immutable profile (and physical collection) per model fingerprint."""

from __future__ import annotations

import uuid
from uuid import UUID

from domain.errors import ServiceUnavailable
from domain.models import EmbeddingProfile, EmbeddingServiceInfo
from domain.ports import EmbeddingClient, UnitOfWorkFactory, VectorIndex

_PROFILE_NS = uuid.UUID("6f1b2c3e-8a8e-4d0a-9d35-6a1f6b8f2a11")
POINT_NS = uuid.UUID("0c5e9f8e-2b7d-4f54-8f0e-5c8b0e9d7a42")
CHUNK_NS = uuid.UUID("b2a4e8c1-1d3f-4e6a-9b7c-3f2e1d0c9b8a")


def profile_from_info(info: EmbeddingServiceInfo) -> EmbeddingProfile:
    return EmbeddingProfile(
        id=uuid.uuid5(_PROFILE_NS, info.fingerprint),
        fingerprint=info.fingerprint,
        model=info.model,
        revision=info.revision,
        tokenizer_fingerprint=info.tokenizer_fingerprint,
        pooling=info.pooling,
        query_prefix=info.query_prefix,
        passage_prefix=info.passage_prefix,
        dimensions=info.dimensions,
        normalized=info.normalized,
        distance="cosine",
        max_tokens=info.max_tokens,
        collection_name=f"chunks_{info.fingerprint.replace('-', '_')}",
    )


def point_id(workspace_id: UUID, chunk_id: UUID, profile_fingerprint: str) -> UUID:
    return uuid.uuid5(POINT_NS, f"{workspace_id}:{chunk_id}:{profile_fingerprint}")


def chunk_id(version_id: UUID, processing_revision: int, chunker_fingerprint: str, ordinal: int) -> UUID:
    return uuid.uuid5(CHUNK_NS, f"{version_id}:{processing_revision}:{chunker_fingerprint}:{ordinal}")


class EmbeddingProfiles:
    def __init__(self, uow: UnitOfWorkFactory, embedder: EmbeddingClient, vectors: VectorIndex) -> None:
        self.uow = uow
        self.embedder = embedder
        self.vectors = vectors

    def ensure_active(self, workspace_id: UUID) -> EmbeddingProfile:
        """Return the workspace's active profile, creating it on first use.

        An active profile whose fingerprint differs from the running service is a hard error:
        switching models requires the migration runbook, never silent mixing in one collection.
        """
        info = self.embedder.info()
        with self.uow() as uow:
            ws = uow.workspaces.get(workspace_id)
            if ws is None:
                raise ServiceUnavailable("workspace missing")
            if ws.active_embedding_profile_id is not None:
                active = uow.profiles.get(ws.active_embedding_profile_id)
                if active is None or active.fingerprint != info.fingerprint:
                    raise ServiceUnavailable(
                        "Ակտիվ ներկառուցման պրոֆիլը չի համապատասխանում աշխատող մոդելին։",
                        code="embedding_profile_mismatch",
                    )
                self.vectors.ensure_collection(active)
                return active
            profile = uow.profiles.create(profile_from_info(info))
            self.vectors.ensure_collection(profile)
            uow.workspaces.set_active_profile(workspace_id, profile.id)
            uow.commit()
            return profile

    def active_for_query(self, workspace_id: UUID) -> EmbeddingProfile | None:
        with self.uow() as uow:
            ws = uow.workspaces.get(workspace_id)
            if ws is None or ws.active_embedding_profile_id is None:
                return None
            profile = uow.profiles.get(ws.active_embedding_profile_id)
        if profile is None:
            return None
        info = self.embedder.info()
        if info.fingerprint != profile.fingerprint:
            raise ServiceUnavailable(
                "Ներկառուցման մոդելը չի համապատասխանում ինդեքսին։", code="embedding_profile_mismatch"
            )
        return profile
