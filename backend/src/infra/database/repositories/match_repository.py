from backend.src.domain.interfaces.repositories.match_repository_interface import (
    MatchRepositoryInterface,
)
from backend.src.infra.database.repositories.base_repository import BaseRepository
from backend.src.models.matches import Match
from sqlalchemy import and_, func, or_, select


class MatchRepository(BaseRepository, MatchRepositoryInterface):
    async def create_match(self, match: Match) -> Match:
        return await self.create(match)

    async def get_by_id(self, match_id: str) -> Match | None:
        stmt = select(Match).where(Match.id == match_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_by_users(self, u1: str, u2: str) -> Match | None:
        stmt = select(Match).where(
            or_(
                and_(Match.user1_id == u1, Match.user2_id == u2),
                and_(Match.user1_id == u2, Match.user2_id == u1),
            )
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_for_user(
        self,
        user_id: str,
        limit: int,
        offset: int,
    ) -> tuple[list[Match], int]:
        where = or_(Match.user1_id == user_id, Match.user2_id == user_id)

        list_stmt = (
            select(Match).where(where).order_by(Match.created_at.desc()).limit(limit).offset(offset)
        )
        matches = (await self.session.execute(list_stmt)).scalars().all()

        total_stmt = select(func.count(Match.id)).where(where)
        total = await self.session.scalar(total_stmt)
        return matches, total or 0
