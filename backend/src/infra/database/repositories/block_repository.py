from datetime import datetime

from backend.src.domain.interfaces.repositories.block_repository_interface import (
    BlockRepositoryInterface,
)
from backend.src.domain.state_machines import (
    CONVERSATION_TRANSITIONS,
    MATCH_TRANSITIONS,
    validate_transition,
)
from backend.src.infra.database.repositories.base_repository import BaseRepository
from backend.src.models.blocks import Block
from backend.src.models.conversations import Conversation, ConversationStatus
from backend.src.models.matches import Match, MatchStatus
from sqlalchemy import and_, func, or_, select


class BlockRepository(BaseRepository, BlockRepositoryInterface):
    async def get_by_users(
        self,
        blocker_user_id: str,
        blocked_user_id: str,
    ) -> Block | None:
        stmt = select(Block).where(
            and_(
                Block.blocker_user_id == blocker_user_id,
                Block.blocked_user_id == blocked_user_id,
            )
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_by_blocker(
        self,
        blocker_user_id: str,
        limit: int,
        offset: int,
    ) -> tuple[list[Block], int]:
        list_stmt = (
            select(Block)
            .where(Block.blocker_user_id == blocker_user_id)
            .order_by(Block.created_at.desc(), Block.id.asc())
            .limit(limit)
            .offset(offset)
        )
        blocks = (await self.session.execute(list_stmt)).scalars().all()

        total_stmt = select(func.count(Block.id)).where(Block.blocker_user_id == blocker_user_id)
        total = await self.session.scalar(total_stmt)
        return blocks, total or 0

    async def get_by_id(self, block_id: str) -> Block | None:
        stmt = select(Block).where(Block.id == block_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def create_with_closed_relationships(
        self,
        blocker_user_id: str,
        blocked_user_id: str,
        reason: str | None,
        closed_at: datetime,
    ) -> Block:
        block = Block(
            blocker_user_id=blocker_user_id,
            blocked_user_id=blocked_user_id,
            reason=reason,
        )
        self.session.add(block)

        matches_stmt = select(Match).where(
            or_(
                and_(Match.user1_id == blocker_user_id, Match.user2_id == blocked_user_id),
                and_(Match.user1_id == blocked_user_id, Match.user2_id == blocker_user_id),
            )
        )
        matches = (await self.session.execute(matches_stmt)).scalars().all()

        if matches:
            match_ids = [match.id for match in matches]
            for match in matches:
                if match.status == MatchStatus.active:
                    validate_transition(
                        MATCH_TRANSITIONS, match.status, MatchStatus.closed, "match"
                    )
                    match.status = MatchStatus.closed
                    match.closed_at = closed_at

            conversations_stmt = select(Conversation).where(Conversation.match_id.in_(match_ids))
            conversations = (await self.session.execute(conversations_stmt)).scalars().all()
            for conversation in conversations:
                if conversation.status == ConversationStatus.active:
                    validate_transition(
                        CONVERSATION_TRANSITIONS,
                        conversation.status,
                        ConversationStatus.closed,
                        "conversation",
                    )
                    conversation.status = ConversationStatus.closed
                    conversation.closed_at = closed_at

        await self.session.commit()
        await self.session.refresh(block)
        return block

    async def delete_block(self, block: Block) -> None:
        blocker_user_id = block.blocker_user_id
        blocked_user_id = block.blocked_user_id

        await self.session.delete(block)

        reverse_block_stmt = select(Block.id).where(
            and_(
                Block.blocker_user_id == blocked_user_id,
                Block.blocked_user_id == blocker_user_id,
            )
        )
        reverse_block_exists = (await self.session.execute(reverse_block_stmt)).scalar_one_or_none()

        if reverse_block_exists is None:
            matches_stmt = select(Match).where(
                or_(
                    and_(
                        Match.user1_id == blocker_user_id,
                        Match.user2_id == blocked_user_id,
                    ),
                    and_(
                        Match.user1_id == blocked_user_id,
                        Match.user2_id == blocker_user_id,
                    ),
                )
            )
            matches = (await self.session.execute(matches_stmt)).scalars().all()
            match_ids = []
            for match in matches:
                match_ids.append(match.id)
                if match.status == MatchStatus.closed:
                    validate_transition(
                        MATCH_TRANSITIONS, match.status, MatchStatus.active, "match"
                    )
                    match.status = MatchStatus.active
                    match.closed_at = None

            if match_ids:
                conversations_stmt = select(Conversation).where(
                    Conversation.match_id.in_(match_ids)
                )
                conversations = (await self.session.execute(conversations_stmt)).scalars().all()
                for conversation in conversations:
                    if conversation.status == ConversationStatus.closed:
                        validate_transition(
                            CONVERSATION_TRANSITIONS,
                            conversation.status,
                            ConversationStatus.active,
                            "conversation",
                        )
                        conversation.status = ConversationStatus.active
                        conversation.closed_at = None

        await self.session.commit()

    async def get_all_blocked_user_ids(self, user_id: str) -> set[str]:
        stmt = select(Block.blocked_user_id).where(Block.blocker_user_id == user_id)
        result1 = await self.session.execute(stmt)
        ids = set(result1.scalars().all())

        stmt2 = select(Block.blocker_user_id).where(Block.blocked_user_id == user_id)
        result2 = await self.session.execute(stmt2)
        ids.update(result2.scalars().all())

        return ids
