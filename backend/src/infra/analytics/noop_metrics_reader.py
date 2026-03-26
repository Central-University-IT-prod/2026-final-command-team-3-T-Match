from datetime import date

from backend.src.domain.exceptions import AppException
from backend.src.domain.interfaces.experiment_metrics_reader_interface import (
    ExperimentMetricsReaderInterface,
    ExperimentVariantMetricsRow,
)


class AnalyticsUnavailableError(AppException):
    status_code = 503
    message = "Analytics storage is unavailable"


class NoopExperimentMetricsReader(ExperimentMetricsReaderInterface):
    async def get_variant_metrics(
        self,
        *,
        experiment_key: str,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[ExperimentVariantMetricsRow]:
        raise AnalyticsUnavailableError(details={"reason": "ClickHouse integration is disabled"})
