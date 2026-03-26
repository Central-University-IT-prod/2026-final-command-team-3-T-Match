import numpy as np

from src.contracts import (
    InteractionUpdateRequest,
    RecommendationResponse,
    RecommendationRequest,
    SearchCandidate,
    StoredUserVectors,
    TransactionProcessRequest,
)
from src.service import MLWorker
from src.vector_logic import normalize_vector


class FakePreprocessor:
    def prepare_onnx_inputs(
        self, request: TransactionProcessRequest
    ) -> dict[str, np.ndarray]:
        return {"stub": np.array([len(request.mcc)], dtype=np.int64)}


class FakeEmbeddingModel:
    def __init__(self, vector: np.ndarray) -> None:
        self.vector = vector

    def encode(self, onnx_inputs: dict[str, np.ndarray]) -> np.ndarray:
        return self.vector


class FakeEventDeduplicator:
    def __init__(self) -> None:
        self._seen: set[str] = set()

    async def is_processed(self, event_id: str) -> bool:
        return event_id in self._seen

    async def mark_processed(self, event_id: str) -> None:
        self._seen.add(event_id)


class InMemoryStore:
    def __init__(self) -> None:
        self.users: dict[str, StoredUserVectors] = {}
        self.candidates: list[SearchCandidate] = []

    async def ensure_collection(self) -> None:
        return None

    async def get_user(self, user_id: str) -> StoredUserVectors | None:
        return self.users.get(user_id)

    async def upsert_user(
        self,
        user_id: str,
        user_vec: np.ndarray,
        rec_vec: np.ndarray,
        *,
        age: int | None = None,
        gender: str | None = None,
    ) -> None:
        self.users[user_id] = StoredUserVectors(
            user_id=user_id,
            user_vec=normalize_vector(user_vec),
            rec_vec=normalize_vector(rec_vec),
            age=age,
            gender=gender,
        )

    async def update_user_vector(
        self,
        user_id: str,
        user_vec: np.ndarray,
        *,
        age: int | None = None,
        gender: str | None = None,
    ) -> None:
        current = self.users[user_id]
        self.users[user_id] = StoredUserVectors(
            user_id=user_id,
            user_vec=normalize_vector(user_vec),
            rec_vec=current.rec_vec,
            age=current.age if age is None else age,
            gender=current.gender if gender is None else gender,
        )

    async def update_rec_vector(self, user_id: str, rec_vec: np.ndarray) -> None:
        current = self.users[user_id]
        self.users[user_id] = StoredUserVectors(
            user_id=user_id,
            user_vec=current.user_vec,
            rec_vec=normalize_vector(rec_vec),
        )

    async def search_candidates(
        self, query_rec_vec: np.ndarray, *, limit: int
    ) -> list[SearchCandidate]:
        return self.candidates[:limit]


class FailingStore(InMemoryStore):
    async def search_candidates(
        self, query_rec_vec: np.ndarray, *, limit: int
    ) -> list[SearchCandidate]:
        raise RuntimeError("qdrant unavailable")


class FakeBlacklistStore:
    def __init__(self, excluded_by_user: dict[str, set[str]] | None = None) -> None:
        self.excluded_by_user = excluded_by_user or {}

    async def get_user_ids(self, owner_user_id: str) -> set[str]:
        return set(self.excluded_by_user.get(owner_user_id, set()))


class SpyDriftMonitor:
    def __init__(self) -> None:
        self.transactions: list[TransactionProcessRequest] = []
        self.recommendations: list[dict[str, object]] = []
        self.interactions: list[tuple[InteractionUpdateRequest, bool]] = []

    def record_transaction(self, request: TransactionProcessRequest) -> None:
        self.transactions.append(request)

    def record_recommendation_result(
        self,
        *,
        ok: bool,
        response: RecommendationResponse,
        detail: str | None = None,
    ) -> None:
        self.recommendations.append(
            {
                "ok": ok,
                "matches": len(response.matches),
                "detail": detail,
            }
        )

    def record_interaction(
        self, request: InteractionUpdateRequest, *, applied: bool
    ) -> None:
        self.interactions.append((request, applied))


async def test_process_transaction_creates_user_with_both_vectors() -> None:
    vector = np.array([3.0, 4.0], dtype=np.float32)
    store = InMemoryStore()
    worker = MLWorker(
        preprocessor=FakePreprocessor(),
        embedding_model=FakeEmbeddingModel(vector),
        vector_store=store,
        deduplicator=FakeEventDeduplicator(),
    )

    response = await worker.process_transaction(
        TransactionProcessRequest(
            user_id="user-1",
            age=29,
            gender="FEMALE",
            mcc=[5411],
            reset_rec_vec=True,
        )
    )

    assert response.status == "ok"
    assert response.detail == "created"
    assert np.allclose(store.users["user-1"].user_vec, normalize_vector(vector))
    assert np.allclose(store.users["user-1"].rec_vec, normalize_vector(vector))
    assert store.users["user-1"].age == 29
    assert store.users["user-1"].gender == "FEMALE"


