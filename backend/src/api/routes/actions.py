from backend.src.api.deps import get_action_service, get_current_user
from backend.src.application.action_service import ActionService
from backend.src.models.user_actions import ActionType
from backend.src.models.users import Users
from backend.src.schemas.actions import (
    ActionCreate,
    ActionDirection,
    ActionHistoryResponse,
    ActionWithMatchResponse,
)
from fastapi import APIRouter, Depends
from fastapi.params import Query
from starlette import status

router = APIRouter()


@router.post(
    "",
    response_model=ActionWithMatchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Действие пользователя (лайк / дизлайк)",
    description=(
        "Фиксирует действие текущего пользователя в отношении другого. "
        "При взаимном лайке автоматически создаётся матч: в ответе будет match_id."
    ),
)
async def create_action(
    body: ActionCreate,
    current_user: Users = Depends(get_current_user),
    service: ActionService = Depends(get_action_service),
):
    return await service.create_action(current_user.id, body)


@router.get(
    "/me",
    response_model=ActionHistoryResponse,
    summary="История действий текущего пользователя",
    description=(
        "Возвращает историю действий текущего пользователя. "
        "Можно фильтровать по направлению incoming/outgoing и по типу like/dislike."
    ),
)
async def get_my_actions(
    page: int = Query(0, ge=0),
    size: int = Query(20, ge=1, le=100),
    direction: ActionDirection | None = Query(default=None),
    action_type: ActionType | None = Query(default=None),
    current_user: Users = Depends(get_current_user),
    service: ActionService = Depends(get_action_service),
):
    return await service.get_my_actions(
        user_id=current_user.id,
        page=page,
        size=size,
        direction=direction,
        action_type=action_type,
    )
