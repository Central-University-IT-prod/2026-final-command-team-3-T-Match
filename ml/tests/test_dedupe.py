import pytest
from nats.js.errors import KeyNotFoundError

from src.dedupe import JetStreamEventDeduplicator

pytestmark = pytest.mark.anyio


class MissingKeyStore:
    async def get(self, event_id: str):
        raise KeyNotFoundError()


class BrokenKeyStore:
    async def get(self, event_id: str):
        raise RuntimeError("kv unavailable")


async def test_jetstream_event_deduplicator_returns_false_for_missing_key() -> None:
    deduplicator = JetStreamEventDeduplicator(MissingKeyStore())

    result = await deduplicator.is_processed("evt-1")

    assert result is False


async def test_jetstream_event_deduplicator_raises_for_kv_errors() -> None:
    deduplicator = JetStreamEventDeduplicator(BrokenKeyStore())

    with pytest.raises(RuntimeError, match="kv unavailable"):
        await deduplicator.is_processed("evt-1")
