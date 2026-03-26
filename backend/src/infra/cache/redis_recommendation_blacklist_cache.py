from time import time

from backend.src.domain.interfaces.recommendation_blacklist_cache_interface import (
    RecommendationBlacklistCacheInterface,
)
from redis.asyncio import Redis


class RedisRecommendationBlacklistCache(RecommendationBlacklistCacheInterface):
    def __init__(self, client: Redis, key_prefix: str, default_ttl_seconds: int):
        self.client = client
        self.key_prefix = key_prefix
        self.default_ttl_seconds = default_ttl_seconds

    def _key(self, owner_user_id: str) -> str:
        return f"{self.key_prefix}:{owner_user_id}"

    async def add_user(self, owner_user_id: str, excluded_user_id: str) -> None:
        key = self._key(owner_user_id)
        expires_at = int(time()) + self.default_ttl_seconds
        async with self.client.pipeline(transaction=True) as pipeline:
            pipeline.zadd(key, {excluded_user_id: expires_at})
            if self.default_ttl_seconds > 0:
                pipeline.expire(key, self.default_ttl_seconds)
            await pipeline.execute()

    async def remove_user(self, owner_user_id: str, excluded_user_id: str) -> None:
        await self.client.zrem(self._key(owner_user_id), excluded_user_id)

    async def get_user_ids(self, owner_user_id: str) -> set[str]:
        key = self._key(owner_user_id)
        now = int(time())
        await self.client.zremrangebyscore(key, "-inf", now)
        user_ids = await self.client.zrange(key, 0, -1)
        return set(user_ids)
