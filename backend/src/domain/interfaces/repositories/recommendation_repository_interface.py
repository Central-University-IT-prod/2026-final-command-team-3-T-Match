from abc import abstractmethod
from typing import Protocol

from backend.src.models.recommendations import Recommendation


class RecommendationRepositoryInterface(Protocol):
    @abstractmethod
    async def get_next_for_user(
        self,
        user_id: str,
        exclude_ids: set[str],
    ) -> Recommendation | None: ...

    @abstractmethod
    async def create_recommendation(self, rec: Recommendation) -> Recommendation: ...

    @abstractmethod
    async def mark_shown(self, rec_id: str) -> Recommendation: ...

    @abstractmethod
    async def update_status(self, rec_id: str, status: str) -> Recommendation: ...

    @abstractmethod
    async def get_by_id(self, rec_id: str) -> Recommendation | None: ...

    @abstractmethod
    async def get_actioned_user_ids(self, user_id: str) -> set[str]: ...

    @abstractmethod
    async def get_seen_user_ids(self, user_id: str) -> set[str]: ...
