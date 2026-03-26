import uuid
from datetime import UTC, datetime
from enum import Enum

from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel


class UserRole(Enum):
    ADMIN = "ADMIN"
    USER = "USER"


class UserGender(Enum):
    MALE = "MALE"
    FEMALE = "FEMALE"


class Users(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)

    email: str = Field(unique=True, index=True)
    password_hash: str
    gender: UserGender
    first_name: str | None = None
    last_name: str | None = None
    age: int | None = None
    photo_url: str | None = None
    role: UserRole = Field(default=UserRole.USER)

    createdAt: datetime = Field(
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            default=lambda: datetime.now(UTC),
        )
    )
