from dataclasses import dataclass
from datetime import datetime

from pycraftcore.outbox.schema.outbox_status import OutboxStatus


@dataclass(frozen=True, slots=True)
class OutboxQuery:
    status: OutboxStatus | None = None
    topic: str | None = None
    event_type: str | None = None
    before: datetime | None = None
    limit: int = 100

    def __post_init__(self) -> None:
        if not 1 <= self.limit <= 1000:
            raise ValueError("an outbox query returns between 1 and 1000 records")
