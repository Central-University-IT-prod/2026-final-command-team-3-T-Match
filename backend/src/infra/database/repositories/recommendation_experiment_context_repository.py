from backend.src.domain.interfaces.repositories.recommendation_experiment_context_repository_interface import (
    RecommendationExperimentContextRepositoryInterface,
)
from backend.src.models.recommendation_experiment_contexts import (
    RecommendationExperimentContext,
)
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession


class RecommendationExperimentContextRepository(RecommendationExperimentContextRepositoryInterface):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_recommendation_id(
        self,
        recommendation_id: str,
    ) -> RecommendationExperimentContext | None:
        stmt = select(RecommendationExperimentContext).where(
            RecommendationExperimentContext.recommendation_id == recommendation_id
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def save_context(
        self,
        context: RecommendationExperimentContext,
    ) -> RecommendationExperimentContext:
        existing = await self.get_by_recommendation_id(context.recommendation_id)
        if existing is None:
            try:
                self.session.add(context)
                await self.session.commit()
                await self.session.refresh(context)
                return context
            except IntegrityError:
                await self.session.rollback()
                existing = await self.get_by_recommendation_id(context.recommendation_id)
                if existing is None:
                    raise

        existing.experiment_key = context.experiment_key
        existing.variant = context.variant
        existing.model_version = context.model_version
        await self.session.commit()
        await self.session.refresh(existing)
        return existing
