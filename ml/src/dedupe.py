from __future__ import annotations

from nats.js.errors import NotFoundError


class JetStreamEventDeduplicator:
    def __init__(self, kv_store) -> None:
        self._kv_store = kv_store

    async def is_processed(self, event_id: str) -> bool:
        try:
            await self._kv_store.get(event_id)
            return True
        except NotFoundError:
            return False

    async def mark_processed(self, event_id: str) -> None:
        await self._kv_store.put(event_id, b"1")
