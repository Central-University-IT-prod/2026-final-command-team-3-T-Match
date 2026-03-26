import logging
import random

from backend.src.domain.interfaces.ml_client_interface import (
    MlClientInterface,
    RecommendationCandidate,
)
from backend.src.domain.interfaces.recommendation_blacklist_cache_interface import (
    RecommendationBlacklistCacheInterface,
)
from backend.src.models.users import UserGender, Users
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


class MlFallbackClient(MlClientInterface):
    def __init__(
        self,
        session: AsyncSession,
        recommendation_blacklist_cache: RecommendationBlacklistCacheInterface | None = None,
    ):
        self.session = session
        self.recommendation_blacklist_cache = recommendation_blacklist_cache

    async def get_recommendations(
        self,
        user_id: str,
        limit: int = 10,
        age_min: int | None = None,
        age_max: int | None = None,
        gender_target: str | None = None,
    ) -> list[RecommendationCandidate]:
        cached_exclude = set()
        if self.recommendation_blacklist_cache is not None:
            try:
                cached_exclude = await self.recommendation_blacklist_cache.get_user_ids(user_id)
            except Exception:
                logger.warning(
                    "Failed to load recommendation blacklist cache for user %s",
                    user_id,
                    exc_info=True,
                )

        all_exclude = cached_exclude | {user_id}

        stmt = select(Users)
        if all_exclude:
            stmt = stmt.where(Users.id.notin_(all_exclude))
        if age_min is not None:
            stmt = stmt.where(Users.age.is_not(None), Users.age >= age_min)
        if age_max is not None:
            stmt = stmt.where(Users.age.is_not(None), Users.age <= age_max)
        if gender_target is not None:
            stmt = stmt.where(Users.gender == self._parse_gender(gender_target))
        stmt = stmt.limit(limit)

        result = await self.session.execute(stmt)
        users = result.scalars().all()

        candidates = [
            RecommendationCandidate(
                user_id=user.id,
                score=round(random.uniform(0.5, 1.0), 2),
            )
            for user in users
        ]
        candidates.sort(key=lambda candidate: candidate.score, reverse=True)
        return candidates

    async def update_actions_vector(
        self,
        actor_user_id: str,
        target_user_id: str,
        action_type: str,
    ) -> None:
        logger.info(
            "Fallback ML notification: user %s performed %s on user %s",
            actor_user_id,
            action_type,
            target_user_id,
        )

    async def update_transactions_vector(
        self,
        user_id: str,
        transactions: dict[str, object],
        *,
        age: int | None = None,
        gender: str | None = None,
    ) -> None:
        logger.info(
            "Fallback ML transactions vector update: user %s with %s transactions, age=%s, gender=%s",
            user_id,
            len(transactions.get("mcc", [])),
            age,
            gender,
        )

    async def create_user_vector(
        self,
        user_id: str,
        age: int | None,
        gender: str | None,
        transactions: dict[str, object],
    ) -> None:
        logger.info(
            "Fallback ML create user vector: user %s, age=%s, gender=%s, transactions=%s",
            user_id,
            age,
            gender,
            len(transactions.get("mcc", [])),
        )

    def _parse_gender(self, value: str) -> UserGender | str:
        try:
            return UserGender(value)
        except ValueError:
            return value
