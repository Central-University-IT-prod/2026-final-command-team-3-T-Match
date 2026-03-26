from datetime import datetime
from enum import StrEnum

from backend.src.models.user_actions import ActionType
from backend.src.models.users import UserGender
from pydantic import BaseModel


class ActionCreate(BaseModel):
    target_user_id: str
    action_type: ActionType
    recommendation_id: str | None


class ActionResponse(BaseModel):
    id: str
    actor_user_id: str
    target_user_id: str
    action_type: ActionType
    created_at: datetime


class ActionWithMatchResponse(BaseModel):
    action: ActionResponse
    match_id: str | None = None


class ActionDirection(StrEnum):
    incoming = "incoming"
    outgoing = "outgoing"


class ActionUserPreview(BaseModel):
    id: str
    first_name: str
    last_name: str
    age: int | None
    gender: UserGender
    photo_url: str | None
    user_interests: list[str]


class ActionHistoryItem(BaseModel):
    id: str
    action_type: ActionType
    direction: ActionDirection
    created_at: datetime
    user: ActionUserPreview


class ActionHistoryResponse(BaseModel):
    items: list[ActionHistoryItem]
    total: int
    page: int
    size: int
