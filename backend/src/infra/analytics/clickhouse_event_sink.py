from __future__ import annotations

import asyncio
import json
import logging
from datetime import UTC
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from backend.src.domain.analytics import AnalyticsEvent
from backend.src.domain.interfaces.analytics_event_sink_interface import (
    AnalyticsEventSinkInterface,
)

logger = logging.getLogger(__name__)


class ClickHouseAnalyticsEventSink(AnalyticsEventSinkInterface):
    def __init__(
        self,
        *,
        host: str,
        port: int,
        database: str,
        user: str,
        password: str,
        table: str,
        secure: bool = False,
        timeout_seconds: float = 3.0,
    ) -> None:
        protocol = "https" if secure else "http"
        self.base_url = f"{protocol}://{host}:{port}/"
        self.database = database
        self.user = user
        self.password = password
        self.table = table
        self.timeout_seconds = timeout_seconds

    async def ensure_schema(self) -> None:
        queries = [
            f"CREATE DATABASE IF NOT EXISTS {self.database}",
            f"""
            CREATE TABLE IF NOT EXISTS {self.database}.{self.table} (
                event_id String,
                event_time DateTime64(3, 'UTC'),
                event_type LowCardinality(String),
                experiment_key Nullable(String),
                variant Nullable(String),
                user_id Nullable(String),
                target_user_id Nullable(String),
                recommendation_id Nullable(String),
                match_id Nullable(String),
                conversation_id Nullable(String),
                model_version Nullable(String),
                source Nullable(String),
                request_id Nullable(String),
                latency_ms Nullable(UInt32),
                fallback_used UInt8,
                error_code Nullable(String),
                payload_json String
            )
            ENGINE = MergeTree
            ORDER BY (event_time, event_type, event_id)
            """.strip(),
        ]

        for query in queries:
            await self._run_query(query, suppress_errors=False)

    async def publish(self, event: AnalyticsEvent) -> None:
        row = self._serialize_event(event)
        query = f"INSERT INTO {self.database}.{self.table} FORMAT JSONEachRow"
        payload = json.dumps(row, ensure_ascii=False).encode("utf-8")
        await self._post(query=query, body=payload, suppress_errors=True)

    async def _run_query(self, query: str, *, suppress_errors: bool) -> None:
        await self._post(query=query, body=b"", suppress_errors=suppress_errors)

    async def _post(self, *, query: str, body: bytes, suppress_errors: bool) -> None:
        try:
            await asyncio.to_thread(self._post_sync, query, body)
        except Exception:
            if not suppress_errors:
                raise
            logger.warning("ClickHouse request failed", exc_info=True)

    def _post_sync(self, query: str, body: bytes) -> None:
        params = urlencode(
            {
                "query": query,
                "user": self.user,
                "password": self.password,
            }
        )
        request = Request(
            url=f"{self.base_url}?{params}",
            method="POST",
            data=body,
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                response.read()
        except URLError as exc:
            raise RuntimeError(f"ClickHouse unavailable: {exc}") from exc

    def _serialize_event(self, event: AnalyticsEvent) -> dict[str, object]:
        event_time = event.event_time.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        return {
            "event_id": event.event_id,
            "event_time": event_time,
            "event_type": str(event.event_type),
            "experiment_key": event.experiment_key,
            "variant": event.variant,
            "user_id": event.user_id,
            "target_user_id": event.target_user_id,
            "recommendation_id": event.recommendation_id,
            "match_id": event.match_id,
            "conversation_id": event.conversation_id,
            "model_version": event.model_version,
            "source": event.source,
            "request_id": event.request_id,
            "latency_ms": event.latency_ms,
            "fallback_used": 1 if event.fallback_used else 0,
            "error_code": event.error_code,
            "payload_json": json.dumps(event.payload, ensure_ascii=False, default=str),
        }
