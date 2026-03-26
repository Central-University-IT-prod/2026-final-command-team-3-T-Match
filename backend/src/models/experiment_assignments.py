import uuid
from datetime import UTC, datetime

from sqlalchemy import Column, DateTime, UniqueConstraint
from sqlmodel import Field, SQLModel


class ExperimentAssignment(SQLModel, table=True):
    __tablename__ = "experiment_assignments"
    __table_args__ = (
        UniqueConstraint("experiment_key", "user_id", name="uq_experiment_assignments_user_key"),
    )

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    experiment_key: str = Field(nullable=False, index=True)
    user_id: str = Field(foreign_key="users.id", nullable=False, index=True)
    variant: str = Field(nullable=False)
    created_at: datetime = Field(
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            default=lambda: datetime.now(UTC),
        )
    )
