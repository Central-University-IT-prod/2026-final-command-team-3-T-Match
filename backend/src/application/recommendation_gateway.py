from __future__ import annotations

from time import perf_counter

from backend.src.application.experiment_service import ExperimentAssignmentService
from backend.src.domain.experiments import (
    RecommendationExperimentVariant,
    normalize_recommendation_variant,
)
from backend.src.domain.interfaces.ml_client_interface import MlClientInterface
from backend.src.domain.interfaces.recommendation_gateway_interface import (
    RecommendationGatewayInterface,
    RecommendationGatewayResult,
)
from backend.src.infra.ml.failover_client import MlFailoverClient


class RecommendationGateway(RecommendationGatewayInterface):
    def __init__(
        self,
        *,
        primary_client: MlClientInterface,
        fallback_client: MlClientInterface,
        experiment_assignment_service: ExperimentAssignmentService,
        ml_model_version: str,
        fallback_model_version: str = "fallback-client",
    ) -> None:
        self.primary_client = primary_client
        self.fallback_client = fallback_client
        self.experiment_assignment_service = experiment_assignment_service
        self.ml_model_version = ml_model_version
        self.fallback_model_version = fallback_model_version

    async def get_recommendations(
        self,
        user_id: str,
        limit: int = 10,
        age_min: int | None = None,
        age_max: int | None = None,
        gender_target: str | None = None,
    ) -> RecommendationGatewayResult:
        assignment = await self.experiment_assignment_service.get_or_assign(user_id)
        normalized_variant = normalize_recommendation_variant(assignment.variant)
        if normalized_variant == RecommendationExperimentVariant.ml.value:
            client = self.primary_client
            source = RecommendationExperimentVariant.ml.value
            model_version = self.ml_model_version
        else:
            client = self.fallback_client
            source = RecommendationExperimentVariant.fallback.value
            model_version = self.fallback_model_version

        started_at = perf_counter()
        fallback_used = False
        error_code = None
        if isinstance(client, MlFailoverClient):
            result = await client.get_recommendations_with_metadata(
                user_id=user_id,
                limit=limit,
                age_min=age_min,
                age_max=age_max,
                gender_target=gender_target,
            )
            candidates = result.candidates
            fallback_used = result.fallback_used
            error_code = result.error_code
        else:
            candidates = await client.get_recommendations(
                user_id=user_id,
                limit=limit,
                age_min=age_min,
                age_max=age_max,
                gender_target=gender_target,
            )
        latency_ms = round((perf_counter() - started_at) * 1000)

        return RecommendationGatewayResult(
            candidates=candidates,
            experiment_key=assignment.experiment_key,
            variant=normalized_variant,
            model_version=model_version,
            source=source,
            latency_ms=latency_ms,
            fallback_used=fallback_used,
            error_code=error_code,
        )
