from datetime import datetime

from pydantic import BaseModel, Field


class BankingTransactionItem(BaseModel):
    transaction_rk: str = Field(description="Уникальный идентификатор транзакции")
    real_transaction_dttm: datetime
    party_rk: str
    merchant_type_code: str | None = None
    merchant_nm: str | None = None
    category_nm: str | None = None


class BankingTransactionImportRequest(BaseModel):
    transactions: list[BankingTransactionItem] = Field(min_length=1)


class BankingTransactionResponse(BaseModel):
    id: str
    user_id: str
    transaction_rk: str
    real_transaction_dttm: datetime
    party_rk: str
    merchant_type_code: str | None
    merchant_nm: str | None
    category_nm: str | None
    is_visible: bool
    created_at: datetime


class BankingTransactionVisibilityUpdateRequest(BaseModel):
    is_visible: bool


class BankingTransactionImportResponse(BaseModel):
    imported: int
    skipped: int


class BankingTransactionListResponse(BaseModel):
    items: list[BankingTransactionResponse]
    total: int
    page: int
    size: int
