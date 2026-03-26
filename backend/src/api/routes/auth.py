from backend.src.api.deps import get_user_service
from backend.src.application.user_service import UsersService
from backend.src.core.settings import settings
from backend.src.domain.exceptions import UnauthorizedError
from backend.src.schemas.auth import AuthResponse
from backend.src.schemas.users import UsersLogin, UsersRegister
from fastapi import APIRouter, Cookie, Depends, Response

router = APIRouter()


def set_refresh_cookie(response: Response, refresh_token: str, refresh_expires_in: int) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=refresh_token,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
        max_age=settings.refresh_token_ttl_seconds,
        expires=refresh_expires_in,
        path=settings.refresh_cookie_path,
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=settings.refresh_cookie_path,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
    )


@router.post(
    "/register",
    response_model=AuthResponse,
    summary="Регистрация пользователя",
    description="Создает пользователя и сразу возвращает access/refresh токены",
)
async def register_user(
    user: UsersRegister,
    response: Response,
    service: UsersService = Depends(get_user_service),
):
    auth_response, refresh_token, refresh_expires_in = await service.register_user(user)
    set_refresh_cookie(response, refresh_token, refresh_expires_in)
    return auth_response


@router.post(
    "/login",
    response_model=AuthResponse,
    summary="Вход по логину/паролю",
    description="Вход по кредам и получение access/refresh токенов",
)
async def sign_in_user(
    user: UsersLogin,
    response: Response,
    service: UsersService = Depends(get_user_service),
):
    auth_response, refresh_token, refresh_expires_in = await service.sign_in_user(user)
    set_refresh_cookie(response, refresh_token, refresh_expires_in)
    return auth_response


@router.post(
    "/refresh",
    response_model=AuthResponse,
    summary="Обновление access токена",
    description="Берет refresh токен из cookie, выдает новый access токен и ротирует refresh токен",
)
async def refresh_tokens(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=settings.refresh_cookie_name),
    service: UsersService = Depends(get_user_service),
):
    if refresh_token is None:
        raise UnauthorizedError()

    auth_response, next_refresh_token, refresh_expires_in = await service.refresh_user_tokens(
        refresh_token
    )
    set_refresh_cookie(response, next_refresh_token, refresh_expires_in)
    return auth_response


@router.post(
    "/logout",
    summary="Выход из системы",
    description="Очищает refresh токен из cookie",
)
async def logout(response: Response):
    clear_refresh_cookie(response)
    return {"ok": True}
