from abc import abstractmethod
from typing import Protocol

from backend.src.domain.interfaces.repositories.base_repository_interface import (
    BaseRepositoryInterface,
)
from backend.src.models.banking_transactions import BankingTransaction


class BankingTransactionRepositoryInterface(BaseRepositoryInterface, Protocol):
    @abstractmethod
    async def create_many(
        self, transactions: list[BankingTransaction]
    ) -> list[BankingTransaction]: ...

    @abstractmethod
    async def list_by_user_id(
        self, user_id: str, limit: int, offset: int
    ) -> tuple[list[BankingTransaction], int]: ...

    @abstractmethod
    async def list_all_by_user_id(self, user_id: str) -> list[BankingTransaction]: ...

    @abstractmethod
    async def import_for_user(self, transactions: list[BankingTransaction]) -> tuple[int, int]: ...

    @abstractmethod
    async def get_by_id_for_user(
        self, transaction_id: str, user_id: str
    ) -> BankingTransaction | None: ...

    @abstractmethod
    async def set_visibility(
        self, transaction_id: str, user_id: str, is_visible: bool
    ) -> BankingTransaction | None: ...
