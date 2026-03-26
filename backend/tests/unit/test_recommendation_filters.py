from datetime import UTC, datetime

import pytest
from backend.src.application.recommendation_service import RecommendationService
from backend.src.domain.exceptions import EntityNotFoundError
from backend.src.domain.interfaces.ml_client_interface import RecommendationCandidate
from backend.src.domain.interfaces.recommendation_gateway_interface import (
    RecommendationGatewayResult,
)
from backend.src.models.banking_transactions import BankingTransaction
from backend.src.models.recommendations import Recommendation, RecommendationStatus
from backend.src.models.users import UserGender, Users

pytestmark = pytest.mark.anyio


class FakeRecommendationRepository:
    def __init__(self):
        self.created: list[Recommendation] = []

    async def get_actioned_user_ids(self, user_id: str) -> set[str]:
        return set()

    async def get_next_for_user(self, user_id: str, exclude_user_ids: set[str]):
        return None

    async def create_recommendation(self, recommendation: Recommendation) -> Recommendation:
        stored = Recommendation(
            id="rec-1",
            user_id=recommendation.user_id,
            recommended_user_id=recommendation.recommended_user_id,
            score=recommendation.score,
            explanation_text=recommendation.explanation_text,
            status=RecommendationStatus.new,
            created_at=datetime.now(UTC),
            shown_at=None,
        )
        self.created.append(stored)
        return stored


class FakeBlockRepository:
    async def get_all_blocked_user_ids(self, user_id: str) -> set[str]:
        return set()


class FakeTransactionRepository:
    def __init__(self, transactions_by_user_id: dict[str, list[BankingTransaction]] | None = None):
        self.transactions_by_user_id = transactions_by_user_id or {}

    async def list_all_by_user_id(self, user_id: str) -> list[BankingTransaction]:
        return list(self.transactions_by_user_id.get(user_id, []))


class FakeActionRepository:
    def __init__(self, total: int = 0):
        self.total = total

    async def get_history(
        self,
        user_id: str,
        limit: int,
        offset: int,
        direction: str | None = None,
        action_type: str | None = None,
    ):
        return [], self.total


class FakeMlClient:
    def __init__(self):
        self.calls: list[dict] = []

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
        return [RecommendationCandidate(user_id="user-b", score=0.91)]


class FakeUserRepository:
    def __init__(self, current_user: Users, target_user: Users):
        self.users = {
            current_user.id: current_user,
            target_user.id: target_user,
        }

    async def get(self, user_id: str) -> Users:
        return self.users[user_id]


class MissingAwareUserRepository(FakeUserRepository):
    async def get(self, user_id: str) -> Users:
        if user_id not in self.users:
            raise EntityNotFoundError
        return self.users[user_id]


class StaleOnlyGateway:
    async def get_recommendations(
        self,
        user_id: str,
        limit: int = 10,
        age_min: int | None = None,
        age_max: int | None = None,
        gender_target: str | None = None,
    ) -> RecommendationGatewayResult:
        return RecommendationGatewayResult(
            candidates=[RecommendationCandidate(user_id="stale-user", score=0.95)],
            experiment_key="ranker_v1",
            variant="ml",
            model_version="ml-v1",
            source="ml",
        )


class FallbackOnlyMlClient:
    def __init__(self):
        self.calls: list[dict] = []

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
        return [RecommendationCandidate(user_id="user-b", score=0.82)]


async def test_recommendation_service_passes_age_window_and_target_gender_to_ml():
    current_user = Users(
        id="user-a",
        email="user-a@example.com",
        password_hash="hash",
        gender=UserGender.FEMALE,
        first_name="Anna",
        last_name="A",
        age=28,
        photo_url=None,
        createdAt=datetime.now(UTC),
    )
    target_user = Users(
        id="user-b",
        email="user-b@example.com",
        password_hash="hash",
        gender=UserGender.MALE,
        first_name="Boris",
        last_name="B",
        age=30,
        photo_url=None,
        createdAt=datetime.now(UTC),
    )
    recommendation_repo = FakeRecommendationRepository()
    ml_client = FakeMlClient()
    service = RecommendationService(
        recommendation_repo=recommendation_repo,
        block_repo=FakeBlockRepository(),
        ml_client=ml_client,
        user_repo=FakeUserRepository(current_user, target_user),
    )

    response = await service.get_next("user-a")

    assert response.recommended_user_id == "user-b"
    assert response.score == 91
    assert ml_client.calls == [
        {
            "user_id": "user-a",
            "limit": 10,
            "age_min": 23,
            "age_max": 33,
            "gender_target": "MALE",
        }
    ]


async def test_recommendation_service_omits_age_window_when_user_age_missing():
    current_user = Users(
        id="user-a",
        email="user-a@example.com",
        password_hash="hash",
        gender=UserGender.MALE,
        first_name="Ivan",
        last_name="I",
        age=None,
        photo_url=None,
        createdAt=datetime.now(UTC),
    )
    target_user = Users(
        id="user-b",
        email="user-b@example.com",
        password_hash="hash",
        gender=UserGender.FEMALE,
        first_name="Maria",
        last_name="M",
        age=26,
        photo_url=None,
        createdAt=datetime.now(UTC),
    )
    recommendation_repo = FakeRecommendationRepository()
    ml_client = FakeMlClient()
    service = RecommendationService(
        recommendation_repo=recommendation_repo,
        block_repo=FakeBlockRepository(),
        ml_client=ml_client,
        user_repo=FakeUserRepository(current_user, target_user),
    )

    await service.get_next("user-a")

    assert ml_client.calls[0]["age_min"] is None
    assert ml_client.calls[0]["age_max"] is None
    assert ml_client.calls[0]["gender_target"] == "FEMALE"


