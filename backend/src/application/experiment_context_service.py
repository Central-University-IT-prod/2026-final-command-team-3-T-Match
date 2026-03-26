from __future__ import annotations

from backend.src.domain.experiments import ExperimentContext
from backend.src.domain.interfaces.repositories.match_experiment_context_repository_interface import (
    MatchExperimentContextRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.recommendation_experiment_context_repository_interface import (
    RecommendationExperimentContextRepositoryInterface,
)
from backend.src.models.match_experiment_contexts import MatchExperimentContext
from backend.src.models.recommendation_experiment_contexts import (
    RecommendationExperimentContext,
)


class ExperimentContextService:
    def __init__(
        self,
        recommendation_context_repository: RecommendationExperimentContextRepositoryInterface,
        match_context_repository: MatchExperimentContextRepositoryInterface,
    ) -> None:
        self.recommendation_context_repository = recommendation_context_repository
        self.match_context_repository = match_context_repository

    async def save_recommendation_context(
        self,
        recommendation_id: str,
        context: ExperimentContext | None,
    ) -> None:
        if context is None:
            return

        await self.recommendation_context_repository.save_context(
            RecommendationExperimentContext(
                recommendation_id=recommendation_id,
                experiment_key=context.experiment_key,
                variant=context.variant,
                model_version=context.model_version,
            )
        )

    async def get_recommendation_context(
        self,
        recommendation_id: str,
    ) -> ExperimentContext | None:
        row = await self.recommendation_context_repository.get_by_recommendation_id(
            recommendation_id
        )
        if row is None:
            return None
        return ExperimentContext(
            experiment_key=row.experiment_key,
            variant=row.variant,
            model_version=row.model_version,
        )

    async def save_match_context(
        self,
        match_id: str,
        context: ExperimentContext | None,
    ) -> None:
        if context is None:
            return

        await self.match_context_repository.save_context(
            MatchExperimentContext(
                match_id=match_id,
                experiment_key=context.experiment_key,
                variant=context.variant,
                model_version=context.model_version,
            )
        )

    async def get_match_context(
        self,
        match_id: str,
    ) -> ExperimentContext | None:
        row = await self.match_context_repository.get_by_match_id(match_id)
        if row is None:
            return None
        return ExperimentContext(
            experiment_key=row.experiment_key,
            variant=row.variant,
            model_version=row.model_version,
        )
