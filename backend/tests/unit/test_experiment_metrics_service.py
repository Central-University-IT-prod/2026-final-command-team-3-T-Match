import pytest
from backend.src.application.experiment_metrics_service import ExperimentMetricsService
from backend.src.domain.interfaces.experiment_metrics_reader_interface import (
    ExperimentVariantMetricsRow,
)

pytestmark = pytest.mark.anyio


class FakeExperimentMetricsReader:
    async def get_variant_metrics(self, *, experiment_key, date_from=None, date_to=None):
        assert experiment_key == "ranker_v1"
        return [
            ExperimentVariantMetricsRow(
                variant="ml",
                assigned_users=12,
                recommendation_requests=20,
                candidate_loads=18,
                empty_recommendations=2,
                generated_recommendations=17,
                shown_recommendations=10,
                likes=4,
                dislikes=6,
                matches=2,
                first_messages=1,
                blocks=1,
                fallback_count=3,
                avg_latency_ms=140.4,
                p95_latency_ms=311.7,
            )
        ]


async def test_experiment_metrics_service_builds_summary_with_default_variants():
    service = ExperimentMetricsService(reader=FakeExperimentMetricsReader())

    summary = await service.get_summary(experiment_key="ranker_v1")

    assert summary.experiment_key == "ranker_v1"
    assert len(summary.variants) == 2

    ml_variant = next(variant for variant in summary.variants if variant.variant == "ml")
    fallback_variant = next(
        variant for variant in summary.variants if variant.variant == "fallback"
    )

    assert ml_variant.assigned_users == 12
    assert ml_variant.empty_rate == 0.1
    assert ml_variant.like_rate == 0.4
    assert ml_variant.match_rate == 0.2
    assert ml_variant.first_message_rate == 0.1
    assert ml_variant.block_rate == 0.1
    assert ml_variant.fallback_rate == 0.1667
    assert ml_variant.avg_latency_ms == 140
    assert ml_variant.p95_latency_ms == 312

    assert fallback_variant.assigned_users == 0
    assert fallback_variant.like_rate == 0.0


async def test_experiment_metrics_service_exports_csv():
    service = ExperimentMetricsService(reader=FakeExperimentMetricsReader())

    csv_payload = await service.export_summary_csv(experiment_key="ranker_v1")

    assert "experiment_key,variant,assigned_users" in csv_payload
    assert (
        "ranker_v1,ml,12,20,18,2,17,10,4,6,2,1,1,3,140,312,0.1,0.4,0.2,0.1,0.1,0.1667"
        in csv_payload
    )
