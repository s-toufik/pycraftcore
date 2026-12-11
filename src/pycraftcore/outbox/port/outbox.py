from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, runtime_checkable

from pycraftcore.messaging.schema.event import Event
from pycraftcore.outbox.schema.outbox_query import OutboxQuery
from pycraftcore.outbox.schema.outbox_record import OutboxRecord
from pycraftcore.repository.port import AsyncRepository


@runtime_checkable
class OutboxWriter(Protocol):
    async def append(
        self, transaction: AsyncRepository, topic: str, event: Event, key: str | None = None
    ) -> None: ...


@runtime_checkable
class OutboxBatch(Protocol):
    @property
    def records(self) -> tuple[OutboxRecord, ...]: ...

    async def published(self, record: OutboxRecord) -> None: ...

    async def failed(self, record: OutboxRecord, error: str, give_up: bool) -> None: ...


@runtime_checkable
class OutboxStore(Protocol):
    def claim(self, limit: int) -> AbstractAsyncContextManager[OutboxBatch]: ...

    async def find(self, query: OutboxQuery) -> list[OutboxRecord]: ...

    async def get(self, event_id: str) -> OutboxRecord | None: ...

    async def purge(self, published_before: datetime) -> int: ...
