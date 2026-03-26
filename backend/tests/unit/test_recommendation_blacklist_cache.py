from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from backend.src.application.action_service import ActionService
from backend.src.models.user_actions import ActionType, UserAction
from backend.src.schemas.actions import ActionCreate

pytestmark = pytest.mark.anyio


class FakeBlacklistCache:
    def __init__(self):
        self.values: dict[str, set[str]] = {}
        self.add_calls: list[tuple[str, str]] = []

    async def add_user(self, owner_user_id: str, excluded_user_id: str) -> None:
        self.add_calls.append((owner_user_id, excluded_user_id))
        self.values.setdefault(owner_user_id, set()).add(excluded_user_id)

    async def remove_user(self, owner_user_id: str, excluded_user_id: str) -> None:
        self.values.setdefault(owner_user_id, set()).discard(excluded_user_id)

    async def get_user_ids(self, owner_user_id: str) -> set[str]:
        return set(self.values.get(owner_user_id, set()))


class FakeActionRepository:
    async def get_by_actor_and_target(self, actor_user_id: str, target_user_id: str):
        return None

    async def create_action(self, action: UserAction) -> UserAction:
        return UserAction(
            id="action-1",
            actor_user_id=action.actor_user_id,
            target_user_id=action.target_user_id,
            action_type=action.action_type,
            recommendation_id=action.recommendation_id,
            created_at=datetime.now(UTC),
        )

    async def has_mutual_like(self, actor_user_id: str, target_user_id: str) -> bool:
        return False


class FakeBlockRepositoryForActions:
    async def get_by_users(self, blocker_user_id: str, blocked_user_id: str):
        return None


class FakeMatchRepository:
    pass


class FakeRecommendationRepository:
    async def update_status(self, recommendation_id: str, status):
        return None


class FakeConversationRepository:
    async def save_conversation_and_match(self, conversation, match):
        return None


class FakeUserRepositoryForActions:
    async def get(self, user_id: str):
        return SimpleNamespace(id=user_id)


class FakeTransactionRepositoryForActions:
    async def list_all_by_user_id(self, user_id: str):
        raise AssertionError(
            f"transaction_repo.list_all_by_user_id should not be called in create_action test: {user_id}"
        )


class FakeMlClient:
    def __init__(self):
        self.calls = []

    async def update_actions_vector(self, actor_user_id: str, target_user_id: str, action_type):
        self.calls.append((actor_user_id, target_user_id, action_type))


async def test_action_service_adds_target_to_recommendation_blacklist_cache():
    cache = FakeBlacklistCache()
    ml_client = FakeMlClient()
    service = ActionService(
        action_repo=FakeActionRepository(),
        match_repo=FakeMatchRepository(),
        recommendation_repo=FakeRecommendationRepository(),
        block_repo=FakeBlockRepositoryForActions(),
        conversation_repo=FakeConversationRepository(),
        user_repo=FakeUserRepositoryForActions(),
        transaction_repo=FakeTransactionRepositoryForActions(),
        ml_client=ml_client,
        recommendation_blacklist_cache=cache,
    )

    await service.create_action(
        actor_user_id="user-a",
        body=ActionCreate(
            target_user_id="user-b",
            action_type=ActionType.like,
            recommendation_id=None,
        ),
    )

    assert await cache.get_user_ids("user-a") == {"user-b"}
    assert cache.add_calls == [("user-a", "user-b")]
    assert ml_client.calls == [("user-a", "user-b", ActionType.like)]
