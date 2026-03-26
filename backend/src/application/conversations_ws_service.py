from backend.src.application.conversations_service import ConversationsService
from backend.src.infra.utils.token_creator import TokenCreator
from backend.src.schemas.conversations import (
    WsIncomingMessage,
    WsOutgoingMessage,
    WsOutgoingType,
)
from pydantic import ValidationError


class ConversationsWsService:
    def __init__(
        self,
        conversations_service: ConversationsService,
        token_creator: TokenCreator,
    ):
        self.conversations_service = conversations_service
        self.token_creator = token_creator

    async def authenticate_connection(self, conversation_id: str, token: str) -> str:
        user_id = await self.token_creator.verify_access_token(token)
        await self.conversations_service.ensure_participant(
            conversation_id=conversation_id,
            user_id=user_id,
        )
        return user_id

    async def process_incoming_message(
        self,
        conversation_id: str,
        user_id: str,
        raw_payload: dict,
    ) -> WsOutgoingMessage | None:
        try:
            incoming = WsIncomingMessage.model_validate(raw_payload)
        except ValidationError:
            return WsOutgoingMessage(type=WsOutgoingType.error, code="INVALID_PAYLOAD")

        return await self.conversations_service.send_message_via_ws(
            conversation_id=conversation_id,
            user_id=user_id,
            text=incoming.text,
        )
