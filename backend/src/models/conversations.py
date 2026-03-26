import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel


class ConversationStatus(StrEnum):
    active = "active"
    closed = "closed"


class Conversation(SQLModel, table=True):
    __tablename__ = "conversations"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    match_id: str = Field(foreign_key="matches.id", unique=True, nullable=False)
    status: ConversationStatus = Field(default=ConversationStatus.active)
    created_at: datetime = Field(
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            default=lambda: datetime.now(UTC),
        )
    )
    closed_at: datetime | None = Field(sa_column=Column(DateTime(timezone=True), nullable=True))
