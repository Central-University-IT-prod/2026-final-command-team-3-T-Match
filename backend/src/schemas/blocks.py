from datetime import datetime

from backend.src.models.users import UserGender
from pydantic import BaseModel


class BlockUserPreview(BaseModel):
    id: str
    first_name: str
    last_name: str
    age: int | None
    gender: UserGender
    photo_url: str | None


class BlockCreate(BaseModel):
    blocked_user_id: str
    reason: str | None = None


class BlockResponse(BaseModel):
    id: str
    blocker_user_id: str
    blocked_user_id: str
    blocked_user: BlockUserPreview
    reason: str | None
    created_at: datetime


class BlockListResponse(BaseModel):
    items: list[BlockResponse]
    total: int
    page: int
    size: int
