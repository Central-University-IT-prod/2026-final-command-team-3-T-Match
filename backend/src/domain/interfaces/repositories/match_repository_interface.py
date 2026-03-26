from abc import abstractmethod
from typing import Protocol

from backend.src.models.matches import Match


class MatchRepositoryInterface(Protocol):
    @abstractmethod
    async def create_match(self, match: Match) -> Match: ...

    @abstractmethod
    async def get_by_id(self, match_id: str) -> Match | None: ...

    @abstractmethod
    async def get_by_users(self, u1: str, u2: str) -> Match | None: ...

    @abstractmethod
    async def list_for_user(
        self,
        user_id: str,
        limit: int,
        offset: int,
    ) -> tuple[list[Match], int]: ...
