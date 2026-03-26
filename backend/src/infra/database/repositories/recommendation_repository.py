from datetime import UTC, datetime

from backend.src.domain.interfaces.repositories.recommendation_repository_interface import (
    RecommendationRepositoryInterface,
)
from backend.src.domain.state_machines import (
    RECOMMENDATION_TRANSITIONS,
    validate_transition,
)
from backend.src.infra.database.repositories.base_repository import BaseRepository
from backend.src.models.recommendations import Recommendation, RecommendationStatus
from backend.src.models.user_actions import UserAction
from sqlalchemy import select


class RecommendationRepository(BaseRepository, RecommendationRepositoryInterface):
    async def get_next_for_user(
        self,
        user_id: str,
        exclude_ids: set[str],
    ) -> Recommendation | None:
        stmt = select(Recommendation).where(
            Recommendation.user_id == user_id,
            Recommendation.status == RecommendationStatus.new,
        )
        if exclude_ids:
            stmt = stmt.where(Recommendation.recommended_user_id.notin_(exclude_ids))
        stmt = stmt.order_by(Recommendation.score.desc().nulls_last()).limit(1)

        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create_recommendation(self, rec: Recommendation) -> Recommendation:
        return await self.create(rec)

    async def mark_shown(self, rec_id: str) -> Recommendation:
        stmt = select(Recommendation).where(Recommendation.id == rec_id)
        rec = (await self.session.execute(stmt)).scalar_one_or_none()
        if rec is None:
            return None
        validate_transition(
            RECOMMENDATION_TRANSITIONS, rec.status, RecommendationStatus.shown, "recommendation"
        )
        rec.status = RecommendationStatus.shown
        rec.shown_at = datetime.now(UTC)
        await self.session.commit()
        await self.session.refresh(rec)
        return rec

    async def update_status(self, rec_id: str, status: str) -> Recommendation:
        stmt = select(Recommendation).where(Recommendation.id == rec_id)
        rec = (await self.session.execute(stmt)).scalar_one_or_none()
        if rec is None:
            return None
        validate_transition(RECOMMENDATION_TRANSITIONS, rec.status, status, "recommendation")
        rec.status = status
        await self.session.commit()
        await self.session.refresh(rec)
        return rec

    async def get_by_id(self, rec_id: str) -> Recommendation | None:
        stmt = select(Recommendation).where(Recommendation.id == rec_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_actioned_user_ids(self, user_id: str) -> set[str]:
        stmt = (
            select(UserAction.target_user_id)
            .where(
                UserAction.actor_user_id == user_id,
            )
            .distinct()
        )
        result = await self.session.execute(stmt)
        return set(result.scalars().all())

    async def get_seen_user_ids(self, user_id: str) -> set[str]:
        stmt = (
            select(Recommendation.recommended_user_id)
            .where(
                Recommendation.user_id == user_id,
                Recommendation.status != RecommendationStatus.new,
            )
            .distinct()
        )
        result = await self.session.execute(stmt)
        return set(result.scalars().all())
