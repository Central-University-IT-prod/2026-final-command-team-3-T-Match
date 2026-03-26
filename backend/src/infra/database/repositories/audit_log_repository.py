from backend.src.domain.interfaces.repositories.audit_log_repository_interface import (
    AuditLogRepositoryInterface,
)
from backend.src.models.audit_log import AuditLog
from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession


class AuditLogRepository(AuditLogRepositoryInterface):
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, entry: AuditLog) -> AuditLog:
        db_obj = AuditLog(**entry.model_dump())
        self.session.add(db_obj)
        await self.session.commit()
        await self.session.refresh(db_obj)
        return db_obj

    async def list_by_user(
        self,
        user_id: str,
        limit: int,
        offset: int,
    ) -> tuple[list[AuditLog], int]:
        where = AuditLog.user_id == user_id
        return await self._list(where, limit, offset)

    async def list_all(
        self,
        limit: int,
        offset: int,
        action: str | None = None,
    ) -> tuple[list[AuditLog], int]:
        conditions = []
        if action is not None:
            conditions.append(AuditLog.action == action)
        where = and_(*conditions) if conditions else True
        return await self._list(where, limit, offset)

    async def _list(self, where, limit: int, offset: int) -> tuple[list[AuditLog], int]:
        stmt = (
            select(AuditLog)
            .where(where)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.asc())
            .limit(limit)
            .offset(offset)
        )
        rows = (await self.session.execute(stmt)).scalars().all()
        total = await self.session.scalar(select(func.count(AuditLog.id)).where(where))
        return list(rows), total or 0
