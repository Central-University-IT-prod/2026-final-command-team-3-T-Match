import pytest
from backend.src.domain.interfaces.ml_client_interface import RecommendationCandidate
from backend.src.infra.ml.client import MlNatsClient, MlServiceUnavailableError
from backend.src.infra.ml.failover_client import MlFailoverClient

pytestmark = pytest.mark.anyio


class EmptyPrimaryMlClient:
    async def get_recommendations(
        self,
        user_id: str,
        limit: int = 10,
        age_min: int | None = None,
        age_max: int | None = None,
        gender_target: str | None = None,
    ) -> list[RecommendationCandidate]:
        return []

    async def update_actions_vector(
        self,
        actor_user_id: str,
        target_user_id: str,
        action_type: str,
    ) -> None:
        return None

    async def update_transactions_vector(
        self,
        user_id: str,
        transactions: dict[str, object],
        *,
        age: int | None = None,
        gender: str | None = None,
    ) -> None:
        return None

    async def create_user_vector(
        self,
        user_id: str,
        age: int | None,
        gender: str | None,
        transactions: dict[str, object],
    ) -> None:
        return None


class RecordingFallbackMlClient:
    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.action_updates: list[dict] = []
        self.transaction_updates: list[dict] = []
        self.user_vector_creations: list[dict] = []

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
        return [RecommendationCandidate(user_id="fallback-user", score=0.77)]

    async def update_actions_vector(
        self,
        actor_user_id: str,
        target_user_id: str,
        action_type: str,
    ) -> None:
        self.action_updates.append(
            {
                "actor_user_id": actor_user_id,
                "target_user_id": target_user_id,
                "action_type": action_type,
            }
        )
        return None

    async def update_transactions_vector(
        self,
        user_id: str,
        transactions: dict[str, object],
        *,
        age: int | None = None,
        gender: str | None = None,
    ) -> None:
        self.transaction_updates.append(
            {
                "user_id": user_id,
                "transactions": transactions,
                "age": age,
                "gender": gender,
            }
        )
        return None

    async def create_user_vector(
        self,
        user_id: str,
        age: int | None,
        gender: str | None,
        transactions: dict[str, object],
    ) -> None:
        self.user_vector_creations.append(
            {
                "user_id": user_id,
                "age": age,
                "gender": gender,
                "transactions": transactions,
            }
        )
        return None


class NonSuccessStatusMlNatsClient(MlNatsClient):
    def __init__(self, response_payload: bytes) -> None:
        super().__init__(nats_url="nats://example.test")
        self.response_payload = response_payload

    async def _request(self, subject: str, payload: dict) -> bytes:
        return self.response_payload


class NonSuccessRecommendationMlNatsClient(MlNatsClient):
    def __init__(self, response_payload: bytes) -> None:
        super().__init__(nats_url="nats://example.test")
        self.response_payload = response_payload

    async def _request(self, subject: str, payload: dict) -> bytes:
        return self.response_payload


async def test_ml_failover_client_does_not_use_fallback_when_primary_returns_empty():
    fallback = RecordingFallbackMlClient()
    client = MlFailoverClient(
        primary=EmptyPrimaryMlClient(),
        fallback=fallback,
    )

    result = await client.get_recommendations(
        user_id="user-a",
        limit=5,
        age_min=23,
        age_max=33,
        gender_target="FEMALE",
    )

    assert result == []
    assert fallback.calls == []


async def test_ml_failover_client_reports_fallback_metadata_only_when_primary_unavailable():
    class UnavailablePrimaryMlClient(EmptyPrimaryMlClient):
        async def get_recommendations(
            self,
            user_id: str,
            limit: int = 10,
            age_min: int | None = None,
            age_max: int | None = None,
            gender_target: str | None = None,
        ) -> list[RecommendationCandidate]:
            from backend.src.infra.ml.client import MlServiceUnavailableError

            raise MlServiceUnavailableError()

    fallback = RecordingFallbackMlClient()
    client = MlFailoverClient(
        primary=UnavailablePrimaryMlClient(),
        fallback=fallback,
    )

    result = await client.get_recommendations_with_metadata(user_id="user-a")

    assert result.fallback_used is True
    assert result.error_code == "service_unavailable"
    assert [candidate.user_id for candidate in result.candidates] == ["fallback-user"]


