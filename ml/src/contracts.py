from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict, Field, field_validator

Vector = NDArray[np.float32]


class InteractionAction(StrEnum):
    like = "like"
    dislike = "dislike"


class TransactionProcessRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    user_id: str
    age: int | None = Field(default=None, ge=18, le=100)
    gender: str | None = None
    mcc: list[int] = Field(default_factory=list)
    cat: list[int] = Field(default_factory=list)
    raw_merchants: list[str] = Field(default_factory=list)
    hour: list[int] = Field(default_factory=list)
    dow: list[int] = Field(default_factory=list)
    month: list[int] = Field(default_factory=list)
    reset_rec_vec: bool = False

    @field_validator("user_id")
    @classmethod
    def validate_user_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("user_id must not be empty")
        return value

    @field_validator("gender")
    @classmethod
    def validate_gender(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("gender must not be empty")
        return value


class InteractionUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    event_id: str
    user_id: str
    target_id: str
    action: InteractionAction

    @field_validator("event_id", "user_id", "target_id")
    @classmethod
    def validate_identifier(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("identifier must not be empty")
        return value


class RecommendationRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    user_id: str
    limit: int = Field(default=5, ge=1, le=100)
    age_min: int | None = Field(default=None, ge=18, le=100)
    age_max: int | None = Field(default=None, ge=18, le=100)
    gender_target: str | None = None

    @field_validator("user_id")
    @classmethod
    def validate_user_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("user_id must not be empty")
        return value

    @field_validator("gender_target")
    @classmethod
    def validate_gender_target(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("gender_target must not be empty")
        return value


class RecommendationMatch(BaseModel):
    user_id: str
    sim: float


class RecommendationResponse(BaseModel):
    ok: bool = True
    matches: list[RecommendationMatch] = Field(default_factory=list)
    detail: str | None = None


class StatusResponse(BaseModel):
    status: str
    detail: str | None = None


class ErrorResponse(BaseModel):
    error: str


@dataclass(slots=True)
class StoredUserVectors:
    user_id: str
    user_vec: Vector
    rec_vec: Vector
    age: int | None = None
    gender: str | None = None


@dataclass(slots=True)
class SearchCandidate:
    user_id: str
    user_vec: Vector
    search_score: float
    age: int | None = None
    gender: str | None = None
