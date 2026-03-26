from datetime import date, datetime

from pydantic import BaseModel, Field


class ExperimentVariantMetrics(BaseModel):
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
    avg_latency_ms: int | None = None
    p95_latency_ms: int | None = None
    empty_rate: float = 0.0
    like_rate: float = 0.0
    match_rate: float = 0.0
    first_message_rate: float = 0.0
    block_rate: float = 0.0
    fallback_rate: float = 0.0


class ExperimentMetricsSummaryResponse(BaseModel):
    experiment_key: str
    generated_at: datetime
    date_from: date | None = None
    date_to: date | None = None
    variants: list[ExperimentVariantMetrics] = Field(default_factory=list)
