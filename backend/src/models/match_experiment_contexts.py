from datetime import UTC, datetime

from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel


class MatchExperimentContext(SQLModel, table=True):
    __tablename__ = "match_experiment_contexts"

    match_id: str = Field(
        primary_key=True,
        foreign_key="matches.id",
        nullable=False,
    )
    experiment_key: str = Field(nullable=False, index=True)
    variant: str = Field(nullable=False, index=True)
    model_version: str | None = Field(default=None)
    created_at: datetime = Field(
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            default=lambda: datetime.now(UTC),
        )
    )
