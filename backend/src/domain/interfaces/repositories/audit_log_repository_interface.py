from abc import abstractmethod
from typing import Protocol

from backend.src.models.audit_log import AuditLog


class AuditLogRepositoryInterface(Protocol):
    @abstractmethod
    async def create(self, entry: AuditLog) -> AuditLog: ...

    @abstractmethod
    async def list_by_user(
        self,
        user_id: str,
        limit: int,
        offset: int,
    ) -> tuple[list[AuditLog], int]: ...

    @abstractmethod
    async def list_all(
        self,
        limit: int,
        offset: int,
        action: str | None = None,
    ) -> tuple[list[AuditLog], int]: ...
