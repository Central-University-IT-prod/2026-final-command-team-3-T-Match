from abc import abstractmethod
from typing import Protocol

from backend.src.models.experiment_assignments import ExperimentAssignment


class ExperimentAssignmentRepositoryInterface(Protocol):
    @abstractmethod
    async def get_by_user_and_experiment(
        self,
        *,
        user_id: str,
        experiment_key: str,
    ) -> ExperimentAssignment | None: ...

    @abstractmethod
    async def create_assignment(
        self,
        assignment: ExperimentAssignment,
    ) -> ExperimentAssignment: ...
