import uuid
from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel


class RecommendationStatus(StrEnum):
    new = "new"
    shown = "shown"
    liked = "liked"
    disliked = "disliked"
    matched = "matched"


class Recommendation(SQLModel, table=True):
    __tablename__ = "recommendations"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    user_id: str = Field(foreign_key="users.id", nullable=False)
    recommended_user_id: str = Field(foreign_key="users.id", nullable=False)
    score: float | None = Field(default=None)
    explanation_text: str
    status: RecommendationStatus = Field(default=RecommendationStatus.new)
    created_at: datetime = Field(
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            default=lambda: datetime.now(UTC),
        )
    )
    shown_at: datetime | None = Field(sa_column=Column(DateTime(timezone=True), nullable=True))
