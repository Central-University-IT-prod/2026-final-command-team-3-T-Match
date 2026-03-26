from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

import numpy as np
from qdrant_client import AsyncQdrantClient
from qdrant_client.http import models

from .contracts import SearchCandidate, StoredUserVectors
from .vector_logic import normalize_vector


class QdrantUserStore:
    def __init__(
        self, client: AsyncQdrantClient, *, collection_name: str, vector_size: int
    ) -> None:
        self.client = client
        self.collection_name = collection_name
        self.vector_size = vector_size

    async def ensure_collection(self) -> None:
        exists = await self.client.collection_exists(self.collection_name)
        if exists:
            return

        await self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config={
                "user_vec": models.VectorParams(
                    size=self.vector_size, distance=models.Distance.COSINE
                ),
                "rec_vec": models.VectorParams(
                    size=self.vector_size, distance=models.Distance.COSINE
                ),
            },
        )

    async def get_user(self, user_id: str) -> StoredUserVectors | None:
        records = await self.client.retrieve(
            collection_name=self.collection_name,
            ids=[user_id],
            with_payload=True,
            with_vectors=True,
        )
        if not records:
            return None

        record = records[0]
        vectors = getattr(record, "vector", None) or {}
        if not isinstance(vectors, dict):
            return None
        payload = record.payload if isinstance(record.payload, Mapping) else {}

        user_vec = vectors.get("user_vec")
        rec_vec = vectors.get("rec_vec")
        if user_vec is None or rec_vec is None:
            return None

        return StoredUserVectors(
            user_id=str(record.id),
            user_vec=normalize_vector(user_vec),
            rec_vec=normalize_vector(rec_vec),
            age=self._payload_age(payload),
            gender=self._payload_gender(payload),
        )

    async def upsert_user(
        self,
        user_id: str,
        user_vec: np.ndarray,
        rec_vec: np.ndarray,
        *,
        age: int | None = None,
        gender: str | None = None,
    ) -> None:
        timestamp = datetime.now(UTC).isoformat()
        payload = {
            "user_id": user_id,
            "user_vec_updated_at": timestamp,
            "rec_vec_updated_at": timestamp,
        }
        payload.update(self._metadata_payload(age=age, gender=gender))
        await self.client.upsert(
            collection_name=self.collection_name,
            points=[
                models.PointStruct(
                    id=user_id,
                    vector={
                        "user_vec": normalize_vector(user_vec).tolist(),
                        "rec_vec": normalize_vector(rec_vec).tolist(),
                    },
                    payload=payload,
                )
            ],
        )

    async def update_user_vector(
        self,
        user_id: str,
        user_vec: np.ndarray,
        *,
        age: int | None = None,
        gender: str | None = None,
    ) -> None:
        await self.client.update_vectors(
            collection_name=self.collection_name,
            points=[
                models.PointVectors(
                    id=user_id,
                    vector={"user_vec": normalize_vector(user_vec).tolist()},
                )
            ],
        )
        payload = {"user_vec_updated_at": datetime.now(UTC).isoformat()}
        payload.update(self._metadata_payload(age=age, gender=gender))
        await self.client.set_payload(
            collection_name=self.collection_name,
            payload=payload,
            points=[user_id],
        )

    async def update_rec_vector(self, user_id: str, rec_vec: np.ndarray) -> None:
        await self.client.update_vectors(
            collection_name=self.collection_name,
            points=[
                models.PointVectors(
                    id=user_id,
                    vector={"rec_vec": normalize_vector(rec_vec).tolist()},
                )
            ],
        )
        await self.client.set_payload(
            collection_name=self.collection_name,
            payload={"rec_vec_updated_at": datetime.now(UTC).isoformat()},
            points=[user_id],
        )

    async def search_candidates(
        self, query_rec_vec: np.ndarray, *, limit: int
    ) -> list[SearchCandidate]:
        hits = await self.client.search(
            collection_name=self.collection_name,
            query_vector=("user_vec", normalize_vector(query_rec_vec).tolist()),
            limit=limit,
            with_payload=True,
            with_vectors=True,
        )

        candidates: list[SearchCandidate] = []
        for hit in hits:
            raw_vectors = getattr(hit, "vector", None)
            if isinstance(raw_vectors, dict):
                user_vec = raw_vectors.get("user_vec")
            else:
                user_vec = raw_vectors
            payload = getattr(hit, "payload", None)
            payload = payload if isinstance(payload, Mapping) else {}

            if user_vec is None:
                continue

            candidates.append(
                SearchCandidate(
                    user_id=str(hit.id),
                    user_vec=normalize_vector(user_vec),
                    search_score=float(getattr(hit, "score", 0.0)),
                    age=self._payload_age(payload),
                    gender=self._payload_gender(payload),
                )
            )

        return candidates

    def _metadata_payload(
        self, *, age: int | None, gender: str | None
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        if age is not None:
            payload["age"] = age
        if gender is not None:
            payload["gender"] = gender
        return payload

    def _payload_age(self, payload: Mapping[str, Any]) -> int | None:
        age = payload.get("age")
        return age if isinstance(age, int) and not isinstance(age, bool) else None

    def _payload_gender(self, payload: Mapping[str, Any]) -> str | None:
        gender = payload.get("gender")
        return gender if isinstance(gender, str) and gender.strip() else None
