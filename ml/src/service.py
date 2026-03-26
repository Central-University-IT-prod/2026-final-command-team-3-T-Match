from __future__ import annotations

import logging
from typing import Protocol

import numpy as np

from .contracts import (
    InteractionUpdateRequest,
    RecommendationRequest,
    RecommendationResponse,
    SearchCandidate,
    StatusResponse,
    StoredUserVectors,
    TransactionProcessRequest,
)
from .vector_logic import RecommendationScorer, VectorUpdater, normalize_vector

logger = logging.getLogger(__name__)


class UserEmbeddingModel(Protocol):
    def encode(self, onnx_inputs: dict[str, np.ndarray]) -> np.ndarray: ...


class UserVectorStore(Protocol):
    async def ensure_collection(self) -> None: ...

    async def get_user(self, user_id: str) -> StoredUserVectors | None: ...

    async def upsert_user(
        self,
        user_id: str,
        user_vec: np.ndarray,
        rec_vec: np.ndarray,
        *,
        age: int | None = None,
        gender: str | None = None,
    ) -> None: ...

    async def update_user_vector(
        self,
        user_id: str,
        user_vec: np.ndarray,
        *,
        age: int | None = None,
        gender: str | None = None,
    ) -> None: ...

    async def update_rec_vector(self, user_id: str, rec_vec: np.ndarray) -> None: ...

    async def search_candidates(
        self, query_rec_vec: np.ndarray, *, limit: int
    ) -> list[SearchCandidate]: ...


class EventDeduplicator(Protocol):
    async def is_processed(self, event_id: str) -> bool: ...

    async def mark_processed(self, event_id: str) -> None: ...


class RequestPreprocessor(Protocol):
    def prepare_onnx_inputs(
        self, request: TransactionProcessRequest
    ) -> dict[str, np.ndarray]: ...


class DriftMonitor(Protocol):
    def record_transaction(self, request: TransactionProcessRequest) -> None: ...

    def record_recommendation_result(
        self,
        *,
        ok: bool,
        response: RecommendationResponse,
        detail: str | None = None,
    ) -> None: ...

    def record_interaction(
        self, request: InteractionUpdateRequest, *, applied: bool
    ) -> None: ...


class RecommendationBlacklistStore(Protocol):
    async def get_user_ids(self, owner_user_id: str) -> set[str]: ...


