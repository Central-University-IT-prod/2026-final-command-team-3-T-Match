from __future__ import annotations

import csv
from datetime import UTC, date, datetime
from io import StringIO

from backend.src.domain.experiments import RecommendationExperimentVariant
from backend.src.domain.interfaces.experiment_metrics_reader_interface import (
    ExperimentMetricsReaderInterface,
    ExperimentVariantMetricsRow,
)
from backend.src.schemas.experiments import (
    ExperimentMetricsSummaryResponse,
    ExperimentVariantMetrics,
)


class ExperimentMetricsService:
    def __init__(self, reader: ExperimentMetricsReaderInterface) -> None:
        self.reader = reader

    async def get_summary(
        self,
        *,
        experiment_key: str,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> ExperimentMetricsSummaryResponse:
        rows = await self.reader.get_variant_metrics(
            experiment_key=experiment_key,
            date_from=date_from,
            date_to=date_to,
        )
        rows_by_variant = {row.variant: row for row in rows}

        variants = [
            self._to_schema(
                rows_by_variant.get(
                    variant.value,
                    ExperimentVariantMetricsRow(variant=variant.value),
                )
            )
            for variant in RecommendationExperimentVariant
        ]

        for variant_name, row in rows_by_variant.items():
            if variant_name not in {variant.value for variant in RecommendationExperimentVariant}:
                variants.append(self._to_schema(row))

        return ExperimentMetricsSummaryResponse(
            experiment_key=experiment_key,
            generated_at=datetime.now(UTC),
            date_from=date_from,
            date_to=date_to,
            variants=variants,
        )

    async def export_summary_csv(
        self,
        *,
        experiment_key: str,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> str:
        summary = await self.get_summary(
            experiment_key=experiment_key,
            date_from=date_from,
            date_to=date_to,
        )
        buffer = StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "experiment_key",
                "variant",
                "assigned_users",
                "recommendation_requests",
                "candidate_loads",
                "empty_recommendations",
                "generated_recommendations",
                "shown_recommendations",
                "likes",
                "dislikes",
                "matches",
                "first_messages",
                "blocks",
                "fallback_count",
                "avg_latency_ms",
                "p95_latency_ms",
                "empty_rate",
                "like_rate",
                "match_rate",
                "first_message_rate",
                "block_rate",
                "fallback_rate",
            ]
        )
        for variant in summary.variants:
            writer.writerow(
                [
                    summary.experiment_key,
                    variant.variant,
                    variant.assigned_users,
                    variant.recommendation_requests,
                    variant.candidate_loads,
                    variant.empty_recommendations,
                    variant.generated_recommendations,
                    variant.shown_recommendations,
                    variant.likes,
                    variant.dislikes,
                    variant.matches,
                    variant.first_messages,
                    variant.blocks,
                    variant.fallback_count,
                    variant.avg_latency_ms,
                    variant.p95_latency_ms,
                    variant.empty_rate,
                    variant.like_rate,
                    variant.match_rate,
                    variant.first_message_rate,
                    variant.block_rate,
                    variant.fallback_rate,
                ]
            )
        return buffer.getvalue()

    def _to_schema(self, row: ExperimentVariantMetricsRow) -> ExperimentVariantMetrics:
        return ExperimentVariantMetrics(
            variant=row.variant,
            assigned_users=row.assigned_users,
            recommendation_requests=row.recommendation_requests,
            candidate_loads=row.candidate_loads,
            empty_recommendations=row.empty_recommendations,
            generated_recommendations=row.generated_recommendations,
            shown_recommendations=row.shown_recommendations,
            likes=row.likes,
            dislikes=row.dislikes,
            matches=row.matches,
            first_messages=row.first_messages,
            blocks=row.blocks,
            fallback_count=row.fallback_count,
            avg_latency_ms=(round(row.avg_latency_ms) if row.avg_latency_ms is not None else None),
            p95_latency_ms=(round(row.p95_latency_ms) if row.p95_latency_ms is not None else None),
            empty_rate=self._ratio(row.empty_recommendations, row.recommendation_requests),
            like_rate=self._ratio(row.likes, row.shown_recommendations),
            match_rate=self._ratio(row.matches, row.shown_recommendations),
            first_message_rate=self._ratio(row.first_messages, row.shown_recommendations),
            block_rate=self._ratio(row.blocks, row.shown_recommendations),
            fallback_rate=self._ratio(row.fallback_count, row.candidate_loads),
        )

    def _ratio(self, numerator: int, denominator: int) -> float:
        if denominator <= 0:
            return 0.0
        return round(numerator / denominator, 4)
