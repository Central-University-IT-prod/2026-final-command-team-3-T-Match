from types import SimpleNamespace

import numpy as np

from src.qdrant_store import QdrantUserStore
from src.vector_logic import normalize_vector


class FakeQdrantClient:
    def __init__(self) -> None:
        self.upsert_calls: list[dict] = []
        self.search_hits: list[object] = []
        self.retrieve_records: list[object] = []

    async def upsert(self, **kwargs) -> None:
        self.upsert_calls.append(kwargs)

    async def retrieve(self, **kwargs) -> list[object]:
        return self.retrieve_records

    async def search(self, **kwargs) -> list[object]:
        return self.search_hits

    async def update_vectors(self, **kwargs) -> None:
        return None

    async def set_payload(self, **kwargs) -> None:
        return None


async def test_upsert_user_stores_age_and_gender_in_qdrant_payload() -> None:
    client = FakeQdrantClient()
    store = QdrantUserStore(client, collection_name="users", vector_size=2)

    await store.upsert_user(
        "user-1",
        np.array([1.0, 0.0], dtype=np.float32),
        np.array([0.0, 1.0], dtype=np.float32),
        age=28,
        gender="FEMALE",
    )

    point = client.upsert_calls[0]["points"][0]
    assert point.payload["user_id"] == "user-1"
    assert point.payload["age"] == 28
    assert point.payload["gender"] == "FEMALE"


async def test_get_user_reads_age_and_gender_from_payload() -> None:
    client = FakeQdrantClient()
    client.retrieve_records = [
        SimpleNamespace(
            id="user-2",
            vector={
                "user_vec": [3.0, 4.0],
                "rec_vec": [4.0, 3.0],
            },
            payload={"age": 34, "gender": "MALE"},
        )
    ]
    store = QdrantUserStore(client, collection_name="users", vector_size=2)

    result = await store.get_user("user-2")

    assert result is not None
    assert result.age == 34
    assert result.gender == "MALE"
    assert np.allclose(
        result.user_vec, normalize_vector(np.array([3.0, 4.0], dtype=np.float32))
    )
    assert np.allclose(
        result.rec_vec, normalize_vector(np.array([4.0, 3.0], dtype=np.float32))
    )


async def test_search_candidates_reads_age_and_gender_from_payload() -> None:
    client = FakeQdrantClient()
    client.search_hits = [
        SimpleNamespace(
            id="user-3",
            vector={"user_vec": [0.0, 1.0]},
            score=0.77,
            payload={"age": 25, "gender": "FEMALE"},
        )
    ]
    store = QdrantUserStore(client, collection_name="users", vector_size=2)

    result = await store.search_candidates(
        np.array([1.0, 0.0], dtype=np.float32), limit=5
    )

    assert len(result) == 1
    assert result[0].user_id == "user-3"
    assert result[0].age == 25
    assert result[0].gender == "FEMALE"
    assert result[0].search_score == 0.77
