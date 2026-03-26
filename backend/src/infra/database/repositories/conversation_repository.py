from backend.src.domain.interfaces.repositories.conversation_repository_interface import (
    ConversationRepositoryInterface,
)
from backend.src.infra.database.repositories.base_repository import BaseRepository
from backend.src.models.conversations import Conversation
from backend.src.models.matches import Match
from backend.src.models.messages import Message
from sqlalchemy import func, or_, select


class ConversationRepository(BaseRepository, ConversationRepositoryInterface):
    async def get_conversation_with_match(
        self,
        conversation_id: str,
    ) -> tuple[Conversation, Match] | None:
        stmt = (
            select(Conversation, Match)
            .join(Match, Match.id == Conversation.match_id)
            .where(Conversation.id == conversation_id)
        )
        result = await self.session.execute(stmt)
        return result.one_or_none()

    async def list_for_user(
        self,
        user_id: str,
        limit: int,
        offset: int,
    ) -> tuple[list[tuple[Conversation, Match]], int]:
        list_stmt = (
            select(Conversation, Match)
            .join(Match, Match.id == Conversation.match_id)
            .where(or_(Match.user1_id == user_id, Match.user2_id == user_id))
            .order_by(Conversation.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        conversations = (await self.session.execute(list_stmt)).all()

        total_stmt = (
            select(func.count(Conversation.id))
            .select_from(Conversation)
            .join(Match, Match.id == Conversation.match_id)
            .where(or_(Match.user1_id == user_id, Match.user2_id == user_id))
        )
        total = await self.session.scalar(total_stmt)
        return conversations, total or 0

    async def list_messages(
        self,
        conversation_id: str,
        limit: int,
        offset: int,
    ) -> tuple[list[Message], int]:
        list_stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.asc(), Message.id.asc())
            .limit(limit)
            .offset(offset)
        )
        messages = (await self.session.execute(list_stmt)).scalars().all()

        total_stmt = select(func.count(Message.id)).where(
            Message.conversation_id == conversation_id
        )
        total = await self.session.scalar(total_stmt)
        return messages, total or 0

    async def create_message(
        self,
        conversation_id: str,
        sender_user_id: str,
        message_text: str,
    ) -> Message:
        message = Message(
            conversation_id=conversation_id,
            sender_user_id=sender_user_id,
            message_text=message_text,
        )
        self.session.add(message)
        await self.session.commit()
        await self.session.refresh(message)
        return message

    async def get_latest_message(
        self,
        conversation_id: str,
    ) -> Message | None:
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def save_conversation_and_match(
        self,
        conversation: Conversation,
        match: Match,
    ) -> Conversation:
        self.session.add(match)
        await self.session.flush()
        self.session.add(conversation)
        await self.session.commit()
        await self.session.refresh(conversation)
        return conversation
