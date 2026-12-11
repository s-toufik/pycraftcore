import json
import re
from collections.abc import AsyncGenerator, Mapping
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from pycraftcore.messaging.adapter.json_event_codec import JsonEventCodec
from pycraftcore.messaging.adapter.trace_context import current_trace_context
from pycraftcore.messaging.schema.event import Event
from pycraftcore.outbox.constant.outbox_table import (
    MAX_ERROR_LENGTH,
    OUTBOX_COLUMNS,
    TABLE_NAME_PATTERN,
)
from pycraftcore.outbox.schema.outbox_query import OutboxQuery
from pycraftcore.outbox.schema.outbox_record import OutboxRecord
from pycraftcore.outbox.schema.outbox_status import OutboxStatus
from pycraftcore.repository.port import AsyncRepository, AsyncTransactionalRepository


class PostgresOutbox:
    def __init__(
        self,
        repository: AsyncTransactionalRepository,
        table: str,
        codec: JsonEventCodec | None = None,
    ) -> None:
        if not re.fullmatch(TABLE_NAME_PATTERN, table):
            raise ValueError(f"not a table name: {table!r}")
        self._repository = repository
        self._table = table
        self._codec = codec or JsonEventCodec()

    async def append(
        self, transaction: AsyncRepository, topic: str, event: Event, key: str | None = None
    ) -> None:
        await transaction.execute(
            f"INSERT INTO {self._table} (id, topic, key, event, trace_context) "
            "VALUES (%s, %s, %s, %s::jsonb, %s::jsonb)",
            (
                event.id,
                topic,
                key,
                json.dumps(self._codec.to_dict(event)),
                json.dumps(current_trace_context()),
            ),
        )

    @asynccontextmanager
    async def claim(self, limit: int) -> AsyncGenerator[PostgresOutboxBatch]:
        async with self._repository.transaction() as transaction:
            rows = await transaction.execute(
                f"SELECT {OUTBOX_COLUMNS} FROM {self._table} WHERE status = %s "
                "ORDER BY created_at, id LIMIT %s FOR UPDATE SKIP LOCKED",
                (OutboxStatus.PENDING.value, limit),
            )
            yield PostgresOutboxBatch(
                transaction, self._table, tuple(self._record(row) for row in rows)
            )

    async def find(self, query: OutboxQuery) -> list[OutboxRecord]:
        conditions: list[str] = []
        parameters: list[Any] = []
        if query.status is not None:
            conditions.append("status = %s")
            parameters.append(query.status.value)
        if query.topic is not None:
            conditions.append("topic = %s")
            parameters.append(query.topic)
        if query.event_type is not None:
            conditions.append("event ->> 'type' = %s")
            parameters.append(query.event_type)
        if query.before is not None:
            conditions.append("created_at < %s")
            parameters.append(query.before)
        where = f"WHERE {' AND '.join(conditions)} " if conditions else ""
        rows = await self._repository.execute(
            f"SELECT {OUTBOX_COLUMNS} FROM {self._table} {where}"
            "ORDER BY created_at DESC, id DESC LIMIT %s",
            (*parameters, query.limit),
        )
        return [self._record(row) for row in rows]

    async def get(self, event_id: str) -> OutboxRecord | None:
        rows = await self._repository.execute(
            f"SELECT {OUTBOX_COLUMNS} FROM {self._table} WHERE id = %s", (event_id,)
        )
        return self._record(rows[0]) if rows else None

    async def purge(self, published_before: datetime) -> int:
        rows = await self._repository.execute(
            f"DELETE FROM {self._table} WHERE status = %s AND published_at < %s RETURNING id",
            (OutboxStatus.PUBLISHED.value, published_before),
        )
        return len(rows)

    def _record(self, row: Mapping[str, Any]) -> OutboxRecord:
        return OutboxRecord(
            topic=row["topic"],
            event=self._codec.from_dict(_document(row["event"])),
            key=row["key"],
            status=OutboxStatus(row["status"]),
            attempts=row["attempts"],
            created_at=row["created_at"],
            last_error=row["last_error"],
            published_at=row["published_at"],
            trace_context=dict(_document(row["trace_context"] or {})),
        )


class PostgresOutboxBatch:
    def __init__(
        self, transaction: AsyncRepository, table: str, records: tuple[OutboxRecord, ...]
    ) -> None:
        self._transaction = transaction
        self._table = table
        self._records = records

    @property
    def records(self) -> tuple[OutboxRecord, ...]:
        return self._records

    async def published(self, record: OutboxRecord) -> None:
        await self._transaction.execute(
            f"UPDATE {self._table} SET status = %s, attempts = attempts + 1, "
            "last_error = NULL, published_at = now() WHERE id = %s",
            (OutboxStatus.PUBLISHED.value, record.id),
        )

    async def failed(self, record: OutboxRecord, error: str, give_up: bool) -> None:
        status = OutboxStatus.FAILED if give_up else OutboxStatus.PENDING
        await self._transaction.execute(
            f"UPDATE {self._table} SET status = %s, attempts = attempts + 1, last_error = %s "
            "WHERE id = %s",
            (status.value, error[:MAX_ERROR_LENGTH], record.id),
        )


def _document(value: Any) -> Mapping[str, Any]:
    if isinstance(value, str | bytes):
        return json.loads(value)
    return value
