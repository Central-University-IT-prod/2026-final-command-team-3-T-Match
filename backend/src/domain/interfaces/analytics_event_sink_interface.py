from abc import abstractmethod
from typing import Protocol

from backend.src.domain.analytics import AnalyticsEvent


class AnalyticsEventSinkInterface(Protocol):
    @abstractmethod
    async def ensure_schema(self) -> None: ...

    @abstractmethod
    async def publish(self, event: AnalyticsEvent) -> None: ...
