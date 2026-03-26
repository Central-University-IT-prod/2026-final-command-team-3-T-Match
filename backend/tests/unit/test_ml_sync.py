import os
from datetime import UTC, datetime

import pytest

os.environ.setdefault("ADMIN_EMAIL", "admin@mail.ru")
os.environ.setdefault("ADMIN_FULLNAME", "Test Test")
os.environ.setdefault("ADMIN_PASSWORD", "123123123aA!")
os.environ.setdefault("DB_HOST", "localhost")
os.environ.setdefault("DB_PORT", "5432")
os.environ.setdefault("DB_NAME", "testdb")
os.environ.setdefault("DB_USER", "postgres")
os.environ.setdefault("DB_PASSWORD", "postgres")
os.environ.setdefault("RANDOM_SECRET", "secret")

from backend.src.application.banking_transaction_service import (
    BankingTransactionService,
)
from backend.src.application.ml_payloads import serialize_transactions_for_ml
from backend.src.application.user_service import UsersService
from backend.src.domain.exceptions import BadRequestError
from backend.src.models.banking_transactions import BankingTransaction
from backend.src.models.users import UserGender, Users
from backend.src.schemas.banking_transactions import (
    BankingTransactionVisibilityUpdateRequest,
)
from backend.src.schemas.users import UsersRegister

pytestmark = pytest.mark.anyio


class FakeUserRepository:
    def __init__(self):
        self.created_user: Users | None = None

    async def create(self, user: Users) -> Users:
        self.created_user = Users(
            id="user-1",
            email=user.email,
            password_hash=user.password_hash,
            gender=user.gender,
            first_name=user.first_name,
            last_name=user.last_name,
            age=user.age,
            photo_url=None,
            createdAt=datetime.now(UTC),
        )
        return self.created_user

    async def get(self, user_id: str) -> Users:
        if self.created_user is not None and self.created_user.id == user_id:
            return self.created_user
        raise AssertionError(f"Unexpected user lookup: {user_id}")


class FakeHashCreator:
    async def create_hash(self, value: str) -> str:
        return f"hash:{value}"


class FakeTokenCreator:
    async def create_access_token(self, user_id: str) -> tuple[str, int]:
        return f"access:{user_id}", 900

    async def create_refresh_token(self, user_id: str) -> tuple[str, int]:
        return f"refresh:{user_id}", 604800


class FakeTransactionGenerator:
    def generate_for_user(
        self,
        *,
        user_id: str,
        gender: UserGender,
        count: int = 50,
    ) -> list[BankingTransaction]:
        return [
            BankingTransaction(
                id="tx-1",
                user_id=user_id,
                real_transaction_dttm=datetime.now(UTC),
                party_rk="party-1",
                transaction_rk="rk-1",
                merchant_type_code="5411",
                merchant_nm="Test Market",
                category_nm="Супермаркеты",
                is_visible=True,
                created_at=datetime.now(UTC),
            )
        ]


class FakeTransactionRepository:
    def __init__(self):
        self.created_many: list[BankingTransaction] = []
        self.all_items: list[BankingTransaction] = []

    async def create_many(self, transactions: list[BankingTransaction]) -> list[BankingTransaction]:
        self.created_many = list(transactions)
        self.all_items = list(transactions)
        return list(transactions)

    async def list_all_by_user_id(self, user_id: str) -> list[BankingTransaction]:
        return [item for item in self.all_items if item.user_id == user_id]

    async def import_for_user(self, transactions: list[BankingTransaction]) -> tuple[int, int]:
        self.all_items.extend(transactions)
        return len(transactions), 0

    async def set_visibility(
        self, transaction_id: str, user_id: str, is_visible: bool
    ) -> BankingTransaction | None:
        for index, item in enumerate(self.all_items):
            if item.id == transaction_id and item.user_id == user_id:
                updated = item.model_copy(update={"is_visible": is_visible})
                self.all_items[index] = updated
                return updated
        return None


