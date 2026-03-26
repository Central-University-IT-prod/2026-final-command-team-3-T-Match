from datetime import date

from backend.src.api.deps import get_current_user, get_experiment_metrics_service
from backend.src.application.auth_service import authorize_roles
from backend.src.application.experiment_metrics_service import ExperimentMetricsService
from backend.src.models.users import UserRole, Users
from backend.src.schemas.experiments import ExperimentMetricsSummaryResponse
from fastapi import APIRouter, Depends, Query, Response

router = APIRouter()


@router.get(
    "/{experiment_key}/metrics",
    response_model=ExperimentMetricsSummaryResponse,
    summary="Агрегированные метрики эксперимента",
    description="Возвращает агрегированные метрики A/B-эксперимента по вариантам.",
)
async def get_experiment_metrics(
    experiment_key: str,
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    current_user: Users = Depends(get_current_user),
    service: ExperimentMetricsService = Depends(get_experiment_metrics_service),
):
    authorize_roles(
        current_user,
        [UserRole.ADMIN.value],
    )
    return await service.get_summary(
        experiment_key=experiment_key,
        date_from=date_from,
        date_to=date_to,
    )


@router.get(
    "/{experiment_key}/metrics/export",
    summary="CSV-экспорт метрик эксперимента",
    description="Возвращает агрегированные метрики A/B-эксперимента в CSV.",
)
async def export_experiment_metrics(
    experiment_key: str,
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    current_user: Users = Depends(get_current_user),
    service: ExperimentMetricsService = Depends(get_experiment_metrics_service),
):
    authorize_roles(
        current_user,
        [UserRole.ADMIN.value],
    )
    csv_content = await service.export_summary_csv(
        experiment_key=experiment_key,
        date_from=date_from,
        date_to=date_to,
    )
    return Response(
        content=csv_content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{experiment_key.replace("/", "_")}-metrics.csv"'
            )
        },
    )