class MLWorker:
    def __init__(
        self,
        *,
        preprocessor: RequestPreprocessor,
        embedding_model: UserEmbeddingModel,
        vector_store: UserVectorStore,
        deduplicator: EventDeduplicator,
        recommendation_blacklist_store: RecommendationBlacklistStore | None = None,
        vector_updater: VectorUpdater | None = None,
        recommendation_scorer: RecommendationScorer | None = None,
        drift_monitor: DriftMonitor | None = None,
        candidate_pool_limit: int = 100,
        available: bool = True,
        availability_detail: str | None = None,
    ) -> None:
        self.preprocessor = preprocessor
        self.embedding_model = embedding_model
        self.vector_store = vector_store
        self.deduplicator = deduplicator
        self.recommendation_blacklist_store = recommendation_blacklist_store
        self.vector_updater = vector_updater or VectorUpdater()
        self.recommendation_scorer = recommendation_scorer or RecommendationScorer()
        self.drift_monitor = drift_monitor
        self.candidate_pool_limit = candidate_pool_limit
        self.available = available
        self.availability_detail = availability_detail

    async def process_transaction(
        self, request: TransactionProcessRequest
    ) -> StatusResponse:
        if not self.available:
            return StatusResponse(
                status="unavailable",
                detail=self.availability_detail or "ml service unavailable",
            )
        self._record_transaction_drift(request)
        onnx_inputs = self.preprocessor.prepare_onnx_inputs(request)
        user_vec = normalize_vector(self.embedding_model.encode(onnx_inputs))
        existing = await self.vector_store.get_user(request.user_id)
        age = request.age if "age" in request.model_fields_set else None
        gender = request.gender if "gender" in request.model_fields_set else None

        if existing is None or request.reset_rec_vec:
            await self.vector_store.upsert_user(
                request.user_id,
                user_vec,
                user_vec,
                age=age,
                gender=gender,
            )
            detail = "created" if existing is None else "reset"
            return StatusResponse(status="ok", detail=detail)

        await self.vector_store.update_user_vector(
            request.user_id,
            user_vec,
            age=age,
            gender=gender,
        )
        return StatusResponse(status="ok", detail="updated")

    async def process_interaction(
        self, request: InteractionUpdateRequest
    ) -> StatusResponse:
        if not self.available:
            return StatusResponse(
                status="unavailable",
                detail=self.availability_detail or "ml service unavailable",
            )
        if await self.deduplicator.is_processed(request.event_id):
            return StatusResponse(status="duplicate", detail="event already processed")

        current_user = await self.vector_store.get_user(request.user_id)
        if current_user is None:
            return StatusResponse(status="user_not_found")

        target_user = await self.vector_store.get_user(request.target_id)
        if target_user is None:
            return StatusResponse(status="target_not_found")

        new_rec_vec = self.vector_updater.update(
            current_user.rec_vec,
            target_user.user_vec,
            request.action.value,
        )
        await self.vector_store.update_rec_vector(request.user_id, new_rec_vec)
        await self.deduplicator.mark_processed(request.event_id)
        self._record_interaction_drift(request, applied=True)
        return StatusResponse(status="updated")

    async def get_recommendations(
        self, request: RecommendationRequest
    ) -> RecommendationResponse:
        if not self.available:
            response = RecommendationResponse(
                ok=False,
                detail=self.availability_detail or "ml service unavailable",
            )
            self._record_recommendation_drift(
                response,
                ok=False,
                detail=response.detail,
            )
            return response
        try:
            current_user = await self.vector_store.get_user(request.user_id)
            if current_user is None:
                response = RecommendationResponse(
                    ok=False,
                    detail="user_not_found",
                )
                self._record_recommendation_drift(
                    response,
                    ok=False,
                    detail=response.detail,
                )
                return response

            search_limit = max(self.candidate_pool_limit, request.limit)
            candidates = await self.vector_store.search_candidates(
                current_user.rec_vec,
                limit=search_limit,
            )
            candidates = [
                candidate
                for candidate in candidates
                if self._matches_candidate_filters(
                    candidate,
                    age_min=request.age_min,
                    age_max=request.age_max,
                    gender_target=request.gender_target,
                )
            ]
            excluded = {request.user_id}
            if self.recommendation_blacklist_store is not None:
                try:
                    excluded |= await self.recommendation_blacklist_store.get_user_ids(
                        request.user_id
                    )
                except Exception:
                    logger.warning(
                        "Failed to load recommendation blacklist for user %s",
                        request.user_id,
                        exc_info=True,
                    )

            response = RecommendationResponse(
                ok=True,
                matches=self.recommendation_scorer.rank(
                    current_user.user_vec,
                    current_user.rec_vec,
                    candidates,
                    limit=request.limit,
                    exclude_user_ids=excluded,
                )
            )
            self._record_recommendation_drift(response, ok=True)
            return response
        except Exception:
            logger.exception(
                "Failed to build recommendations for user %s",
                request.user_id,
            )
            response = RecommendationResponse(
                ok=False,
                detail="ml_recommendations_unavailable",
            )
            self._record_recommendation_drift(
                response,
                ok=False,
                detail=response.detail,
            )
            return response

    def _matches_candidate_filters(
        self,
        candidate: SearchCandidate,
        *,
        age_min: int | None,
        age_max: int | None,
        gender_target: str | None,
    ) -> bool:
        if age_min is not None and (candidate.age is None or candidate.age < age_min):
            return False
        if age_max is not None and (candidate.age is None or candidate.age > age_max):
            return False
        if gender_target is not None and candidate.gender != gender_target:
            return False
        return True

    def _record_transaction_drift(self, request: TransactionProcessRequest) -> None:
        if self.drift_monitor is None:
            return
        self.drift_monitor.record_transaction(request)

    def _record_recommendation_drift(
        self,
        response: RecommendationResponse,
        *,
        ok: bool,
        detail: str | None = None,
    ) -> None:
        if self.drift_monitor is None:
            return
        self.drift_monitor.record_recommendation_result(
            ok=ok,
            response=response,
            detail=detail,
        )

    def _record_interaction_drift(
        self, request: InteractionUpdateRequest, *, applied: bool
    ) -> None:
        if self.drift_monitor is None:
            return
        self.drift_monitor.record_interaction(request, applied=applied)
