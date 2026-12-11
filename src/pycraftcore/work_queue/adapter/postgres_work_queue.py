from pycraftcore.repository.port import AsyncRepository
from pycraftcore.work_queue.configuration.work_queue_settings import WorkQueueSettings


class PostgresWorkQueue:
    def __init__(self, repository: AsyncRepository, settings: WorkQueueSettings) -> None:
        self._repository = repository
        self._settings = settings

    async def claim(self, worker: str) -> str | None:
        table = self._settings.table
        rows = await self._repository.execute(
            f"UPDATE {table} SET status = %s, worker = %s, lease_until = now() + %s, "
            "started_at = coalesce(started_at, now()) "
            f"WHERE id = (SELECT id FROM {table} WHERE status = %s "
            "ORDER BY requested_at, id LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING id",
            (self._settings.running, _named(worker), self._settings.lease, self._settings.queued),
        )
        return str(rows[0]["id"]) if rows else None

    async def renew(self, worker: str, item_id: str) -> bool:
        rows = await self._repository.execute(
            f"UPDATE {self._settings.table} SET lease_until = now() + %s "
            "WHERE id = %s AND worker = %s AND status = %s RETURNING id",
            (self._settings.lease, item_id, _named(worker), self._settings.running),
        )
        return bool(rows)

    async def expired(self, limit: int) -> tuple[str, ...]:
        if limit < 1:
            raise ValueError("limit must be 1 or more")
        rows = await self._repository.execute(
            f"SELECT id FROM {self._settings.table} WHERE status = %s AND lease_until < now() "
            "ORDER BY lease_until LIMIT %s",
            (self._settings.running, limit),
        )
        return tuple(str(row["id"]) for row in rows)


def _named(worker: str) -> str:
    if not worker.strip():
        raise ValueError("A worker needs a name")
    return worker
