from collections.abc import Iterable

from pycraftcore.messaging.port.event_handler import EventHandler
from pycraftcore.messaging.schema.received_event import ReceivedEvent


class InMemoryEventConsumer:
    def __init__(self, events: Iterable[ReceivedEvent] = ()) -> None:
        self._events: list[ReceivedEvent] = list(events)
        self.handled: list[ReceivedEvent] = []
        self.failed: list[tuple[ReceivedEvent, Exception]] = []

    def deliver(self, received: ReceivedEvent) -> None:
        self._events.append(received)

    async def run(self, handler: EventHandler) -> None:
        while self._events:
            received = self._events.pop(0)
            try:
                await handler(received)
            except Exception as error:
                self.failed.append((received, error))
            else:
                self.handled.append(received)

    async def stop(self) -> None:
        self._events.clear()
