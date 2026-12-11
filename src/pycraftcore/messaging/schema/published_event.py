from collections.abc import Mapping
from dataclasses import dataclass

from pycraftcore.messaging.schema.event import Event


@dataclass(frozen=True, slots=True)
class PublishedEvent:
    topic: str
    event: Event
    key: str | None
    trace_context: Mapping[str, str] | None
