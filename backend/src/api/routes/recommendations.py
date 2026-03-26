from backend.src.api.deps import get_current_user, get_recommendation_service
from backend.src.application.recommendation_service import RecommendationService
from backend.src.models.users import Users
from backend.src.schemas.recommendations import RecommendationResponse
from fastapi import APIRouter, Depends
from starlette import status

router = APIRouter()


@router.get(
    "/next",
    response_model=RecommendationResponse,
    summary="Следующая рекомендация",
    description=(
        "Возвращает следующего кандидата для текущего пользователя. "
        "Уже показанные, отклонённые и заблокированные пользователи исключаются."
    ),
)
async def get_next_recommendation(
    current_user: Users = Depends(get_current_user),
    service: RecommendationService = Depends(get_recommendation_service),
):
    return await service.get_next(current_user.id)


@router.post(
    "/{recommendation_id}/shown",
    response_model=RecommendationResponse,
    status_code=status.HTTP_200_OK,
    summary="Отметить рекомендацию как показанную",
    description="Фиксирует факт показа рекомендации пользователю и проставляет shown_at.",
)
async def mark_recommendation_shown(
    recommendation_id: str,
    current_user: Users = Depends(get_current_user),
    service: RecommendationService = Depends(get_recommendation_service),
):
    return await service.mark_shown(recommendation_id, current_user.id)
