import json
from datetime import UTC, datetime

import pytest

from pycraftcore.messaging import Event
from pycraftcore.outbox import OutboxQuery, OutboxStatus
from pycraftcore.outbox.adapter import PostgresOutbox
from tests.outbox.recording_repository import RecordingRepository

pytestmark = pytest.mark.asyncio

CREATED = datetime(2026, 12, 8, 7, 0, tzinfo=UTC)
EVENT = Event(
    id="e-1",
    type="order.created",
    source="orders-api",
    time=CREATED,
    data={"order_id": "o-1"},
)


def row(**overrides) -> dict:
    values = dict(
        id="e-1",
        topic="orders",
        key="o-1",
        event={
            "specversion": "1.0",
            "id": "e-1",
            "type": "order.created",
            "source": "orders-api",
            "time": CREATED.isoformat(),
            "data": {"order_id": "o-1"},
        },
        status="PENDING",
        attempts=0,
        last_error=None,
        trace_context={"traceparent": "00-abc-def-01"},
        created_at=CREATED,
        published_at=None,
    )
    values.update(overrides)
    return values


async def test_an_event_is_appended_inside_the_callers_transaction():
    repository = RecordingRepository()
    transaction = RecordingRepository()

    await PostgresOutbox(repository, "orders.outbox").append(transaction, "orders", EVENT, "o-1")

    assert repository.statements == []
    [(statement, parameters)] = transaction.statements
    assert statement.startswith("INSERT INTO orders.outbox")
    assert parameters[:3] == ("e-1", "orders", "o-1")
    assert json.loads(parameters[3])["type"] == "order.created"
    assert isinstance(json.loads(parameters[4]), dict)


async def test_claiming_locks_pending_events_that_no_one_else_holds():
    repository = RecordingRepository({"SELECT": [row()]})

    async with PostgresOutbox(repository, "orders.outbox").claim(50) as batch:
        [record] = batch.records
        await batch.published(record)

    select, update = repository.statements
    assert "FOR UPDATE SKIP LOCKED" in select[0]
    assert select[1] == ("PENDING", 50)
    assert record.event.data == {"order_id": "o-1"}
    assert record.trace_context == {"traceparent": "00-abc-def-01"}
    assert update[0].startswith("UPDATE orders.outbox SET status = %s, attempts = attempts + 1")
    assert update[1] == ("PUBLISHED", "e-1")
    assert repository.transactions == 1


@pytest.mark.parametrize(("give_up", "status"), [(False, "PENDING"), (True, "FAILED")])
async def test_a_failed_publish_is_counted_and_failed_for_good_when_given_up(give_up, status):
    repository = RecordingRepository({"SELECT": [row()]})

    async with PostgresOutbox(repository, "orders.outbox").claim(10) as batch:
        await batch.failed(batch.records[0], "broker down", give_up)

    assert repository.statements[1][1] == (status, "broker down", "e-1")


async def test_finding_filters_by_status_topic_type_and_age():
    repository = RecordingRepository({"SELECT": [row(status="FAILED", attempts=10)]})

    [record] = await PostgresOutbox(repository, "orders.outbox").find(
        OutboxQuery(
            status=OutboxStatus.FAILED,
            topic="orders",
            event_type="order.created",
            before=CREATED,
            limit=20,
        )
    )

    statement, parameters = repository.statements[0]
    assert "WHERE status = %s AND topic = %s AND event ->> 'type' = %s AND created_at < %s" in (
        statement
    )
    assert parameters == ("FAILED", "orders", "order.created", CREATED, 20)
    assert (record.status, record.attempts) == (OutboxStatus.FAILED, 10)


async def test_purging_deletes_published_events_only():
    repository = RecordingRepository({"DELETE": [{"id": "e-1"}, {"id": "e-2"}]})

    removed = await PostgresOutbox(repository, "orders.outbox").purge(CREATED)

    assert removed == 2
    assert repository.statements[0][1] == ("PUBLISHED", CREATED)


async def test_getting_an_unknown_event_gives_nothing():
    assert await PostgresOutbox(RecordingRepository(), "orders.outbox").get("e-9") is None


def test_only_plain_table_names_are_accepted():
    with pytest.raises(ValueError, match="not a table name"):
        PostgresOutbox(RecordingRepository(), "orders; DROP TABLE users")


def test_a_query_returns_a_bounded_number_of_records():
    with pytest.raises(ValueError):
        OutboxQuery(limit=0)
