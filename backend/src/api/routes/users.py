from backend.src.api.deps import get_current_user, get_user_service
from backend.src.application.user_service import UsersService
from backend.src.models.users import Users
from backend.src.schemas.users import (
    MockUsersBatchResponse,
    UserPhotoUploadResponse,
    UsersMeUpdate,
)
from fastapi import APIRouter, Depends, File, UploadFile, status
from fastapi.params import Query

router = APIRouter()


@router.get(
    "/me",
    summary="Текущий пользователь",
    description="Получение профиля текущего пользователя",
)
async def get_me(
    current_user: Users = Depends(get_current_user),
    service: UsersService = Depends(get_user_service),
):
    return await service.get_me(current_user.id)


@router.patch(
    "/me",
    summary="Изменение профиля",
    description="Изменение имени, фамилии и возраста текущего пользователя",
)
async def update_me(
    user: UsersMeUpdate,
    current_user: Users = Depends(get_current_user),
    service: UsersService = Depends(get_user_service),
):
    return await service.update_me(user, current_user.id)


@router.post(
    "/me/photo",
    response_model=UserPhotoUploadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Загрузка фото профиля",
    description="Загружает фото текущего пользователя и возвращает публичный URL",
)
async def upload_me_photo(
    photo: UploadFile = File(...),
    current_user: Users = Depends(get_current_user),
    service: UsersService = Depends(get_user_service),
):
    content = await photo.read()
    return await service.upload_me_photo(
        user_id=current_user.id,
        original_filename=photo.filename,
        content_type=photo.content_type,
        content=content,
    )


@router.post(
    "/mock-users",
    response_model=MockUsersBatchResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Массовое создание мок-пользователей",
    description=("Генерирует мок-пользователей и возвращает результат операции."),
)
async def create_mock_users(
    count: int = Query(50, ge=1, le=100),
    age_from: int = Query(18, ge=18, le=100),
    age_to: int = Query(60, ge=18, le=100),
    service: UsersService = Depends(get_user_service),
):
    # Эта операция используется только для тестов/локальной разработки.
    # Для генерации мок-пользователей требуется некоторое время, но
    # ожидается, что запрос вернется в разумные сроки для небольших batch.
    return await service.generate_mock_users(
        count=count,
        age_from=age_from,
        age_to=age_to,
    )


@router.get("", summary="Список пользователей", description="Доступно всем")
async def get_users(
    page: int = Query(0, ge=0),
    size: int = Query(20, ge=1, le=100),
    service: UsersService = Depends(get_user_service),
):
    return await service.get_users(page, size)
