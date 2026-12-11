from datetime import timedelta

import pytest

from pycraftcore.work_queue import WorkQueueSettings
from pycraftcore.work_queue.adapter import PostgresWorkQueue
from tests.outbox.recording_repository import RecordingRepository

pytestmark = pytest.mark.asyncio

SETTINGS = WorkQueueSettings("tasker.runs", timedelta(seconds=30))


async def test_a_worker_claims_the_oldest_queued_item_with_a_lease() -> None:
    repository = RecordingRepository({"UPDATE tasker.runs SET status": [{"id": "r-1"}]})

    claimed = await PostgresWorkQueue(repository, SETTINGS).claim("pod-a")

    statement, parameters = repository.statements[0]
    assert claimed == "r-1"
    assert "FOR UPDATE SKIP LOCKED" in statement
    assert "ORDER BY requested_at, id LIMIT 1" in statement
    assert parameters == ("RUNNING", "pod-a", timedelta(seconds=30), "QUEUED")


async def test_nothing_to_claim_gives_none() -> None:
    assert await PostgresWorkQueue(RecordingRepository(), SETTINGS).claim("pod-a") is None


async def test_only_the_holder_renews_its_lease() -> None:
    repository = RecordingRepository({"UPDATE tasker.runs SET lease_until": [{"id": "r-1"}]})
    queue = PostgresWorkQueue(repository, SETTINGS)

    assert await queue.renew("pod-a", "r-1") is True
    assert repository.statements[0][1] == (timedelta(seconds=30), "r-1", "pod-a", "RUNNING")
    assert await PostgresWorkQueue(RecordingRepository(), SETTINGS).renew("pod-a", "r-2") is False


async def test_expired_leases_are_listed_oldest_first() -> None:
    repository = RecordingRepository({"SELECT id FROM tasker.runs": [{"id": "r-1"}, {"id": "r-2"}]})

    expired = await PostgresWorkQueue(repository, SETTINGS).expired(10)

    assert expired == ("r-1", "r-2")
    assert "lease_until < now() ORDER BY lease_until LIMIT %s" in repository.statements[0][0]


async def test_a_worker_needs_a_name() -> None:
    with pytest.raises(ValueError, match="name"):
        await PostgresWorkQueue(RecordingRepository(), SETTINGS).claim(" ")


@pytest.mark.parametrize(
    "overrides",
    [{"table": "runs; drop"}, {"lease": timedelta(0)}, {"queued": "RUNNING"}],
)
def test_wrong_settings_are_refused(overrides: dict) -> None:
    values = {"table": "tasker.runs", **overrides}
    with pytest.raises(ValueError):
        WorkQueueSettings(**values)