async def test_process_transaction_updates_only_user_vector() -> None:
    store = InMemoryStore()
    store.users["user-1"] = StoredUserVectors(
        user_id="user-1",
        user_vec=normalize_vector(np.array([1.0, 0.0], dtype=np.float32)),
        rec_vec=normalize_vector(np.array([0.0, 1.0], dtype=np.float32)),
    )
    worker = MLWorker(
        preprocessor=FakePreprocessor(),
        embedding_model=FakeEmbeddingModel(np.array([2.0, 2.0], dtype=np.float32)),
        vector_store=store,
        deduplicator=FakeEventDeduplicator(),
    )

    response = await worker.process_transaction(
        TransactionProcessRequest(user_id="user-1", mcc=[5411])
    )

    assert response.detail == "updated"
    assert np.allclose(
        store.users["user-1"].user_vec,
        normalize_vector(np.array([2.0, 2.0], dtype=np.float32)),
    )
    assert np.allclose(
        store.users["user-1"].rec_vec,
        normalize_vector(np.array([0.0, 1.0], dtype=np.float32)),
    )


async def test_process_transaction_updates_user_metadata_when_provided() -> None:
    store = InMemoryStore()
    store.users["user-1"] = StoredUserVectors(
        user_id="user-1",
        user_vec=normalize_vector(np.array([1.0, 0.0], dtype=np.float32)),
        rec_vec=normalize_vector(np.array([0.0, 1.0], dtype=np.float32)),
        age=24,
        gender="MALE",
    )
    worker = MLWorker(
        preprocessor=FakePreprocessor(),
        embedding_model=FakeEmbeddingModel(np.array([2.0, 2.0], dtype=np.float32)),
        vector_store=store,
        deduplicator=FakeEventDeduplicator(),
    )

    await worker.process_transaction(
        TransactionProcessRequest(user_id="user-1", age=25, gender="FEMALE", mcc=[5411])
    )

    assert store.users["user-1"].age == 25
    assert store.users["user-1"].gender == "FEMALE"


async def test_process_interaction_is_idempotent() -> None:
    store = InMemoryStore()
    store.users["user-1"] = StoredUserVectors(
        user_id="user-1",
        user_vec=normalize_vector(np.array([1.0, 0.0], dtype=np.float32)),
        rec_vec=normalize_vector(np.array([1.0, 0.0], dtype=np.float32)),
    )
    store.users["user-2"] = StoredUserVectors(
        user_id="user-2",
        user_vec=normalize_vector(np.array([0.0, 1.0], dtype=np.float32)),
        rec_vec=normalize_vector(np.array([0.0, 1.0], dtype=np.float32)),
    )
    deduplicator = FakeEventDeduplicator()
    worker = MLWorker(
        preprocessor=FakePreprocessor(),
        embedding_model=FakeEmbeddingModel(np.array([1.0, 0.0], dtype=np.float32)),
        vector_store=store,
        deduplicator=deduplicator,
    )

    first = await worker.process_interaction(
        InteractionUpdateRequest(
            event_id="evt-1",
            user_id="user-1",
            target_id="user-2",
            action="like",
        )
    )
    updated_once = store.users["user-1"].rec_vec.copy()
    second = await worker.process_interaction(
        InteractionUpdateRequest(
            event_id="evt-1",
            user_id="user-1",
            target_id="user-2",
            action="like",
        )
    )

    assert first.status == "updated"
    assert second.status == "duplicate"
    assert np.allclose(store.users["user-1"].rec_vec, updated_once)


async def test_get_recommendations_filters_self_and_excluded_users() -> None:
    store = InMemoryStore()
    store.users["user-1"] = StoredUserVectors(
        user_id="user-1",
        user_vec=normalize_vector(np.array([1.0, 0.0], dtype=np.float32)),
        rec_vec=normalize_vector(np.array([1.0, 0.0], dtype=np.float32)),
    )
    store.candidates = [
        SearchCandidate(
            user_id="user-1",
            user_vec=normalize_vector(np.array([1.0, 0.0], dtype=np.float32)),
            search_score=1.0,
            age=30,
            gender="MALE",
        ),
        SearchCandidate(
            user_id="user-2",
            user_vec=normalize_vector(np.array([0.9, 0.1], dtype=np.float32)),
            search_score=0.9,
            age=27,
            gender="FEMALE",
        ),
        SearchCandidate(
            user_id="user-3",
            user_vec=normalize_vector(np.array([0.8, 0.2], dtype=np.float32)),
            search_score=0.8,
            age=31,
            gender="FEMALE",
        ),
        SearchCandidate(
            user_id="user-4",
            user_vec=normalize_vector(np.array([0.0, 1.0], dtype=np.float32)),
            search_score=0.7,
            age=26,
            gender="MALE",
        ),
    ]
    worker = MLWorker(
        preprocessor=FakePreprocessor(),
        embedding_model=FakeEmbeddingModel(np.array([1.0, 0.0], dtype=np.float32)),
        vector_store=store,
        deduplicator=FakeEventDeduplicator(),
        recommendation_blacklist_store=FakeBlacklistStore({"user-1": {"user-3"}}),
        candidate_pool_limit=4,
    )

    response = await worker.get_recommendations(
        RecommendationRequest(user_id="user-1", limit=2)
    )

    assert response.ok is True
    assert response.detail is None
    assert [item.user_id for item in response.matches] == ["user-2", "user-4"]


