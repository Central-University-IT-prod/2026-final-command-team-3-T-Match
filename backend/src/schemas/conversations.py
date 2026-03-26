from datetime import datetime
from enum import StrEnum

from backend.src.models.conversations import ConversationStatus
from backend.src.models.users import UserGender
from pydantic import BaseModel, Field


class ConversationUserPreview(BaseModel):
    id: str
    first_name: str
    last_name: str
    age: int | None
    gender: UserGender
    photo_url: str | None


class ConversationMessagePreview(BaseModel):
    id: str
    sender_user_id: str
    message_text: str
    created_at: datetime


class ConversationResponse(BaseModel):
    id: str
    match_id: str
    status: ConversationStatus
    participant: ConversationUserPreview
    latest_message: ConversationMessagePreview | None = None
    created_at: datetime
    closed_at: datetime | None


class ConversationListResponse(BaseModel):
    items: list[ConversationResponse]
    total: int
    page: int
    size: int


class MessageCreate(BaseModel):
    message_text: str = Field(min_length=1, max_length=4096)


class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    sender_user_id: str
    message_text: str
    created_at: datetime


class MessageListResponse(BaseModel):
    items: list[MessageResponse]
    total: int
    page: int
    size: int


# --- WebSocket schemas ---


class WsIncomingType(StrEnum):
    message = "message"


class WsOutgoingType(StrEnum):
    message = "message"
    error = "error"
    conversation_closed = "conversation_closed"


class WsIncomingMessage(BaseModel):
    type: WsIncomingType
    text: str = Field(min_length=1, max_length=4096)


class WsOutgoingMessage(BaseModel):
    type: WsOutgoingType
    id: str | None = None
    sender_user_id: str | None = None
    text: str | None = None
    created_at: datetime | None = None
    code: str | None = None
