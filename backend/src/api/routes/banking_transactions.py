from backend.src.api.deps import get_banking_transaction_service, get_current_user
from backend.src.application.banking_transaction_service import (
    BankingTransactionService,
)
from backend.src.models.users import Users
from backend.src.schemas.banking_transactions import (
    BankingTransactionListResponse,
    BankingTransactionResponse,
    BankingTransactionVisibilityUpdateRequest,
)
from fastapi import APIRouter, Depends
from fastapi.params import Query

router = APIRouter()


@router.get(
    "/me",
    response_model=BankingTransactionListResponse,
    summary="Транзакции текущего пользователя",
    description="Возвращает постраничный список транзакций авторизованного пользователя.",
)
async def get_my_transactions(
    page: int = Query(0, ge=0),
    size: int = Query(20, ge=1, le=100),
    current_user: Users = Depends(get_current_user),
    service: BankingTransactionService = Depends(get_banking_transaction_service),
):
    return await service.get_user_transactions(current_user.id, page, size)


@router.patch(
    "/{transaction_id}/visibility",
    response_model=BankingTransactionResponse,
    summary="Активация/деактивация транзакции",
    description="Изменяет флаг активности транзакции текущего пользователя, не исключая её из списка.",
)
async def update_transaction_visibility(
    transaction_id: str,
    body: BankingTransactionVisibilityUpdateRequest,
    current_user: Users = Depends(get_current_user),
    service: BankingTransactionService = Depends(get_banking_transaction_service),
):
    return await service.update_transaction_visibility(current_user.id, transaction_id, body)
