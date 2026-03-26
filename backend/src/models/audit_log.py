import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Column, DateTime, String, Text
from sqlmodel import Field, SQLModel


class AuditAction(StrEnum):
    user_registered = "user.registered"
    user_login = "user.login"
    user_profile_updated = "user.profile_updated"
    user_photo_uploaded = "user.photo_uploaded"
    action_created = "action.created"
    match_created = "match.created"
    block_created = "block.created"
    block_deleted = "block.deleted"
    conversation_message_sent = "conversation.message_sent"
    conversation_closed = "conversation.closed"
    recommendation_shown = "recommendation.shown"


class AuditLog(SQLModel, table=True):
    __tablename__ = "audit_log"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    user_id: str = Field(foreign_key="users.id", nullable=False, index=True)
    action: str = Field(sa_column=Column(String, nullable=False, index=True))
    entity_type: str | None = Field(default=None)
    entity_id: str | None = Field(default=None)
    target_user_id: str | None = Field(default=None, foreign_key="users.id")
    details: str | None = Field(sa_column=Column(Text, nullable=True))
    created_at: datetime = Field(
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            default=lambda: datetime.now(UTC),
        )
    )
