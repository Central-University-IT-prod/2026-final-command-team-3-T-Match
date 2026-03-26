import pytest
from backend.src.application.experiment_service import ExperimentDecision
from backend.src.application.recommendation_gateway import RecommendationGateway
from backend.src.domain.interfaces.ml_client_interface import RecommendationCandidate

pytestmark = pytest.mark.anyio


class StubExperimentAssignmentService:
    def __init__(self, variant: str) -> None:
        self.variant = variant
        self.calls: list[str] = []

    async def get_or_assign(self, user_id: str) -> ExperimentDecision:
        self.calls.append(user_id)
        return ExperimentDecision(
            experiment_key="ranker_v1",
            variant=self.variant,
            is_new=False,
        )


class RecordingMlClient:
    def __init__(self, candidate_user_id: str) -> None:
        self.candidate_user_id = candidate_user_id
        self.calls: list[dict[str, object]] = []

    async def get_recommendations(
        self,
        user_id: str,
        limit: int = 10,
        age_min: int | None = None,
        age_max: int | None = None,
        gender_target: str | None = None,
    ) -> list[RecommendationCandidate]:
        self.calls.append(
            {
                "user_id": user_id,
                "limit": limit,
                "age_min": age_min,
                "age_max": age_max,
                "gender_target": gender_target,
            }
        )
        return [RecommendationCandidate(user_id=self.candidate_user_id, score=0.88)]


async def test_recommendation_gateway_uses_primary_ml_for_ml_variant():
    primary_client = RecordingMlClient(candidate_user_id="ml-user")
    fallback_client = RecordingMlClient(candidate_user_id="fallback-user")
    gateway = RecommendationGateway(
        primary_client=primary_client,
        fallback_client=fallback_client,
        experiment_assignment_service=StubExperimentAssignmentService(variant="ml"),
        ml_model_version="ml-v1",
    )

    result = await gateway.get_recommendations(
        user_id="user-a",
        limit=5,
        age_min=20,
        age_max=30,
        gender_target="FEMALE",
    )

    assert [candidate.user_id for candidate in result.candidates] == ["ml-user"]
    assert result.experiment_key == "ranker_v1"
    assert result.variant == "ml"
    assert result.source == "ml"
    assert result.model_version == "ml-v1"
    assert result.latency_ms is not None
    assert len(primary_client.calls) == 1
    assert fallback_client.calls == []


async def test_recommendation_gateway_uses_fallback_client_for_fallback_variant():
    primary_client = RecordingMlClient(candidate_user_id="ml-user")
    fallback_client = RecordingMlClient(candidate_user_id="fallback-user")
    gateway = RecommendationGateway(
        primary_client=primary_client,
        fallback_client=fallback_client,
        experiment_assignment_service=StubExperimentAssignmentService(variant="fallback"),
        ml_model_version="ml-v1",
    )

    result = await gateway.get_recommendations(user_id="user-b")

    assert [candidate.user_id for candidate in result.candidates] == ["fallback-user"]
    assert result.experiment_key == "ranker_v1"
    assert result.variant == "fallback"
    assert result.source == "fallback"
    assert result.model_version == "fallback-client"
    assert result.latency_ms is not None
    assert primary_client.calls == []
    assert len(fallback_client.calls) == 1
