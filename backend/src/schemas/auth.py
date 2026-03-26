from backend.src.schemas.users import UsersResponse
from pydantic import BaseModel


class AuthResponse(BaseModel):
    accessToken: str
    expiresIn: int
    user: UsersResponse
