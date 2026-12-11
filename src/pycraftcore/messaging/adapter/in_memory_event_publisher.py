from collections.abc import Mapping

from pycraftcore.messaging.schema.event import Event
from pycraftcore.messaging.schema.published_event import PublishedEvent


class InMemoryEventPublisher:
    def __init__(self) -> None:
        self.published: list[PublishedEvent] = []

    async def publish(
        self,
        topic: str,
        event: Event,
        key: str | None = None,
        trace_context: Mapping[str, str] | None = None,
    ) -> None:
        self.published.append(
            PublishedEvent(
                topic=topic,
                event=event,
                key=key,
                trace_context=None if trace_context is None else dict(trace_context),
            )
        )

    def events(self, topic: str) -> list[Event]:
        return [published.event for published in self.published if published.topic == topic]