async def test_recommendation_service_uses_fallback_candidates_when_gateway_only_returns_stale_ids():
    current_user = Users(
        id="user-a",
        email="user-a@example.com",
        password_hash="hash",
        gender=UserGender.FEMALE,
        first_name="Anna",
        last_name="A",
        age=28,
        photo_url=None,
        createdAt=datetime.now(UTC),
    )
    target_user = Users(
        id="user-b",
        email="user-b@example.com",
        password_hash="hash",
        gender=UserGender.MALE,
        first_name="Boris",
        last_name="B",
        age=30,
        photo_url=None,
        createdAt=datetime.now(UTC),
    )
    recommendation_repo = FakeRecommendationRepository()
    fallback_ml_client = FallbackOnlyMlClient()
    service = RecommendationService(
        recommendation_repo=recommendation_repo,
        block_repo=FakeBlockRepository(),
        ml_client=FakeMlClient(),
        fallback_ml_client=fallback_ml_client,
        user_repo=MissingAwareUserRepository(current_user, target_user),
        recommendation_gateway=StaleOnlyGateway(),
    )

    response = await service.get_next("user-a")

    assert response.recommended_user_id == "user-b"
    assert response.score == 82
    assert fallback_ml_client.calls == [
        {
            "user_id": "user-a",
            "limit": 100,
            "age_min": 23,
            "age_max": 33,
            "gender_target": "MALE",
        }
    ]


async def test_recommendation_service_returns_structured_explanation():
    current_user = Users(
        id="user-a",
        email="user-a@example.com",
        password_hash="hash",
        gender=UserGender.FEMALE,
        first_name="Anna",
        last_name="A",
        age=28,
        photo_url=None,
        createdAt=datetime.now(UTC),
    )
    target_user = Users(
        id="user-b",
        email="user-b@example.com",
        password_hash="hash",
        gender=UserGender.MALE,
        first_name="Boris",
        last_name="B",
        age=30,
        photo_url=None,
        createdAt=datetime.now(UTC),
    )

    base_dt = datetime(2026, 3, 16, 19, 0, tzinfo=UTC)
    transactions = {
        "user-a": [
            BankingTransaction(
                user_id="user-a",
                real_transaction_dttm=base_dt,
                party_rk="party-a",
                transaction_rk="tx-a-1",
                merchant_type_code="5411",
                merchant_nm="VkusVill",
                category_nm="Супермаркеты",
            ),
            BankingTransaction(
                user_id="user-a",
                real_transaction_dttm=base_dt.replace(day=13, hour=20),
                party_rk="party-a",
                transaction_rk="tx-a-2",
                merchant_type_code="5814",
                merchant_nm="Surf Coffee",
                category_nm="Кофейни",
            ),
            BankingTransaction(
                user_id="user-a",
                real_transaction_dttm=base_dt.replace(day=12, hour=19),
                party_rk="party-a",
                transaction_rk="tx-a-3",
                merchant_type_code="4121",
                merchant_nm="Yandex Go",
                category_nm="Транспорт",
            ),
        ],
        "user-b": [
            BankingTransaction(
                user_id="user-b",
                real_transaction_dttm=base_dt.replace(day=13, hour=19),
                party_rk="party-b",
                transaction_rk="tx-b-1",
                merchant_type_code="5411",
                merchant_nm="Perekrestok",
                category_nm="Супермаркеты",
            ),
            BankingTransaction(
                user_id="user-b",
                real_transaction_dttm=base_dt.replace(day=12, hour=20),
                party_rk="party-b",
                transaction_rk="tx-b-2",
                merchant_type_code="5814",
                merchant_nm="Skuratov Coffee",
                category_nm="Кофейни",
            ),
            BankingTransaction(
                user_id="user-b",
                real_transaction_dttm=base_dt.replace(day=11, hour=19),
                party_rk="party-b",
                transaction_rk="tx-b-3",
                merchant_type_code="4121",
                merchant_nm="Yandex Go",
                category_nm="Транспорт",
            ),
        ],
    }

    service = RecommendationService(
        recommendation_repo=FakeRecommendationRepository(),
        block_repo=FakeBlockRepository(),
        ml_client=FakeMlClient(),
        user_repo=FakeUserRepository(current_user, target_user),
        transaction_repo=FakeTransactionRepository(transactions),
        action_repo=FakeActionRepository(total=3),
    )

    response = await service.get_next("user-a")

    assert (
        response.explanation.summary
        == "У вас пересекаются повседневные категории и похожий ритм жизни."
    )
    assert response.explanation_reasons
    assert "Покупки продуктов" in response.explanation_categories
    assert any(factor.type == "shared_categories" for factor in response.explanation.factors)
    assert any(factor.type == "time_rhythm" for factor in response.explanation.factors)
    assert any(factor.type == "preference_alignment" for factor in response.explanation.factors)
