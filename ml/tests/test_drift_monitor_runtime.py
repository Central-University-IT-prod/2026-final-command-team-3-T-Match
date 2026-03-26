from pathlib import Path

from src.contracts import (
    InteractionUpdateRequest,
    RecommendationMatch,
    RecommendationResponse,
    TransactionProcessRequest,
)
from src.drift_monitor import ServiceDriftMonitor


def test_service_drift_monitor_builds_runtime_snapshots_and_flushes(
    tmp_path: Path,
) -> None:
    monitor = ServiceDriftMonitor(
        model_version="model-v1",
        snapshot_dir=str(tmp_path),
    )
    monitor.record_transaction(
        TransactionProcessRequest(
            user_id="user-1",
            mcc=[5411, 5814],
            cat=[2, 3],
            raw_merchants=["Surf Coffee", ""],
            hour=[10, 18],
            dow=[1, 5],
            month=[1, 1],
        )
    )
    monitor.record_recommendation_result(
        ok=True,
        response=RecommendationResponse(
            matches=[RecommendationMatch(user_id="user-2", sim=0.81)],
        ),
    )
    monitor.record_interaction(
        InteractionUpdateRequest(
            event_id="evt-1",
            user_id="user-1",
            target_id="user-2",
            action="like",
        ),
        applied=True,
    )

    input_snapshot = monitor.build_input_snapshot()
    quality_snapshot = monitor.build_quality_snapshot()

    assert input_snapshot["profile_type"] == "input_drift_profile"
    assert input_snapshot["model_version"] == "model-v1"
    assert input_snapshot["stats"]["request_count"] == 1
    assert input_snapshot["distributions"]["mcc"]["5411"] == 1
    assert quality_snapshot["profile_type"] == "quality_drift_snapshot"
    assert quality_snapshot["metrics"]["ok_rate"] == 1.0
    assert quality_snapshot["metrics"]["like_rate"] == 1.0

    input_path, quality_path = monitor.flush()

    assert input_path.exists()
    assert quality_path.exists()
    assert monitor.build_quality_snapshot()["metrics"]["recommendation_requests"] == 0
