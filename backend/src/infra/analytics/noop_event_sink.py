from backend.src.domain.analytics import AnalyticsEvent
from backend.src.domain.interfaces.analytics_event_sink_interface import (
    AnalyticsEventSinkInterface,
)


class NoopAnalyticsEventSink(AnalyticsEventSinkInterface):
    async def ensure_schema(self) -> None:
        return None

    async def publish(self, event: AnalyticsEvent) -> None:
        return None
