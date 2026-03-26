from backend.src.domain.interfaces.repositories.match_experiment_context_repository_interface import (
    MatchExperimentContextRepositoryInterface,
)
from backend.src.models.match_experiment_contexts import MatchExperimentContext
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession


class MatchExperimentContextRepository(MatchExperimentContextRepositoryInterface):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_match_id(
        self,
        match_id: str,
    ) -> MatchExperimentContext | None:
        stmt = select(MatchExperimentContext).where(MatchExperimentContext.match_id == match_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def save_context(
        self,
        context: MatchExperimentContext,
    ) -> MatchExperimentContext:
        existing = await self.get_by_match_id(context.match_id)
        if existing is None:
            try:
                self.session.add(context)
                await self.session.commit()
                await self.session.refresh(context)
                return context
            except IntegrityError:
                await self.session.rollback()
                existing = await self.get_by_match_id(context.match_id)
                if existing is None:
                    raise

        existing.experiment_key = context.experiment_key
        existing.variant = context.variant
        existing.model_version = context.model_version
        await self.session.commit()
        await self.session.refresh(existing)
        return existing
