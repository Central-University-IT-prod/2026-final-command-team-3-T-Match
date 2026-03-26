from abc import abstractmethod
from typing import Protocol

from backend.src.models.recommendation_experiment_contexts import (
    RecommendationExperimentContext,
)


class RecommendationExperimentContextRepositoryInterface(Protocol):
    @abstractmethod
    async def get_by_recommendation_id(
        self,
        recommendation_id: str,
    ) -> RecommendationExperimentContext | None: ...

    @abstractmethod
    async def save_context(
        self,
        context: RecommendationExperimentContext,
    ) -> RecommendationExperimentContext: ...
