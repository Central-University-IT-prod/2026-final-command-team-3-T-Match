from __future__ import annotations

from abc import abstractmethod
from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(slots=True)
class ExperimentVariantMetricsRow:
    variant: str
    assigned_users: int = 0
    recommendation_requests: int = 0
    candidate_loads: int = 0
    empty_recommendations: int = 0
    generated_recommendations: int = 0
    shown_recommendations: int = 0
    likes: int = 0
    dislikes: int = 0
    matches: int = 0
    first_messages: int = 0
    blocks: int = 0
    fallback_count: int = 0
    avg_latency_ms: float | None = None
    p95_latency_ms: float | None = None


class ExperimentMetricsReaderInterface(Protocol):
    @abstractmethod
    async def get_variant_metrics(
        self,
        *,
        experiment_key: str,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[ExperimentVariantMetricsRow]: ...
