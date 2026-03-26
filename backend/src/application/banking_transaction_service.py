from backend.src.application.ml_payloads import (
    serialize_gender_for_ml,
    serialize_transactions_for_ml,
)
from backend.src.domain.exceptions import EntityNotFoundError
from backend.src.domain.interfaces.ml_client_interface import MlClientInterface
from backend.src.domain.interfaces.repositories.banking_transaction_repository_interface import (
    BankingTransactionRepositoryInterface,
)
from backend.src.domain.interfaces.repositories.user_repository_interface import (
    UserRepositoryInterface,
)
from backend.src.models.banking_transactions import BankingTransaction
from backend.src.schemas.banking_transactions import (
    BankingTransactionImportRequest,
    BankingTransactionImportResponse,
    BankingTransactionListResponse,
    BankingTransactionResponse,
    BankingTransactionVisibilityUpdateRequest,
)


class BankingTransactionService:
    def __init__(
        self,
        repository: BankingTransactionRepositoryInterface,
        user_repository: UserRepositoryInterface,
        ml_client: MlClientInterface,
    ):
        self.repository = repository
        self.user_repository = user_repository
        self.ml_client = ml_client

    async def import_transactions(
        self, user_id: str, body: BankingTransactionImportRequest
    ) -> BankingTransactionImportResponse:
        transactions = [
            BankingTransaction(
                user_id=user_id,
                real_transaction_dttm=item.real_transaction_dttm,
                party_rk=item.party_rk,
                transaction_rk=item.transaction_rk,
                merchant_type_code=item.merchant_type_code,
                merchant_nm=item.merchant_nm,
                category_nm=item.category_nm,
            )
            for item in body.transactions
        ]
        imported, skipped = await self.repository.import_for_user(transactions)
        await self._sync_transactions_with_ml(user_id)
        return BankingTransactionImportResponse(imported=imported, skipped=skipped)

    async def get_user_transactions(
        self, user_id: str, page: int, size: int
    ) -> BankingTransactionListResponse:
        offset = page * size
        items, total = await self.repository.list_by_user_id(user_id, size, offset)
        return BankingTransactionListResponse(
            items=[
                BankingTransactionResponse.model_validate(item, from_attributes=True)
                for item in items
            ],
            total=total,
            page=page,
            size=size,
        )

    async def update_transaction_visibility(
        self,
        user_id: str,
        transaction_id: str,
        body: BankingTransactionVisibilityUpdateRequest,
    ) -> BankingTransactionResponse:
        transaction = await self.repository.set_visibility(
            transaction_id=transaction_id,
            user_id=user_id,
            is_visible=body.is_visible,
        )
        if transaction is None:
            raise EntityNotFoundError("Транзакция не найдена")

        await self._sync_transactions_with_ml(user_id)
        return BankingTransactionResponse.model_validate(transaction, from_attributes=True)

    async def _sync_transactions_with_ml(self, user_id: str) -> None:
        user = await self.user_repository.get(user_id)
        transactions = await self.repository.list_all_by_user_id(user_id)
        await self.ml_client.update_transactions_vector(
            user_id=user_id,
            transactions=serialize_transactions_for_ml(transactions),
            age=user.age,
            gender=serialize_gender_for_ml(user.gender),
        )
