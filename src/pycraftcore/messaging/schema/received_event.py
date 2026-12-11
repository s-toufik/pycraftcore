from dataclasses import dataclass

from pycraftcore.messaging.schema.event import Event


@dataclass(frozen=True, slots=True)
class ReceivedEvent:
    event: Event
    topic: str
    key: str | None
    partition: int
    offset: int
