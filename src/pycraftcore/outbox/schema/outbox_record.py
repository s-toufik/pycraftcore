from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

from pycraftcore.messaging.schema.event import Event
from pycraftcore.outbox.schema.outbox_status import OutboxStatus


@dataclass(frozen=True, slots=True)
class OutboxRecord:
    topic: str
    event: Event
    key: str | None
    status: OutboxStatus
    attempts: int
    created_at: datetime
    last_error: str | None = None
    published_at: datetime | None = None
    trace_context: Mapping[str, str] = field(default_factory=dict)

    @property
    def id(self) -> str:
        return self.event.id
