from abc import abstractmethod
from typing import Protocol


class RecommendationBlacklistCacheInterface(Protocol):
    @abstractmethod
    async def add_user(
        self,
        owner_user_id: str,
        excluded_user_id: str,
    ) -> None: ...

    @abstractmethod
    async def remove_user(
        self,
        owner_user_id: str,
        excluded_user_id: str,
    ) -> None: ...

    @abstractmethod
    async def get_user_ids(self, owner_user_id: str) -> set[str]: ...
