from typing import Protocol, runtime_checkable

from pycraftcore.messaging.port.event_handler import EventHandler


@runtime_checkable
class EventConsumer(Protocol):
    async def run(self, handler: EventHandler) -> None: ...

    async def stop(self) -> None: ...
