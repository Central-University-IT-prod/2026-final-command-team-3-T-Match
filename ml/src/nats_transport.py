from __future__ import annotations

import logging

import orjson
from nats.aio.client import Client as NATS
from pydantic import ValidationError

from .contracts import (
    ErrorResponse,
    InteractionUpdateRequest,
    RecommendationResponse,
    RecommendationRequest,
    StatusResponse,
    TransactionProcessRequest,
)
from .service import MLWorker

logger = logging.getLogger(__name__)


RETRIABLE_INTERACTION_STATUSES = {"user_not_found", "target_not_found"}


async def ensure_stream(js, *, stream_name: str, subjects: list[str]) -> None:
    try:
        await js.stream_info(stream_name)
    except Exception:
        await js.add_stream(name=stream_name, subjects=subjects)


async def ensure_dedup_bucket(js, *, bucket_name: str):
    try:
        return await js.key_value(bucket_name)
    except Exception:
        return await js.create_key_value(bucket=bucket_name, history=1)


class NatsMlTransport:
    def __init__(
        self,
        *,
        nc: NATS,
        js,
        worker: MLWorker,
        transactions_subject: str,
        interactions_subject: str,
        recommendations_subject: str,
        transactions_durable: str,
        interactions_durable: str,
        stream_name: str,
    ) -> None:
        self.nc = nc
        self.js = js
        self.worker = worker
        self.transactions_subject = transactions_subject
        self.interactions_subject = interactions_subject
        self.recommendations_subject = recommendations_subject
        self.transactions_durable = transactions_durable
        self.interactions_durable = interactions_durable
        self.stream_name = stream_name

    async def subscribe(self) -> None:
        await self.js.subscribe(
            self.transactions_subject,
            stream=self.stream_name,
            durable=self.transactions_durable,
            manual_ack=True,
            cb=self._handle_transactions_message,
        )
        await self.js.subscribe(
            self.interactions_subject,
            stream=self.stream_name,
            durable=self.interactions_durable,
            manual_ack=True,
            cb=self._handle_interactions_message,
        )
        await self.nc.subscribe(
            self.recommendations_subject,
            cb=self._handle_recommendations_message,
        )

    async def _handle_transactions_message(self, msg) -> None:
        try:
            request = TransactionProcessRequest.model_validate(orjson.loads(msg.data))
            response = await self.worker.process_transaction(request)
            await msg.ack()
            if msg.reply:
                await self.nc.publish(msg.reply, orjson.dumps(response.model_dump()))
        except ValidationError as exc:
            logger.warning("Invalid transactions payload: %s", exc)
            await msg.ack()
            if msg.reply:
                payload = orjson.dumps(
                    StatusResponse(status="invalid", detail=str(exc)).model_dump()
                )
                await self.nc.publish(msg.reply, payload)
        except Exception:
            logger.exception("Failed to process transactions payload")
            if msg.reply:
                payload = orjson.dumps(
                    ErrorResponse(error="transaction_processing_failed").model_dump()
                )
                await self.nc.publish(msg.reply, payload)
                await msg.ack()
            else:
                await msg.nak()

    async def _handle_interactions_message(self, msg) -> None:
        try:
            request = InteractionUpdateRequest.model_validate(orjson.loads(msg.data))
            response = await self.worker.process_interaction(request)
            if response.status in RETRIABLE_INTERACTION_STATUSES:
                logger.warning(
                    "Retrying interaction event %s because ML prerequisites are missing: %s",
                    request.event_id,
                    response.status,
                )
                await msg.nak()
                return
            await msg.ack()
            if msg.reply:
                await self.nc.publish(msg.reply, orjson.dumps(response.model_dump()))
        except ValidationError as exc:
            logger.warning("Invalid interactions payload: %s", exc)
            await msg.ack()
            if msg.reply:
                payload = orjson.dumps(
                    StatusResponse(status="invalid", detail=str(exc)).model_dump()
                )
                await self.nc.publish(msg.reply, payload)
        except Exception:
            logger.exception("Failed to process interaction payload")
            if msg.reply:
                payload = orjson.dumps(
                    ErrorResponse(error="interaction_processing_failed").model_dump()
                )
                await self.nc.publish(msg.reply, payload)
                await msg.ack()
            else:
                await msg.nak()

    async def _handle_recommendations_message(self, msg) -> None:
        payload: bytes
        try:
            request = RecommendationRequest.model_validate(orjson.loads(msg.data))
            response = await self.worker.get_recommendations(request)
            payload = orjson.dumps(response.model_dump())
        except ValidationError as exc:
            payload = orjson.dumps(
                RecommendationResponse(
                    ok=False,
                    detail=f"invalid request: {exc.errors()}",
                ).model_dump()
            )
        except Exception as exc:
            logger.exception("Failed to process recommendations request")
            payload = orjson.dumps(
                RecommendationResponse(
                    ok=False,
                    detail=str(exc),
                ).model_dump()
            )

        if msg.reply:
            await self.nc.publish(msg.reply, payload)
