from backend.src.domain.interfaces.repositories.action_repository_interface import (
    ActionRepositoryInterface,
)
from backend.src.infra.database.repositories.base_repository import BaseRepository
from backend.src.models.user_actions import ActionType, UserAction
from sqlalchemy import and_, func, or_, select


class ActionRepository(BaseRepository, ActionRepositoryInterface):
    async def create_action(self, action: UserAction) -> UserAction:
        return await self.create(action)

    async def get_by_actor_and_target(
        self,
        actor_id: str,
        target_id: str,
    ) -> UserAction | None:
        stmt = select(UserAction).where(
            and_(
                UserAction.actor_user_id == actor_id,
                UserAction.target_user_id == target_id,
            )
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def has_mutual_like(self, u1: str, u2: str) -> bool:
        stmt = (
            select(UserAction)
            .where(
                and_(
                    UserAction.actor_user_id == u2,
                    UserAction.target_user_id == u1,
                    UserAction.action_type == ActionType.like,
                )
            )
            .limit(1)
        )
        result = (await self.session.execute(stmt)).scalar_one_or_none()
        return result is not None

    async def get_history(
        self,
        user_id: str,
        limit: int,
        offset: int,
        direction: str | None = None,
        action_type: str | None = None,
    ) -> tuple[list[UserAction], int]:
        conditions = []

        if direction == "outgoing":
            conditions.append(UserAction.actor_user_id == user_id)
        elif direction == "incoming":
            conditions.append(UserAction.target_user_id == user_id)
        else:
            conditions.append(
                or_(
                    UserAction.actor_user_id == user_id,
                    UserAction.target_user_id == user_id,
                )
            )

        if action_type is not None:
            conditions.append(UserAction.action_type == action_type)

        where_clause = and_(*conditions)

        list_stmt = (
            select(UserAction)
            .where(where_clause)
            .order_by(UserAction.created_at.desc(), UserAction.id.asc())
            .limit(limit)
            .offset(offset)
        )
        actions = (await self.session.execute(list_stmt)).scalars().all()

        total_stmt = select(func.count(UserAction.id)).where(where_clause)
        total = await self.session.scalar(total_stmt)
        return actions, total or 0
