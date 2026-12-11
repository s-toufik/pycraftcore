from collections.abc import Mapping
from typing import Protocol, runtime_checkable

from pycraftcore.messaging.schema.event import Event


@runtime_checkable
class EventPublisher(Protocol):
    async def publish(
        self,
        topic: str,
        event: Event,
        key: str | None = None,
        trace_context: Mapping[str, str] | None = None,
    ) -> None: ...
