from __future__ import annotations

from abc import abstractmethod
from dataclasses import dataclass
from typing import Protocol

from backend.src.domain.interfaces.ml_client_interface import RecommendationCandidate


@dataclass(slots=True)
class RecommendationGatewayResult:
    candidates: list[RecommendationCandidate]
    experiment_key: str | None = None
    variant: str | None = None
    model_version: str | None = None
    source: str | None = None
    latency_ms: int | None = None
    fallback_used: bool = False
    error_code: str | None = None


class RecommendationGatewayInterface(Protocol):
    @abstractmethod
    async def get_recommendations(
        self,
        user_id: str,
        limit: int = 10,
        age_min: int | None = None,
        age_max: int | None = None,
        gender_target: str | None = None,
    ) -> RecommendationGatewayResult: ...
