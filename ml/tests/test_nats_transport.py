import json

import pytest

from src.contracts import StatusResponse
from src.nats_transport import NatsMlTransport

pytestmark = pytest.mark.anyio


class FakeWorker:
    def __init__(self, interaction_status: str) -> None:
        self.interaction_status = interaction_status

    async def process_interaction(self, request) -> StatusResponse:
        return StatusResponse(status=self.interaction_status)


class FakeMsg:
    def __init__(self, payload: dict[str, object]) -> None:
        self.data = json.dumps(payload).encode("utf-8")
        self.reply = None
        self.ack_calls = 0
        self.nak_calls = 0

    async def ack(self) -> None:
        self.ack_calls += 1

    async def nak(self) -> None:
        self.nak_calls += 1


def build_transport(interaction_status: str) -> NatsMlTransport:
    return NatsMlTransport(
        nc=object(),
        js=object(),
        worker=FakeWorker(interaction_status),
        transactions_subject="ml.transactions.process",
        interactions_subject="ml.interactions.update",
        recommendations_subject="ml.recommendations.get",
        transactions_durable="ml-transactions-worker",
        interactions_durable="ml-interactions-worker",
        stream_name="ML_EVENTS",
    )


async def test_interaction_message_is_retried_when_user_vectors_are_missing() -> None:
    transport = build_transport("user_not_found")
    msg = FakeMsg(
        {
            "event_id": "evt-1",
            "user_id": "user-1",
            "target_id": "user-2",
            "action": "like",
        }
    )

    await transport._handle_interactions_message(msg)

    assert msg.ack_calls == 0
    assert msg.nak_calls == 1


async def test_interaction_message_is_acked_after_successful_processing() -> None:
    transport = build_transport("updated")
    msg = FakeMsg(
        {
            "event_id": "evt-2",
            "user_id": "user-1",
            "target_id": "user-2",
            "action": "like",
        }
    )

    await transport._handle_interactions_message(msg)

    assert msg.ack_calls == 1
    assert msg.nak_calls == 0
