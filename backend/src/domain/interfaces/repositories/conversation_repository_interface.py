from abc import abstractmethod
from typing import Protocol

from backend.src.domain.interfaces.repositories.base_repository_interface import (
    BaseRepositoryInterface,
)
from backend.src.models.conversations import Conversation
from backend.src.models.matches import Match
from backend.src.models.messages import Message


class ConversationRepositoryInterface(BaseRepositoryInterface, Protocol):
    @abstractmethod
    async def get_conversation_with_match(
        self,
        conversation_id: str,
    ) -> tuple[Conversation, Match] | None: ...

    @abstractmethod
    async def list_for_user(
        self,
        user_id: str,
        limit: int,
        offset: int,
    ) -> tuple[list[tuple[Conversation, Match]], int]: ...

    @abstractmethod
    async def list_messages(
        self,
        conversation_id: str,
        limit: int,
        offset: int,
    ) -> tuple[list[Message], int]: ...

    @abstractmethod
    async def create_message(
        self,
        conversation_id: str,
        sender_user_id: str,
        message_text: str,
    ) -> Message: ...

    @abstractmethod
    async def get_latest_message(
        self,
        conversation_id: str,
    ) -> Message | None: ...

    @abstractmethod
    async def save_conversation_and_match(
        self,
        conversation: Conversation,
        match: Match,
    ) -> Conversation: ...
