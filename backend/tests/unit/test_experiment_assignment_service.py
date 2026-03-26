import pytest
from backend.src.application.experiment_service import ExperimentAssignmentService
from backend.src.domain.analytics import AnalyticsEventType
from backend.src.domain.exceptions import EntityAlreadyExistsError
from backend.src.models.experiment_assignments import ExperimentAssignment

pytestmark = pytest.mark.anyio


class FakeExperimentAssignmentRepository:
    def __init__(self) -> None:
        self.assignments: dict[tuple[str, str], ExperimentAssignment] = {}

    async def get_by_user_and_experiment(
        self,
        *,
        user_id: str,
        experiment_key: str,
    ) -> ExperimentAssignment | None:
        return self.assignments.get((experiment_key, user_id))

    async def create_assignment(
        self,
        assignment: ExperimentAssignment,
    ) -> ExperimentAssignment:
        key = (assignment.experiment_key, assignment.user_id)
        if key in self.assignments:
            raise EntityAlreadyExistsError()
        self.assignments[key] = assignment
        return assignment


class RacingExperimentAssignmentRepository(FakeExperimentAssignmentRepository):
    async def create_assignment(
        self,
        assignment: ExperimentAssignment,
    ) -> ExperimentAssignment:
        key = (assignment.experiment_key, assignment.user_id)
        self.assignments[key] = assignment
        raise EntityAlreadyExistsError()


class RecordingAnalyticsSink:
    def __init__(self) -> None:
        self.events = []

    async def ensure_schema(self) -> None:
        return None

    async def publish(self, event) -> None:
        self.events.append(event)


async def test_experiment_assignment_service_returns_sticky_assignment_and_single_event():
    repository = FakeExperimentAssignmentRepository()
    sink = RecordingAnalyticsSink()
    service = ExperimentAssignmentService(
        repository=repository,
        analytics_sink=sink,
        experiment_key="ranker_v1",
        ml_rollout_percent=50,
        salt="sticky-salt",
    )

    first = await service.get_or_assign("user-1")
    second = await service.get_or_assign("user-1")

    assert first.experiment_key == "ranker_v1"
    assert second.variant == first.variant
    assert len(sink.events) == 1
    assert sink.events[0].event_type == AnalyticsEventType.experiment_assigned
    assert sink.events[0].experiment_key == "ranker_v1"
    assert sink.events[0].user_id == "user-1"
    assert sink.events[0].variant == first.variant


async def test_experiment_assignment_service_recovers_from_duplicate_insert_race():
    repository = RacingExperimentAssignmentRepository()
    sink = RecordingAnalyticsSink()
    service = ExperimentAssignmentService(
        repository=repository,
        analytics_sink=sink,
        experiment_key="ranker_v1",
        ml_rollout_percent=100,
        salt="sticky-salt",
    )

    assignment = await service.get_or_assign("user-race")

    assert assignment.experiment_key == "ranker_v1"
    assert assignment.variant == "ml"
    assert assignment.is_new is False
    assert sink.events == []
