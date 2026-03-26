from abc import abstractmethod
from typing import Protocol

from backend.src.models.user_actions import UserAction


class ActionRepositoryInterface(Protocol):
    @abstractmethod
    async def create_action(self, action: UserAction) -> UserAction: ...

    @abstractmethod
    async def get_by_actor_and_target(
        self,
        actor_id: str,
        target_id: str,
    ) -> UserAction | None: ...

    @abstractmethod
    async def has_mutual_like(self, u1: str, u2: str) -> bool: ...

    @abstractmethod
    async def get_history(
        self,
        user_id: str,
        limit: int,
        offset: int,
        direction: str | None = None,
        action_type: str | None = None,
    ) -> tuple[list[UserAction], int]: ...
