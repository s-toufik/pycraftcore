from typing import Protocol, runtime_checkable

from pycraftcore.messaging.schema.received_event import ReceivedEvent


@runtime_checkable
class EventHandler(Protocol):
    async def __call__(self, received: ReceivedEvent) -> None: ...
