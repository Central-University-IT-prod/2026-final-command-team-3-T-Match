import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel


class ActionType(StrEnum):
    like = "like"
    dislike = "dislike"


class UserAction(SQLModel, table=True):
    __tablename__ = "user_actions"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    actor_user_id: str = Field(foreign_key="users.id", nullable=False)
    target_user_id: str = Field(foreign_key="users.id", nullable=False)
    action_type: ActionType
    recommendation_id: str | None
    created_at: datetime = Field(
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            default=lambda: datetime.now(UTC),
        )
    )
