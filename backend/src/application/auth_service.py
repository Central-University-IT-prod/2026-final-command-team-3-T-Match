from backend.src.domain.exceptions import AccessDeniedError
from backend.src.models.users import Users


def authorize_roles(user: Users, allowed_roles: list[str]) -> None:
    if user.role.value not in allowed_roles:
        raise AccessDeniedError
