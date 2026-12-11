import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime

import pytest

from pycraftcore.messaging import Event
from pycraftcore.messaging.adapter import InMemoryEventPublisher
from pycraftcore.outbox import OutboxRecord, OutboxStatus, RelaySettings
from pycraftcore.outbox.service import OutboxRelay
from tests.messaging.adapter.kafka_fakes import RecordingLogger

pytestmark = pytest.mark.asyncio


def record(event_id: str, attempts: int = 0) -> OutboxRecord:
    return OutboxRecord(
        topic="orders",
        event=Event.new("order.created", "orders-api", {}, id=event_id),
        key=event_id,
        status=OutboxStatus.PENDING,
        attempts=attempts,
        created_at=datetime.now(UTC),
        trace_context={"traceparent": f"tp-{event_id}"},
    )


@dataclass
class FakeBatch:
    records: tuple[OutboxRecord, ...]
    published_ids: list[str] = field(default_factory=list)
    failures: list[tuple[str, bool]] = field(default_factory=list)

    async def published(self, record: OutboxRecord) -> None:
        self.published_ids.append(record.id)

    async def failed(self, record: OutboxRecord, error: str, give_up: bool) -> None:
        self.failures.append((record.id, give_up))


class FakeStore:
    def __init__(self, *batches: tuple[OutboxRecord, ...]) -> None:
        self._batches = list(batches)
        self.claimed: list[FakeBatch] = []

    @asynccontextmanager
    async def claim(self, limit: int) -> AsyncGenerator[FakeBatch]:
        batch = FakeBatch(self._batches.pop(0) if self._batches else ())
        self.claimed.append(batch)
        yield batch


class FailingPublisher(InMemoryEventPublisher):
    def __init__(self, failing: set[str]) -> None:
        super().__init__()
        self._failing = failing

    async def publish(self, topic, event, key=None, trace_context=None) -> None:
        if event.id in self._failing:
            raise ConnectionError("broker down")
        await super().publish(topic, event, key, trace_context)


async def test_pending_events_are_published_with_their_saved_trace_and_marked():
    store = FakeStore((record("e-1"), record("e-2")))
    publisher = InMemoryEventPublisher()

    outcome = await OutboxRelay(store, publisher, RecordingLogger()).run_once()

    assert (outcome.published, outcome.failed) == (2, False)
    assert [published.key for published in publisher.published] == ["e-1", "e-2"]
    assert publisher.published[0].trace_context == {"traceparent": "tp-e-1"}
    assert store.claimed[0].published_ids == ["e-1", "e-2"]


async def test_a_failure_stops_the_batch_so_order_is_kept():
    store = FakeStore((record("e-1"), record("e-2"), record("e-3")))
    publisher = FailingPublisher({"e-2"})

    outcome = await OutboxRelay(store, publisher, RecordingLogger()).run_once()

    assert (outcome.published, outcome.failed) == (1, True)
    assert store.claimed[0].published_ids == ["e-1"]
    assert store.claimed[0].failures == [("e-2", False)]


async def test_the_last_allowed_attempt_gives_up():
    store = FakeStore((record("e-1", attempts=2),))
    logger = RecordingLogger()

    await OutboxRelay(
        store, FailingPublisher({"e-1"}), logger, RelaySettings(max_attempts=3)
    ).run_once()

    assert store.claimed[0].failures == [("e-1", True)]
    assert any("gave up" in message for message in logger.messages("warning"))


async def test_the_relay_runs_until_stopped():
    store = FakeStore((record("e-1"),))
    publisher = InMemoryEventPublisher()
    relay = OutboxRelay(store, publisher, RecordingLogger(), RelaySettings(interval=0.01))

    running = asyncio.create_task(relay.run())
    while not publisher.published:
        await asyncio.sleep(0.01)
    await relay.stop()
    await asyncio.wait_for(running, 1)

    assert len(store.claimed) >= 2


@pytest.mark.parametrize(
    "settings",
    [dict(batch_size=0), dict(interval=0), dict(max_attempts=0)],
)
def test_relay_settings_must_make_sense(settings):
    with pytest.raises(ValueError):
        RelaySettings(**settings)
