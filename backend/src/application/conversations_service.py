from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from backend.src.application.experiment_context_service import ExperimentContextService
from backend.src.domain.analytics import AnalyticsEvent, AnalyticsEventType
from backend.src.domain.exceptions import (
    AccessDeniedError,
    ConflictError,
    EntityNotFoundError,
)
from backend.src.domain.experiments import ExperimentContext
from backend.src.domain.interfaces.analytics_event_sink_interface import (
    AnalyticsEventSinkInterface,
)
from backend.src.domain.interfaces.repositories.conversation_repository_interface import (
    ConversationRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.user_repository_interface import (
    UserRepositoryInterface,
)
from backend.src.domain.state_machines import (
    CONVERSATION_TRANSITIONS,
    MATCH_TRANSITIONS,
    validate_transition,
)
from backend.src.infra.ws.connection_manager import ConnectionManager
from backend.src.models.audit_log import AuditAction
from backend.src.models.conversations import ConversationStatus

if TYPE_CHECKING:
    from backend.src.application.audit_service import AuditService
from backend.src.models.matches import MatchStatus
from backend.src.schemas.conversations import (
    ConversationListResponse,
    ConversationMessagePreview,
    ConversationResponse,
    ConversationUserPreview,
    MessageListResponse,
    MessageResponse,
    WsOutgoingMessage,
    WsOutgoingType,
)


class ConversationsService:
    def __init__(
        self,
        repository: ConversationRepositoryInterface,
        user_repository: UserRepositoryInterface,
        connection_manager: ConnectionManager,
        analytics_sink: AnalyticsEventSinkInterface | None = None,
        experiment_context_service: ExperimentContextService | None = None,
        audit_service: AuditService | None = None,
    ):
        self.repository = repository
        self.user_repository = user_repository
        self.connection_manager = connection_manager
        self.analytics_sink = analytics_sink
        self.experiment_context_service = experiment_context_service
        self.audit_service = audit_service

    async def _get_conversation_and_match_or_raise(
        self,
        conversation_id: str,
        user_id: str,
    ):
        row = await self.repository.get_conversation_with_match(conversation_id)
        if row is None:
            raise EntityNotFoundError("Conversation not found")

        conversation, match = row
        if user_id not in (match.user1_id, match.user2_id):
            raise AccessDeniedError("Доступ к переписке запрещен")

        return conversation, match

    async def get_conversations(
        self, page: int, size: int, user_id: str
    ) -> ConversationListResponse:
        offset = page * size
        conversations, total = await self.repository.list_for_user(
            user_id=user_id,
            limit=size,
            offset=offset,
        )

        return ConversationListResponse(
            items=[
                await self._build_conversation_response(conversation, match, user_id)
                for conversation, match in conversations
            ],
            total=total,
            page=page,
            size=size,
        )

    async def get_conversation(self, conversation_id: str, user_id: str) -> ConversationResponse:
        conversation, match = await self._get_conversation_and_match_or_raise(
            conversation_id, user_id
        )
        return await self._build_conversation_response(conversation, match, user_id)

    async def get_messages(
        self,
        conversation_id: str,
        page: int,
        size: int,
        user_id: str,
    ) -> MessageListResponse:
        await self._get_conversation_and_match_or_raise(conversation_id, user_id)

        offset = page * size
        messages, total = await self.repository.list_messages(
            conversation_id=conversation_id,
            limit=size,
            offset=offset,
        )

        return MessageListResponse(
            items=[
                MessageResponse.model_validate(message, from_attributes=True)
                for message in messages
            ],
            total=total,
            page=page,
            size=size,
        )

    async def send_message(
        self,
        conversation_id: str,
        user_id: str,
        message_text: str,
    ) -> MessageResponse:
        conversation, match = await self._get_conversation_and_match_or_raise(
            conversation_id, user_id
        )

        if conversation.status != ConversationStatus.active:
            raise ConflictError("Переписка не активна")
        if match.status != MatchStatus.active:
            raise ConflictError("Матч не активен")

        is_first_message = await self.repository.get_latest_message(conversation.id) is None
        message = await self.repository.create_message(
            conversation_id=conversation.id,
            sender_user_id=user_id,
            message_text=message_text,
        )

        event = WsOutgoingMessage(
            type=WsOutgoingType.message,
            id=message.id,
            sender_user_id=message.sender_user_id,
            text=message.message_text,
            created_at=message.created_at,
        )
        await self.connection_manager.broadcast(
            conversation_id,
            event.model_dump(mode="json", exclude_none=True),
        )

        if is_first_message:
            match_context = await self._get_match_context(match.id)
            await self._track_event(
                AnalyticsEvent(
                    event_type=AnalyticsEventType.first_message_sent,
                    experiment_key=match_context.experiment_key if match_context else None,
                    variant=match_context.variant if match_context else None,
                    user_id=user_id,
                    match_id=match.id,
                    conversation_id=conversation.id,
                    model_version=match_context.model_version if match_context else None,
                )
            )

        await self._audit(
            user_id=user_id,
            action=AuditAction.conversation_message_sent,
            entity_type="conversation",
            entity_id=conversation_id,
        )
        return MessageResponse.model_validate(message, from_attributes=True)

    async def close_conversation(self, conversation_id: str, user_id: str) -> ConversationResponse:
        conversation, match = await self._get_conversation_and_match_or_raise(
            conversation_id, user_id
        )

        if conversation.status != ConversationStatus.closed or match.status != MatchStatus.closed:
            validate_transition(
                CONVERSATION_TRANSITIONS,
                conversation.status,
                ConversationStatus.closed,
                "conversation",
            )
            validate_transition(MATCH_TRANSITIONS, match.status, MatchStatus.closed, "match")
            closed_at = datetime.now(UTC)
            conversation.status = ConversationStatus.closed
            conversation.closed_at = closed_at
            match.status = MatchStatus.closed
            match.closed_at = closed_at
            conversation = await self.repository.save_conversation_and_match(
                conversation=conversation,
                match=match,
            )

        await self.connection_manager.broadcast(
            conversation_id,
            WsOutgoingMessage(type=WsOutgoingType.conversation_closed).model_dump(
                mode="json", exclude_none=True
            ),
        )
        await self.connection_manager.close_room(conversation_id)

        await self._audit(
            user_id=user_id,
            action=AuditAction.conversation_closed,
            entity_type="conversation",
            entity_id=conversation_id,
        )
        return await self._build_conversation_response(conversation, match, user_id)

    async def ensure_participant(self, conversation_id: str, user_id: str) -> None:
        await self._get_conversation_and_match_or_raise(conversation_id, user_id)

    async def send_message_via_ws(
        self,
        conversation_id: str,
        user_id: str,
        text: str,
    ) -> WsOutgoingMessage | None:
        conversation, match = await self._get_conversation_and_match_or_raise(
            conversation_id, user_id
        )
        if conversation.status != ConversationStatus.active or match.status != MatchStatus.active:
            return WsOutgoingMessage(type=WsOutgoingType.error, code="CONVERSATION_NOT_ACTIVE")

        await self.send_message(conversation_id=conversation_id, user_id=user_id, message_text=text)
        return None

    async def _build_conversation_response(
        self,
        conversation,
        match,
        current_user_id: str,
    ) -> ConversationResponse:
        participant_id = match.user2_id if match.user1_id == current_user_id else match.user1_id
        participant_user = await self.user_repository.get(participant_id)
        latest_message = await self.repository.get_latest_message(conversation.id)

        return ConversationResponse(
            id=conversation.id,
            match_id=conversation.match_id,
            status=conversation.status,
            participant=ConversationUserPreview(
                id=participant_user.id,
                first_name=participant_user.first_name or "",
                last_name=participant_user.last_name or "",
                age=participant_user.age,
                gender=participant_user.gender,
                photo_url=participant_user.photo_url,
            ),
            latest_message=(
                ConversationMessagePreview(
                    id=latest_message.id,
                    sender_user_id=latest_message.sender_user_id,
                    message_text=latest_message.message_text,
                    created_at=latest_message.created_at,
                )
                if latest_message is not None
                else None
            ),
            created_at=conversation.created_at,
            closed_at=conversation.closed_at,
        )

    async def _track_event(self, event: AnalyticsEvent) -> None:
        if self.analytics_sink is None:
            return
        await self.analytics_sink.publish(event)

    async def _get_match_context(self, match_id: str) -> ExperimentContext | None:
        if self.experiment_context_service is None:
            return None
        return await self.experiment_context_service.get_match_context(match_id)

    async def _audit(self, **kwargs) -> None:
        if self.audit_service is None:
            return
        await self.audit_service.log(**kwargs)
