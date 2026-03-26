from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class AnalyticsEventType(StrEnum):
    experiment_assigned = "experiment_assigned"
    recommendation_requested = "recommendation_requested"
    recommendation_candidates_loaded = "recommendation_candidates_loaded"
    recommendation_empty = "recommendation_empty"
    recommendation_generated = "recommendation_generated"
    recommendation_shown = "recommendation_shown"
    action_like = "action_like"
    action_dislike = "action_dislike"
    match_created = "match_created"
    first_message_sent = "first_message_sent"
    block_created = "block_created"


@dataclass(slots=True)
class AnalyticsEvent:
    event_type: AnalyticsEventType | str
    event_time: datetime = field(default_factory=lambda: datetime.now(UTC))
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    experiment_key: str | None = None
    variant: str | None = None
    user_id: str | None = None
    target_user_id: str | None = None
    recommendation_id: str | None = None
    match_id: str | None = None
    conversation_id: str | None = None
    model_version: str | None = None
    source: str | None = None
    request_id: str | None = None
    latency_ms: int | None = None
    fallback_used: bool = False
    error_code: str | None = None
    payload: dict[str, object] = field(default_factory=dict)