class FakePhotoStorage:
    async def replace_user_photo(self, **kwargs) -> str:
        return "/static/test.jpg"


class FakeMlClient:
    def __init__(self):
        self.created_vectors: list[dict] = []
        self.updated_transactions: list[dict] = []

    async def create_user_vector(
        self,
        user_id: str,
        age: int | None,
        gender: str | None,
        transactions: dict[str, object],
    ) -> None:
        self.created_vectors.append(
            {
                "user_id": user_id,
                "age": age,
                "gender": gender,
                "transactions": transactions,
            }
        )

    async def update_transactions_vector(
        self,
        user_id: str,
        transactions: dict[str, object],
        *,
        age: int | None = None,
        gender: str | None = None,
    ) -> None:
        self.updated_transactions.append(
            {
                "user_id": user_id,
                "age": age,
                "gender": gender,
                "transactions": transactions,
            }
        )


async def test_register_user_creates_ml_vector_with_generated_transactions():
    user_repo = FakeUserRepository()
    tx_repo = FakeTransactionRepository()
    ml_client = FakeMlClient()
    service = UsersService(
        repository=user_repo,
        token_creator=FakeTokenCreator(),
        hash_creator=FakeHashCreator(),
        transaction_repository=tx_repo,
        transaction_generator=FakeTransactionGenerator(),
        photo_storage=FakePhotoStorage(),
        ml_client=ml_client,
    )

    auth_response, refresh_token, refresh_ttl = await service.register_user(
        UsersRegister(
            email="ml-user@example.com",
            password="StrongPass123!",
            gender=UserGender.MALE,
            first_name="ML",
            last_name="User",
            age=28,
        )
    )

    assert auth_response.user.id == "user-1"
    assert refresh_token == "refresh:user-1"
    assert refresh_ttl == 604800
    assert len(tx_repo.created_many) == 1
    assert len(ml_client.created_vectors) == 1
    created_vector = ml_client.created_vectors[0]
    assert created_vector["user_id"] == "user-1"
    assert created_vector["age"] == 28
    assert created_vector["gender"] == "MALE"
    assert created_vector["transactions"]["mcc"] == [5411]
    assert created_vector["transactions"]["cat"] == [25]
    assert created_vector["transactions"]["raw_merchants"] == ["Test Market"]
    assert len(created_vector["transactions"]["hour"]) == 1
    assert len(created_vector["transactions"]["dow"]) == 1
    assert len(created_vector["transactions"]["month"]) == 1


async def test_generate_mock_users_respects_requested_age_bounds():
    user_repo = FakeUserRepository()
    tx_repo = FakeTransactionRepository()
    ml_client = FakeMlClient()
    service = UsersService(
        repository=user_repo,
        token_creator=FakeTokenCreator(),
        hash_creator=FakeHashCreator(),
        transaction_repository=tx_repo,
        transaction_generator=FakeTransactionGenerator(),
        photo_storage=FakePhotoStorage(),
        ml_client=ml_client,
    )

    async def fake_fetch_and_store_cat_photo(user_id: str) -> str | None:
        return None

    service._fetch_and_store_cat_photo = fake_fetch_and_store_cat_photo

    response = await service.generate_mock_users(
        count=5,
        age_from=25,
        age_to=27,
    )

    assert response.total_created == 5
    assert all(25 <= item.age <= 27 for item in response.items)


async def test_generate_mock_users_rejects_invalid_age_bounds():
    service = UsersService(
        repository=FakeUserRepository(),
        token_creator=FakeTokenCreator(),
        hash_creator=FakeHashCreator(),
        transaction_repository=FakeTransactionRepository(),
        transaction_generator=FakeTransactionGenerator(),
        photo_storage=FakePhotoStorage(),
        ml_client=FakeMlClient(),
    )

    with pytest.raises(BadRequestError, match="age_from must be less than or equal to age_to"):
        await service.generate_mock_users(count=1, age_from=30, age_to=20)


