from __future__ import annotations

import hashlib
from dataclasses import dataclass

from backend.src.domain.analytics import AnalyticsEvent, AnalyticsEventType
from backend.src.domain.exceptions import EntityAlreadyExistsError
from backend.src.domain.experiments import (
    RecommendationExperimentVariant,
    normalize_recommendation_variant,
)
from backend.src.domain.interfaces.analytics_event_sink_interface import (
    AnalyticsEventSinkInterface,
)
from backend.src.domain.interfaces.repositories.experiment_assignment_repository_interface import (
    ExperimentAssignmentRepositoryInterface,
)
from backend.src.models.experiment_assignments import ExperimentAssignment


@dataclass(slots=True)
class ExperimentDecision:
    experiment_key: str
    variant: str
    is_new: bool


class ExperimentAssignmentService:
    def __init__(
        self,
        repository: ExperimentAssignmentRepositoryInterface,
        analytics_sink: AnalyticsEventSinkInterface,
        *,
        experiment_key: str,
        ml_rollout_percent: int,
        salt: str,
    ) -> None:
        self.repository = repository
        self.analytics_sink = analytics_sink
        self.experiment_key = experiment_key
        self.ml_rollout_percent = max(0, min(100, ml_rollout_percent))
        self.salt = salt

    async def get_existing_assignment(self, user_id: str) -> ExperimentDecision | None:
        assignment = await self.repository.get_by_user_and_experiment(
            user_id=user_id,
            experiment_key=self.experiment_key,
        )
        if assignment is None:
            return None

        return ExperimentDecision(
            experiment_key=assignment.experiment_key,
            variant=normalize_recommendation_variant(assignment.variant) or assignment.variant,
            is_new=False,
        )

    async def get_or_assign(self, user_id: str) -> ExperimentDecision:
        existing = await self.get_existing_assignment(user_id)
        if existing is not None:
            return existing

        variant = self._choose_variant(user_id)
        try:
            assignment = await self.repository.create_assignment(
                ExperimentAssignment(
                    experiment_key=self.experiment_key,
                    user_id=user_id,
                    variant=variant,
                )
            )
        except EntityAlreadyExistsError:
            assignment = await self.repository.get_by_user_and_experiment(
                user_id=user_id,
                experiment_key=self.experiment_key,
            )
            if assignment is None:
                raise
            return ExperimentDecision(
                experiment_key=assignment.experiment_key,
                variant=normalize_recommendation_variant(assignment.variant) or assignment.variant,
                is_new=False,
            )

        await self.analytics_sink.publish(
            AnalyticsEvent(
                event_type=AnalyticsEventType.experiment_assigned,
                experiment_key=assignment.experiment_key,
                variant=assignment.variant,
                user_id=user_id,
                payload={"assignment_source": "sticky_hash"},
            )
        )
        return ExperimentDecision(
            experiment_key=assignment.experiment_key,
            variant=normalize_recommendation_variant(assignment.variant) or assignment.variant,
            is_new=True,
        )

    def _choose_variant(self, user_id: str) -> str:
        digest = hashlib.sha256(f"{self.experiment_key}:{user_id}:{self.salt}".encode()).digest()
        bucket = int.from_bytes(digest[:4], byteorder="big") % 100
        if bucket < self.ml_rollout_percent:
            return RecommendationExperimentVariant.ml.value
        return RecommendationExperimentVariant.fallback.value
