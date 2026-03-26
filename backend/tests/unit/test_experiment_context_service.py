import pytest
from backend.src.application.experiment_context_service import ExperimentContextService
from backend.src.domain.experiments import ExperimentContext
from backend.src.models.match_experiment_contexts import MatchExperimentContext
from backend.src.models.recommendation_experiment_contexts import (
    RecommendationExperimentContext,
)

pytestmark = pytest.mark.anyio


class FakeRecommendationExperimentContextRepository:
    def __init__(self) -> None:
        self.rows: dict[str, RecommendationExperimentContext] = {}

    async def get_by_recommendation_id(
        self,
        recommendation_id: str,
    ) -> RecommendationExperimentContext | None:
        return self.rows.get(recommendation_id)

    async def save_context(
        self,
        context: RecommendationExperimentContext,
    ) -> RecommendationExperimentContext:
        self.rows[context.recommendation_id] = context
        return context


class FakeMatchExperimentContextRepository:
    def __init__(self) -> None:
        self.rows: dict[str, MatchExperimentContext] = {}

    async def get_by_match_id(self, match_id: str) -> MatchExperimentContext | None:
        return self.rows.get(match_id)

    async def save_context(
        self,
        context: MatchExperimentContext,
    ) -> MatchExperimentContext:
        self.rows[context.match_id] = context
        return context


async def test_experiment_context_service_saves_and_loads_contexts():
    service = ExperimentContextService(
        recommendation_context_repository=FakeRecommendationExperimentContextRepository(),
        match_context_repository=FakeMatchExperimentContextRepository(),
    )
    context = ExperimentContext(
        experiment_key="ranker_v1",
        variant="ml",
        model_version="ml-v1",
    )

    await service.save_recommendation_context("rec-1", context)
    await service.save_match_context("match-1", context)

    recommendation_context = await service.get_recommendation_context("rec-1")
    match_context = await service.get_match_context("match-1")

    assert recommendation_context == context
    assert match_context == context
