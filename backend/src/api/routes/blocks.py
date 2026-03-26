from backend.src.api.deps import get_blocks_service, get_current_user
from backend.src.application.blocks_service import BlocksService
from backend.src.models.users import Users
from backend.src.schemas.blocks import BlockCreate, BlockListResponse, BlockResponse
from fastapi import APIRouter, Depends
from fastapi.params import Query
from starlette import status

router = APIRouter()


@router.post(
    "",
    response_model=BlockResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Заблокировать пользователя",
    description=(
        "Блокирует пользователя. После блокировки он больше не будет показываться в рекомендациях, "
        "а существующий матч/переписка будут закрыты."
    ),
)
async def block_user(
    body: BlockCreate,
    current_user: Users = Depends(get_current_user),
    service: BlocksService = Depends(get_blocks_service),
):
    return await service.block_user(
        current_user_id=current_user.id,
        blocked_user_id=body.blocked_user_id,
        reason=body.reason,
    )


@router.get(
    "/me",
    response_model=BlockListResponse,
    summary="Список заблокированных пользователей",
    description="Возвращает всех пользователей, заблокированных текущим пользователем.",
)
async def get_my_blocks(
    page: int = Query(0, ge=0),
    size: int = Query(20, ge=1, le=100),
    current_user: Users = Depends(get_current_user),
    service: BlocksService = Depends(get_blocks_service),
):
    return await service.get_my_blocks(
        current_user_id=current_user.id,
        page=page,
        size=size,
    )


@router.delete(
    "/{block_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Снять блокировку",
    description="Удаляет блокировку по её ID. Пользователь снова может появиться в рекомендациях.",
)
async def delete_block(
    block_id: str,
    current_user: Users = Depends(get_current_user),
    service: BlocksService = Depends(get_blocks_service),
):
    await service.delete_block(current_user_id=current_user.id, block_id=block_id)
    return None
