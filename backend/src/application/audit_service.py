import json
import logging

from backend.src.domain.interfaces.repositories.audit_log_repository_interface import (
    AuditLogRepositoryInterface,
)
from backend.src.models.audit_log import AuditAction, AuditLog
from backend.src.schemas.audit_log import AuditLogListResponse, AuditLogResponse

logger = logging.getLogger(__name__)


class AuditService:
    def __init__(self, repository: AuditLogRepositoryInterface):
        self.repository = repository

    async def log(
        self,
        *,
        user_id: str,
        action: AuditAction,
        entity_type: str | None = None,
        entity_id: str | None = None,
        target_user_id: str | None = None,
        details: dict | None = None,
    ) -> None:
        entry = AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            target_user_id=target_user_id,
            details=json.dumps(details, ensure_ascii=False) if details else None,
        )
        try:
            await self.repository.create(entry)
        except Exception:
            logger.warning(
                "Failed to write audit log: action=%s user=%s",
                action,
                user_id,
                exc_info=True,
            )

    async def get_user_log(self, user_id: str, page: int, size: int) -> AuditLogListResponse:
        offset = page * size
        entries, total = await self.repository.list_by_user(user_id, size, offset)
        return AuditLogListResponse(
            items=[self._to_response(e) for e in entries],
            total=total,
            page=page,
            size=size,
        )

    async def get_all_log(
        self, page: int, size: int, action: str | None = None
    ) -> AuditLogListResponse:
        offset = page * size
        entries, total = await self.repository.list_all(size, offset, action=action)
        return AuditLogListResponse(
            items=[self._to_response(e) for e in entries],
            total=total,
            page=page,
            size=size,
        )

    def _to_response(self, entry: AuditLog) -> AuditLogResponse:
        details = None
        if entry.details:
            try:
                details = json.loads(entry.details)
            except (json.JSONDecodeError, TypeError):
                details = {"raw": entry.details}

        return AuditLogResponse(
            id=entry.id,
            user_id=entry.user_id,
            action=entry.action,
            entity_type=entry.entity_type,
            entity_id=entry.entity_id,
            target_user_id=entry.target_user_id,
            details=details,
            created_at=entry.created_at,
        )
