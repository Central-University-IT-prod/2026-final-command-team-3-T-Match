from __future__ import annotations

from time import time

from redis.asyncio import Redis


class RedisRecommendationBlacklistStore:
    def __init__(self, client: Redis, *, key_prefix: str) -> None:
        self.client = client
        self.key_prefix = key_prefix

    def _key(self, owner_user_id: str) -> str:
        return f"{self.key_prefix}:{owner_user_id}"

    async def get_user_ids(self, owner_user_id: str) -> set[str]:
        key = self._key(owner_user_id)
        now = int(time())
        await self.client.zremrangebyscore(key, "-inf", now)
        user_ids = await self.client.zrange(key, 0, -1)
        return set(user_ids)
