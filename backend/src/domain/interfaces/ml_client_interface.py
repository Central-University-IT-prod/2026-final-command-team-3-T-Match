from abc import abstractmethod
from dataclasses import dataclass
from typing import Protocol


@dataclass
class RecommendationCandidate:
    user_id: str
    score: float


class MlClientInterface(Protocol):
    @abstractmethod
    async def get_recommendations(
        self,
        user_id: str,
        limit: int = 2,
        age_min: int | None = None,
        age_max: int | None = None,
        gender_target: str | None = None,
    ) -> list[RecommendationCandidate]: ...

    @abstractmethod
    async def update_actions_vector(
        self,
        actor_user_id: str,
        target_user_id: str,
        action_type: str,
    ) -> None: ...

    @abstractmethod
    async def update_transactions_vector(
        self,
        user_id: str,
        transactions: dict[str, object],
        *,
        age: int | None = None,
        gender: str | None = None,
    ) -> None: ...

    @abstractmethod
    async def create_user_vector(
        self,
        user_id: str,
        age: int | None,
        gender: str | None,
        transactions: dict[str, object],
    ) -> None: ...
