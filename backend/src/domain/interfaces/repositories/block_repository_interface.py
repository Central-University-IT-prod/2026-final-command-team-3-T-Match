from abc import abstractmethod
from datetime import datetime
from typing import Protocol

from backend.src.domain.interfaces.repositories.base_repository_interface import (
    BaseRepositoryInterface,
)
from backend.src.models.blocks import Block


class BlockRepositoryInterface(BaseRepositoryInterface, Protocol):
    @abstractmethod
    async def get_by_users(
        self,
        blocker_user_id: str,
        blocked_user_id: str,
    ) -> Block | None: ...

    @abstractmethod
    async def list_by_blocker(
        self,
        blocker_user_id: str,
        limit: int,
        offset: int,
    ) -> tuple[list[Block], int]: ...

    @abstractmethod
    async def get_by_id(self, block_id: str) -> Block | None: ...

    @abstractmethod
    async def create_with_closed_relationships(
        self,
        blocker_user_id: str,
        blocked_user_id: str,
        reason: str | None,
        closed_at: datetime,
    ) -> Block: ...

    @abstractmethod
    async def delete_block(self, block: Block) -> None: ...

    @abstractmethod
    async def get_all_blocked_user_ids(self, user_id: str) -> set[str]: ...
