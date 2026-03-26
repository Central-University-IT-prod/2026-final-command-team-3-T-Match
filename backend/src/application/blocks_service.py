from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from backend.src.application.experiment_service import ExperimentAssignmentService
from backend.src.domain.analytics import AnalyticsEvent, AnalyticsEventType
from backend.src.domain.exceptions import (
    AccessDeniedError,
    BadRequestError,
    ConflictError,
    EntityNotFoundError,
)
from backend.src.domain.interfaces.analytics_event_sink_interface import (
    AnalyticsEventSinkInterface,
)
from backend.src.domain.interfaces.repositories.block_repository_interface import (
    BlockRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.user_repository_interface import (
    UserRepositoryInterface,
)
from backend.src.models.audit_log import AuditAction
from backend.src.schemas.blocks import (
    BlockListResponse,
    BlockResponse,
    BlockUserPreview,
)

if TYPE_CHECKING:
    from backend.src.application.audit_service import AuditService


class BlocksService:
    def __init__(
        self,
        block_repository: BlockRepositoryInterface,
        user_repository: UserRepositoryInterface,
        analytics_sink: AnalyticsEventSinkInterface | None = None,
        experiment_assignment_service: ExperimentAssignmentService | None = None,
        audit_service: AuditService | None = None,
    ):
        self.block_repository = block_repository
        self.user_repository = user_repository
        self.analytics_sink = analytics_sink
        self.experiment_assignment_service = experiment_assignment_service
        self.audit_service = audit_service

    async def block_user(
        self, current_user_id: str, blocked_user_id: str, reason: str | None
    ) -> BlockResponse:
        if blocked_user_id == current_user_id:
            raise BadRequestError("Нельзя заблокировать самого себя")

        try:
            await self.user_repository.get(blocked_user_id)
        except EntityNotFoundError as exc:
            raise EntityNotFoundError("Пользователь для блокировки не найден") from exc

        existing_block = await self.block_repository.get_by_users(
            blocker_user_id=current_user_id,
            blocked_user_id=blocked_user_id,
        )
        if existing_block is not None:
            raise ConflictError("Пользователь уже заблокирован")

        block = await self.block_repository.create_with_closed_relationships(
            blocker_user_id=current_user_id,
            blocked_user_id=blocked_user_id,
            reason=reason,
            closed_at=datetime.now(UTC),
        )
        assignment = await self._get_existing_assignment(current_user_id)
        await self._track_event(
            AnalyticsEvent(
                event_type=AnalyticsEventType.block_created,
                experiment_key=assignment.experiment_key if assignment is not None else None,
                variant=assignment.variant if assignment is not None else None,
                user_id=current_user_id,
                target_user_id=blocked_user_id,
                payload={"reason": reason},
            )
        )
        await self._audit(
            user_id=current_user_id,
            action=AuditAction.block_created,
            entity_type="block",
            entity_id=block.id,
            target_user_id=blocked_user_id,
            details={"reason": reason},
        )
        return await self._build_block_response(block)

    async def get_my_blocks(self, current_user_id: str, page: int, size: int) -> BlockListResponse:
        offset = page * size
        blocks, total = await self.block_repository.list_by_blocker(
            blocker_user_id=current_user_id,
            limit=size,
            offset=offset,
        )

        return BlockListResponse(
            items=[await self._build_block_response(block) for block in blocks],
            total=total,
            page=page,
            size=size,
        )

    async def delete_block(self, current_user_id: str, block_id: str) -> None:
        block = await self.block_repository.get_by_id(block_id)
        if block is None:
            raise EntityNotFoundError("Блокировка не найдена")
        if block.blocker_user_id != current_user_id:
            raise AccessDeniedError("Недостаточно прав для удаления этой блокировки")

        await self.block_repository.delete_block(block)
        await self._audit(
            user_id=current_user_id,
            action=AuditAction.block_deleted,
            entity_type="block",
            entity_id=block_id,
            target_user_id=block.blocked_user_id,
        )

    async def _build_block_response(self, block) -> BlockResponse:
        blocked_user = await self.user_repository.get(block.blocked_user_id)

        return BlockResponse(
            id=block.id,
            blocker_user_id=block.blocker_user_id,
            blocked_user_id=block.blocked_user_id,
            blocked_user=BlockUserPreview(
                id=blocked_user.id,
                first_name=blocked_user.first_name or "",
                last_name=blocked_user.last_name or "",
                age=blocked_user.age,
                gender=blocked_user.gender,
                photo_url=blocked_user.photo_url,
            ),
            reason=block.reason,
            created_at=block.created_at,
        )

    async def _get_existing_assignment(self, user_id: str):
        if self.experiment_assignment_service is None:
            return None
        return await self.experiment_assignment_service.get_existing_assignment(user_id)

    async def _track_event(self, event: AnalyticsEvent) -> None:
        if self.analytics_sink is None:
            return
        await self.analytics_sink.publish(event)

    async def _audit(self, **kwargs) -> None:
        if self.audit_service is None:
            return
        await self.audit_service.log(**kwargs)
