import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Any


@dataclass(frozen=True, slots=True)
class Event:
    id: str
    type: str
    source: str
    time: datetime
    data: Mapping[str, Any] = field(default_factory=dict)
    subject: str | None = None

    def __post_init__(self) -> None:
        for name in ("id", "type", "source"):
            if not getattr(self, name).strip():
                raise ValueError(f"an event needs a {name}")
        if self.time.tzinfo is None:
            raise ValueError("an event's time needs a timezone")
        object.__setattr__(self, "data", MappingProxyType(dict(self.data)))

    @classmethod
    def new(
        cls,
        type: str,
        source: str,
        data: Mapping[str, Any],
        *,
        subject: str | None = None,
        id: str | None = None,
        time: datetime | None = None,
    ) -> Event:
        return cls(
            id=id or str(uuid.uuid4()),
            type=type,
            source=source,
            time=time or datetime.now(UTC),
            data=data,
            subject=subject,
        )
