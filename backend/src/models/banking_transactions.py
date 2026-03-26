import uuid
from datetime import UTC, datetime

from sqlalchemy import Column, DateTime
from sqlmodel import Field, SQLModel


class BankingTransaction(SQLModel, table=True):
    __tablename__ = "banking_transactions"

    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True)
    user_id: str = Field(foreign_key="users.id", nullable=False)
    real_transaction_dttm: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False)
    )
    party_rk: str
    transaction_rk: str = Field(unique=True, nullable=False)
    merchant_type_code: str | None = Field(default=None)
    merchant_nm: str | None = Field(default=None)
    category_nm: str | None = Field(default=None)
    is_visible: bool = Field(default=True)
    created_at: datetime = Field(
        sa_column=Column(
            DateTime(timezone=True),
            nullable=False,
            default=lambda: datetime.now(UTC),
        )
    )
