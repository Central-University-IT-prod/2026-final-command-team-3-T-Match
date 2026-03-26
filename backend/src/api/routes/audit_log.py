from backend.src.api.deps import get_audit_service, get_current_user
from backend.src.application.audit_service import AuditService
from backend.src.models.users import Users
from backend.src.schemas.audit_log import AuditLogListResponse
from fastapi import APIRouter, Depends, Query

router = APIRouter()


@router.get(
    "/me",
    response_model=AuditLogListResponse,
    summary="Аудит-лог текущего пользователя",
    description="Возвращает записи аудит-лога для текущего авторизованного пользователя.",
)
async def get_my_audit_log(
    page: int = Query(0, ge=0),
    size: int = Query(20, ge=1, le=100),
    current_user: Users = Depends(get_current_user),
    service: AuditService = Depends(get_audit_service),
):
    return await service.get_user_log(
        user_id=current_user.id,
        page=page,
        size=size,
    )


@router.get(
    "",
    response_model=AuditLogListResponse,
    summary="Полный аудит-лог (админ)",
    description="Возвращает все записи аудит-лога. Доступно только администраторам.",
)
async def get_audit_log(
    page: int = Query(0, ge=0),
    size: int = Query(50, ge=1, le=100),
    action: str | None = Query(None, description="Фильтр по типу действия"),
    current_user: Users = Depends(get_current_user),
    service: AuditService = Depends(get_audit_service),
):
    from backend.src.application.auth_service import authorize_roles
    from backend.src.models.users import UserRole

    authorize_roles(current_user, [UserRole.ADMIN.value])
    return await service.get_all_log(page=page, size=size, action=action)
