from abc import abstractmethod
from typing import Protocol

from backend.src.models.match_experiment_contexts import MatchExperimentContext


class MatchExperimentContextRepositoryInterface(Protocol):
    @abstractmethod
    async def get_by_match_id(
        self,
        match_id: str,
    ) -> MatchExperimentContext | None: ...

    @abstractmethod
    async def save_context(
        self,
        context: MatchExperimentContext,
    ) -> MatchExperimentContext: ...
