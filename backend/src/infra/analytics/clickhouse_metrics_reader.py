from __future__ import annotations

import asyncio
import json
from datetime import date, datetime, timedelta
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from backend.src.domain.exceptions import AppException
from backend.src.domain.interfaces.experiment_metrics_reader_interface import (
    ExperimentMetricsReaderInterface,
    ExperimentVariantMetricsRow,
)


class AnalyticsUnavailableError(AppException):
    status_code = 503
    message = "Analytics storage is unavailable"


class ClickHouseExperimentMetricsReader(ExperimentMetricsReaderInterface):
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

    async def get_variant_metrics(
        self,
        *,
        experiment_key: str,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[ExperimentVariantMetricsRow]:
        query = self._build_summary_query(
            experiment_key=experiment_key,
            date_from=date_from,
            date_to=date_to,
        )
        payload = await asyncio.to_thread(self._execute_json_query_sync, query)
        return [self._deserialize_row(row) for row in payload.get("data", [])]

    def _build_summary_query(
        self,
        *,
        experiment_key: str,
        date_from: date | None,
        date_to: date | None,
    ) -> str:
        filters = [f"experiment_key = {self._quote_literal(experiment_key)}"]
        if date_from is not None:
            filters.append(
                f"event_time >= toDateTime64({self._quote_literal(self._format_date_start(date_from))}, 3, 'UTC')"
            )
        if date_to is not None:
            filters.append(
                f"event_time < toDateTime64({self._quote_literal(self._format_date_end(date_to))}, 3, 'UTC')"
            )

        where_clause = " AND ".join(filters)
        return f"""
        SELECT
            multiIf(
                variant = 'mock', 'fallback',
                isNull(variant), 'unknown',
                variant
            ) AS variant,
            uniqExactIf(user_id, event_type = 'experiment_assigned') AS assigned_users,
            countIf(event_type = 'recommendation_requested') AS recommendation_requests,
            countIf(event_type = 'recommendation_candidates_loaded') AS candidate_loads,
            countIf(event_type = 'recommendation_empty') AS empty_recommendations,
            countIf(event_type = 'recommendation_generated') AS generated_recommendations,
            countIf(event_type = 'recommendation_shown') AS shown_recommendations,
            countIf(event_type = 'action_like') AS likes,
            countIf(event_type = 'action_dislike') AS dislikes,
            countIf(event_type = 'match_created') AS matches,
            countIf(event_type = 'first_message_sent') AS first_messages,
            countIf(event_type = 'block_created') AS blocks,
            sumIf(fallback_used, event_type = 'recommendation_candidates_loaded') AS fallback_count,
            avgIf(latency_ms, event_type = 'recommendation_candidates_loaded' AND latency_ms IS NOT NULL) AS avg_latency_ms,
            quantileTDigestIf(0.95)(latency_ms, event_type = 'recommendation_candidates_loaded' AND latency_ms IS NOT NULL) AS p95_latency_ms
        FROM {self.database}.{self.table}
        WHERE {where_clause}
        GROUP BY variant
        ORDER BY variant
        FORMAT JSON
        """.strip()

    def _execute_json_query_sync(self, query: str) -> dict[str, object]:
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
            data=b"",
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            details = exc.read().decode("utf-8", errors="ignore")
            raise AnalyticsUnavailableError(details={"reason": details}) from exc
        except URLError as exc:
            raise AnalyticsUnavailableError(details={"reason": repr(exc)}) from exc

    def _deserialize_row(self, row: dict[str, object]) -> ExperimentVariantMetricsRow:
        return ExperimentVariantMetricsRow(
            variant=str(row.get("variant") or "unknown"),
            assigned_users=int(row.get("assigned_users") or 0),
            recommendation_requests=int(row.get("recommendation_requests") or 0),
            candidate_loads=int(row.get("candidate_loads") or 0),
            empty_recommendations=int(row.get("empty_recommendations") or 0),
            generated_recommendations=int(row.get("generated_recommendations") or 0),
            shown_recommendations=int(row.get("shown_recommendations") or 0),
            likes=int(row.get("likes") or 0),
            dislikes=int(row.get("dislikes") or 0),
            matches=int(row.get("matches") or 0),
            first_messages=int(row.get("first_messages") or 0),
            blocks=int(row.get("blocks") or 0),
            fallback_count=int(row.get("fallback_count") or 0),
            avg_latency_ms=(
                float(row["avg_latency_ms"]) if row.get("avg_latency_ms") is not None else None
            ),
            p95_latency_ms=(
                float(row["p95_latency_ms"]) if row.get("p95_latency_ms") is not None else None
            ),
        )

    def _quote_literal(self, value: str) -> str:
        escaped = value.replace("\\", "\\\\").replace("'", "''")
        return f"'{escaped}'"

    def _format_date_start(self, value: date) -> str:
        return datetime.combine(value, datetime.min.time()).strftime("%Y-%m-%d %H:%M:%S")

    def _format_date_end(self, value: date) -> str:
        end = datetime.combine(value + timedelta(days=1), datetime.min.time())
        return end.strftime("%Y-%m-%d %H:%M:%S")
