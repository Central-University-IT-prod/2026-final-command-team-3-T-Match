import uuid
from datetime import UTC, datetime

from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel


class Block(SQLModel, table=True):
    __tablename__ = "blocks"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    blocker_user_id: str = Field(foreign_key="users.id", nullable=False)
    blocked_user_id: str = Field(foreign_key="users.id", nullable=False)
    reason: str | None = Field(default=None)
    created_at: datetime = Field(
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            default=lambda: datetime.now(UTC),
        )
    )
