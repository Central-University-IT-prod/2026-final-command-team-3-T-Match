from datetime import datetime

from backend.src.models.recommendations import RecommendationStatus
from backend.src.models.users import UserGender
from pydantic import BaseModel, Field


class RecommendationUserPreview(BaseModel):
    id: str
    first_name: str
    last_name: str
    age: int | None
    gender: UserGender
    photo_url: str | None


class RecommendationExplanationFactor(BaseModel):
    type: str
    title: str
    details: list[str] = Field(default_factory=list)
    strength: str


class RecommendationExplanation(BaseModel):
    summary: str
    badges: list[str] = Field(default_factory=list)
    factors: list[RecommendationExplanationFactor] = Field(default_factory=list)


class RecommendationResponse(BaseModel):
    id: str
    user_id: str
    recommended_user_id: str
    recommended_user: RecommendationUserPreview
    score: int | None
    explanation_reasons: list[str] = Field(default_factory=list)
    explanation_categories: list[str] = Field(default_factory=list)
    explanation: RecommendationExplanation
    status: RecommendationStatus
    created_at: datetime
    shown_at: datetime | None
