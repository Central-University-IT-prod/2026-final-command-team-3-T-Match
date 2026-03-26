from backend.src.domain.interfaces.repositories.experiment_assignment_repository_interface import (
    ExperimentAssignmentRepositoryInterface,
)
from backend.src.infra.database.repositories.base_repository import BaseRepository
from backend.src.models.experiment_assignments import ExperimentAssignment
from sqlalchemy import select


class ExperimentAssignmentRepository(BaseRepository, ExperimentAssignmentRepositoryInterface):
    async def get_by_user_and_experiment(
        self,
        *,
        user_id: str,
        experiment_key: str,
    ) -> ExperimentAssignment | None:
        stmt = select(ExperimentAssignment).where(
            ExperimentAssignment.user_id == user_id,
            ExperimentAssignment.experiment_key == experiment_key,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def create_assignment(
        self,
        assignment: ExperimentAssignment,
    ) -> ExperimentAssignment:
        return await self.create(assignment)
