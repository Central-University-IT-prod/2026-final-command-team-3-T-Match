from __future__ import annotations

from abc import abstractmethod
from typing import TYPE_CHECKING, Protocol

from backend.src.models.users import UserGender

if TYPE_CHECKING:
    from backend.src.models.banking_transactions import BankingTransaction


class TransactionGeneratorInterface(Protocol):
    @abstractmethod
    def generate_for_user(
        self, user_id: str, gender: UserGender, count: int = 50
    ) -> list[BankingTransaction]: ...