async def test_update_transaction_visibility_syncs_all_transactions_to_ml():
    user_repo = FakeUserRepository()
    user_repo.created_user = Users(
        id="user-1",
        email="ml-user@example.com",
        password_hash="hash:StrongPass123!",
        gender=UserGender.FEMALE,
        first_name="ML",
        last_name="User",
        age=31,
        photo_url=None,
        createdAt=datetime.now(UTC),
    )
    tx_repo = FakeTransactionRepository()
    tx_repo.all_items = [
        BankingTransaction(
            id="tx-1",
            user_id="user-1",
            real_transaction_dttm=datetime.now(UTC),
            party_rk="party-1",
            transaction_rk="rk-1",
            merchant_type_code="5411",
            merchant_nm="Test Market",
            category_nm="Супермаркеты",
            is_visible=True,
            created_at=datetime.now(UTC),
        ),
        BankingTransaction(
            id="tx-2",
            user_id="user-1",
            real_transaction_dttm=datetime.now(UTC),
            party_rk="party-1",
            transaction_rk="rk-2",
            merchant_type_code="5812",
            merchant_nm="Coffee Place",
            category_nm="Кафе",
            is_visible=True,
            created_at=datetime.now(UTC),
        ),
    ]
    ml_client = FakeMlClient()
    service = BankingTransactionService(
        repository=tx_repo,
        user_repository=user_repo,
        ml_client=ml_client,
    )

    updated = await service.update_transaction_visibility(
        user_id="user-1",
        transaction_id="tx-1",
        body=BankingTransactionVisibilityUpdateRequest(is_visible=False),
    )

    assert updated.is_visible is False
    assert len(ml_client.updated_transactions) == 1
    update_call = ml_client.updated_transactions[0]
    assert update_call["user_id"] == "user-1"
    assert update_call["age"] == 31
    assert update_call["gender"] == "FEMALE"
    assert update_call["transactions"]["mcc"] == [5812]
    assert update_call["transactions"]["cat"] == [20]
    assert update_call["transactions"]["raw_merchants"] == ["Coffee Place"]
    assert len(update_call["transactions"]["hour"]) == 1
    assert len(update_call["transactions"]["dow"]) == 1
    assert len(update_call["transactions"]["month"]) == 1


def test_serialize_transactions_for_ml_keeps_feature_lists_aligned():
    transactions = [
        BankingTransaction(
            id="tx-1",
            user_id="user-1",
            real_transaction_dttm=datetime(2026, 3, 1, 9, 30, tzinfo=UTC),
            party_rk="party-1",
            transaction_rk="rk-1",
            merchant_type_code=None,
            merchant_nm=None,
            category_nm=None,
            is_visible=True,
            created_at=datetime.now(UTC),
        ),
        BankingTransaction(
            id="tx-2",
            user_id="user-1",
            real_transaction_dttm=datetime(2026, 3, 1, 11, 45, tzinfo=UTC),
            party_rk="party-1",
            transaction_rk="rk-2",
            merchant_type_code="5411",
            merchant_nm="Test Market",
            category_nm="Супермаркеты",
            is_visible=True,
            created_at=datetime.now(UTC),
        ),
    ]

    payload = serialize_transactions_for_ml(transactions)
    lengths = {key: len(value) for key, value in payload.items()}

    assert lengths == {
        "mcc": 2,
        "cat": 2,
        "raw_merchants": 2,
        "hour": 2,
        "dow": 2,
        "month": 2,
    }
    assert payload["mcc"] == [1, 5411]
    assert payload["cat"] == [0, 25]
    assert payload["raw_merchants"] == ["", "Test Market"]
    assert payload["hour"] == [9, 11]
    assert payload["dow"] == [6, 6]
    assert payload["month"] == [2, 2]