async def test_worker_records_drift_events_for_transaction_recommendation_and_interaction() -> None:
    store = InMemoryStore()
    store.users["user-1"] = StoredUserVectors(
        user_id="user-1",
        user_vec=normalize_vector(np.array([1.0, 0.0], dtype=np.float32)),
        rec_vec=normalize_vector(np.array([1.0, 0.0], dtype=np.float32)),
    )
    store.users["user-2"] = StoredUserVectors(
        user_id="user-2",
        user_vec=normalize_vector(np.array([0.0, 1.0], dtype=np.float32)),
        rec_vec=normalize_vector(np.array([0.0, 1.0], dtype=np.float32)),
    )
    store.candidates = [
        SearchCandidate(
            user_id="user-2",
            user_vec=normalize_vector(np.array([0.9, 0.1], dtype=np.float32)),
            search_score=0.9,
            age=27,
            gender="FEMALE",
        )
    ]
    drift_monitor = SpyDriftMonitor()
    worker = MLWorker(
        preprocessor=FakePreprocessor(),
        embedding_model=FakeEmbeddingModel(np.array([1.0, 0.0], dtype=np.float32)),
        vector_store=store,
        deduplicator=FakeEventDeduplicator(),
        drift_monitor=drift_monitor,
    )

    transaction_request = TransactionProcessRequest(
        user_id="user-1",
        mcc=[5411],
        cat=[2],
        hour=[10],
        dow=[1],
        month=[1],
    )
    await worker.process_transaction(transaction_request)
    await worker.get_recommendations(RecommendationRequest(user_id="user-1", limit=1))
    interaction_request = InteractionUpdateRequest(
        event_id="evt-2",
        user_id="user-1",
        target_id="user-2",
        action="like",
    )
    await worker.process_interaction(interaction_request)

    assert drift_monitor.transactions == [transaction_request]
    assert drift_monitor.recommendations == [{"ok": True, "matches": 1, "detail": None}]
    assert drift_monitor.interactions == [(interaction_request, True)]


async def test_worker_records_recommendation_failure_for_missing_user() -> None:
    drift_monitor = SpyDriftMonitor()
    worker = MLWorker(
        preprocessor=FakePreprocessor(),
        embedding_model=FakeEmbeddingModel(np.array([1.0, 0.0], dtype=np.float32)),
        vector_store=InMemoryStore(),
        deduplicator=FakeEventDeduplicator(),
        drift_monitor=drift_monitor,
    )

    response = await worker.get_recommendations(
        RecommendationRequest(user_id="missing-user", limit=1)
    )

    assert response.ok is False
    assert response.detail == "user_not_found"
    assert response.matches == []
    assert drift_monitor.recommendations == [
        {"ok": False, "matches": 0, "detail": "user_not_found"}
    ]


async def test_get_recommendations_returns_not_ok_when_store_search_fails() -> None:
    store = FailingStore()
    store.users["user-1"] = StoredUserVectors(
        user_id="user-1",
        user_vec=normalize_vector(np.array([1.0, 0.0], dtype=np.float32)),
        rec_vec=normalize_vector(np.array([1.0, 0.0], dtype=np.float32)),
    )
    worker = MLWorker(
        preprocessor=FakePreprocessor(),
        embedding_model=FakeEmbeddingModel(np.array([1.0, 0.0], dtype=np.float32)),
        vector_store=store,
        deduplicator=FakeEventDeduplicator(),
    )

    response = await worker.get_recommendations(
        RecommendationRequest(user_id="user-1", limit=1)
    )

    assert response.ok is False
    assert response.matches == []
    assert response.detail == "ml_recommendations_unavailable"


async def test_get_recommendations_returns_not_ok_when_worker_is_unavailable() -> None:
    worker = MLWorker(
        preprocessor=FakePreprocessor(),
        embedding_model=FakeEmbeddingModel(np.array([1.0, 0.0], dtype=np.float32)),
        vector_store=InMemoryStore(),
        deduplicator=FakeEventDeduplicator(),
        available=False,
        availability_detail="embedding model init failed",
    )

    response = await worker.get_recommendations(
        RecommendationRequest(user_id="user-1", limit=1)
    )

    assert response.ok is False
    assert response.matches == []
    assert response.detail == "embedding model init failed"