async def test_ml_nats_client_raises_when_recommendation_response_is_not_ok():
    client = NonSuccessRecommendationMlNatsClient(
        b'{"ok":false,"matches":[],"detail":"ml_recommendations_unavailable"}'
    )

    with pytest.raises(MlServiceUnavailableError):
        await client.get_recommendations(user_id="user-a")


async def test_ml_failover_client_falls_back_for_recommendations_when_primary_returns_ok_false():
    primary = NonSuccessRecommendationMlNatsClient(
        b'{"ok":false,"matches":[],"detail":"ml_recommendations_unavailable"}'
    )
    fallback = RecordingFallbackMlClient()
    client = MlFailoverClient(primary=primary, fallback=fallback)

    result = await client.get_recommendations_with_metadata(
        user_id="user-a",
        limit=5,
        age_min=23,
        age_max=33,
        gender_target="FEMALE",
    )

    assert result.fallback_used is True
    assert result.error_code == "service_unavailable"
    assert [candidate.user_id for candidate in result.candidates] == ["fallback-user"]
    assert fallback.calls == [
        {
            "user_id": "user-a",
            "limit": 5,
            "age_min": 23,
            "age_max": 33,
            "gender_target": "FEMALE",
        }
    ]


async def test_ml_nats_client_raises_when_status_response_is_not_success():
    client = NonSuccessStatusMlNatsClient(b'{"status":"error","detail":"upstream model failed"}')

    with pytest.raises(MlServiceUnavailableError):
        await client.update_actions_vector(
            actor_user_id="user-a",
            target_user_id="user-b",
            action_type="like",
        )


async def test_ml_failover_client_falls_back_for_action_update_when_primary_returns_bad_status():
    primary = NonSuccessStatusMlNatsClient(b'{"status":"error","detail":"upstream model failed"}')
    fallback = RecordingFallbackMlClient()
    client = MlFailoverClient(primary=primary, fallback=fallback)

    await client.update_actions_vector(
        actor_user_id="user-a",
        target_user_id="user-b",
        action_type="like",
    )

    assert fallback.action_updates == [
        {
            "actor_user_id": "user-a",
            "target_user_id": "user-b",
            "action_type": "like",
        }
    ]


async def test_ml_failover_client_falls_back_for_transaction_update_when_primary_returns_bad_status():
    primary = NonSuccessStatusMlNatsClient(b'{"status":"error","detail":"upstream model failed"}')
    fallback = RecordingFallbackMlClient()
    client = MlFailoverClient(primary=primary, fallback=fallback)

    await client.update_transactions_vector(
        user_id="user-a",
        transactions={"mcc": [5411], "hour": [18]},
        age=28,
        gender="FEMALE",
    )

    assert fallback.transaction_updates == [
        {
            "user_id": "user-a",
            "transactions": {"mcc": [5411], "hour": [18]},
            "age": 28,
            "gender": "FEMALE",
        }
    ]


async def test_ml_failover_client_falls_back_for_user_vector_creation_when_primary_returns_bad_status():
    primary = NonSuccessStatusMlNatsClient(b'{"status":"error","detail":"upstream model failed"}')
    fallback = RecordingFallbackMlClient()
    client = MlFailoverClient(primary=primary, fallback=fallback)

    await client.create_user_vector(
        user_id="user-a",
        age=28,
        gender="FEMALE",
        transactions={"mcc": [5411], "hour": [18]},
    )

    assert fallback.user_vector_creations == [
        {
            "user_id": "user-a",
            "age": 28,
            "gender": "FEMALE",
            "transactions": {"mcc": [5411], "hour": [18]},
        }
    ]
