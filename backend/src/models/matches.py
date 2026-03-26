import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel


class MatchStatus(StrEnum):
    active = "active"
    closed = "closed"


class Match(SQLModel, table=True):
    __tablename__ = "matches"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    user1_id: str = Field(foreign_key="users.id", nullable=False)
    user2_id: str = Field(foreign_key="users.id", nullable=False)
    status: MatchStatus = Field(default=MatchStatus.active)
    created_at: datetime = Field(
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            default=lambda: datetime.now(UTC),
        )
    )
    closed_at: datetime | None = Field(sa_column=Column(DateTime(timezone=True), nullable=True))
