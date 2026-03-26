import logging
from dataclasses import dataclass

from backend.src.domain.interfaces.ml_client_interface import (
    MlClientInterface,
    RecommendationCandidate,
)
from backend.src.infra.ml.client import MlServiceUnavailableError

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class MlFailoverRecommendationResult:
    candidates: list[RecommendationCandidate]
    fallback_used: bool = False
    error_code: str | None = None


class MlFailoverClient(MlClientInterface):
    def __init__(self, primary: MlClientInterface, fallback: MlClientInterface):
        self.primary = primary
        self.fallback = fallback

    async def get_recommendations_with_metadata(
        self,
        user_id: str,
        limit: int = 10,
        age_min: int | None = None,
        age_max: int | None = None,
        gender_target: str | None = None,
    ) -> MlFailoverRecommendationResult:
        try:
            recommendations = await self.primary.get_recommendations(
                user_id=user_id,
                limit=limit,
                age_min=age_min,
                age_max=age_max,
                gender_target=gender_target,
            )
            return MlFailoverRecommendationResult(candidates=recommendations)
        except MlServiceUnavailableError:
            logger.warning(
                "Primary ML client unavailable for recommendations, falling back to local fallback client",
                exc_info=True,
            )
            fallback_recommendations = await self.fallback.get_recommendations(
                user_id=user_id,
                limit=limit,
                age_min=age_min,
                age_max=age_max,
                gender_target=gender_target,
            )
            return MlFailoverRecommendationResult(
                candidates=fallback_recommendations,
                fallback_used=True,
                error_code="service_unavailable",
            )

    async def get_recommendations(
        self,
        user_id: str,
        limit: int = 10,
        age_min: int | None = None,
        age_max: int | None = None,
        gender_target: str | None = None,
    ) -> list[RecommendationCandidate]:
        result = await self.get_recommendations_with_metadata(
            user_id=user_id,
            limit=limit,
            age_min=age_min,
            age_max=age_max,
            gender_target=gender_target,
        )
        return result.candidates

    async def update_actions_vector(
        self,
        actor_user_id: str,
        target_user_id: str,
        action_type: str,
    ) -> None:
        try:
            await self.primary.update_actions_vector(
                actor_user_id=actor_user_id,
                target_user_id=target_user_id,
                action_type=action_type,
            )
        except MlServiceUnavailableError:
            logger.warning(
                "Primary ML client unavailable for action update, falling back to local fallback client",
                exc_info=True,
            )
            await self.fallback.update_actions_vector(
                actor_user_id=actor_user_id,
                target_user_id=target_user_id,
                action_type=action_type,
            )

    async def update_transactions_vector(
        self,
        user_id: str,
        transactions: dict[str, object],
        *,
        age: int | None = None,
        gender: str | None = None,
    ) -> None:
        try:
            await self.primary.update_transactions_vector(
                user_id=user_id,
                transactions=transactions,
                age=age,
                gender=gender,
            )
        except MlServiceUnavailableError:
            logger.warning(
                "Primary ML client unavailable for transaction update, falling back to local fallback client",
                exc_info=True,
            )
            await self.fallback.update_transactions_vector(
                user_id=user_id,
                transactions=transactions,
                age=age,
                gender=gender,
            )

    async def create_user_vector(
        self,
        user_id: str,
        age: int | None,
        gender: str | None,
        transactions: dict[str, object],
    ) -> None:
        try:
            await self.primary.create_user_vector(
                user_id=user_id,
                age=age,
                gender=gender,
                transactions=transactions,
            )
        except MlServiceUnavailableError:
            logger.warning(
                "Primary ML client unavailable for user vector creation, falling back to local fallback client",
                exc_info=True,
            )
            await self.fallback.create_user_vector(
                user_id=user_id,
                age=age,
                gender=gender,
                transactions=transactions,
            )
