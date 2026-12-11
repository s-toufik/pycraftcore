import asyncio

import pytest
from opentelemetry import trace

from pycraftcore.application_configuration.enum.connector_type import ConnectorType
from pycraftcore.application_configuration.enum.operation_type import OperationType
from pycraftcore.application_configuration.model import BrokerConnector, TopicOperation
from pycraftcore.authentication.model.no_auth import NoAuth
from pycraftcore.context import request_id_context
from pycraftcore.messaging import Event, ReceivedEvent
from pycraftcore.messaging.exception import MalformedEventException
from pycraftcore.messaging.adapter import JsonEventCodec, KafkaEventConsumer
from tests.messaging.adapter.kafka_fakes import (
    FakeConsumer,
    FakeRecord,
    ProducerFactory,
    RecordingLogger,
)

pytestmark = pytest.mark.asyncio

BROKER = BrokerConnector(
    name="kafka",
    type=ConnectorType.broker,
    auth=NoAuth(),
    engine="kafka",
    servers=["kafka:9092"],
    client_id="shipping",
)
TRACEPARENT = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"


def operation(**overrides) -> TopicOperation:
    values = dict(
        name="orders",
        type=OperationType.topic,
        connector=BROKER,
        topic="orders",
        group="shipping",
        dead_letter_topic="orders.dlq",
        retries=2,
        retry_delay=0.5,
    )
    values.update(overrides)
    return TopicOperation(**values)


def record(offset: int, data: dict | None = None, headers=None) -> FakeRecord:
    event = Event.new("order.created", "orders-api", data or {"offset": offset})
    return FakeRecord(
        topic="orders",
        partition=1,
        offset=offset,
        value=JsonEventCodec().encode(event),
        key=b"o-1",
        headers=headers or [],
    )


class Consuming:
    def __init__(self, records: list[FakeRecord], **overrides) -> None:
        self.consumer = FakeConsumer(records)
        self.producers = ProducerFactory()
        self.logger = RecordingLogger()
        self.sleeps: list[float] = []
        self.subject = KafkaEventConsumer(
            operation(**overrides),
            self.logger,
            consumer_factory=self.consumer,
            producer_factory=self.producers,
            sleep=self._sleep,
        )

    async def _sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)

    async def run(self, handler) -> None:
        running = asyncio.create_task(self.subject.run(handler))
        await asyncio.wait_for(self.consumer.drained(), 5)
        await self.subject.stop()
        await asyncio.wait_for(running, 5)

    def dead_letters(self) -> list[dict]:
        return [sent for producer in self.producers.producers for sent in producer.sent]


async def test_each_event_is_handled_then_its_offset_committed():
    consuming = Consuming([record(10), record(11)])
    handled: list[ReceivedEvent] = []

    async def handler(received: ReceivedEvent) -> None:
        handled.append(received)

    await consuming.run(handler)

    assert [received.event.data["offset"] for received in handled] == [10, 11]
    assert [received.key for received in handled] == ["o-1", "o-1"]
    assert [next(iter(commit.values())) for commit in consuming.consumer.commits] == [11, 12]
    assert consuming.consumer.options["group_id"] == "shipping"
    assert consuming.consumer.options["enable_auto_commit"] is False
    assert consuming.consumer.stopped


async def test_a_failing_handler_is_retried_with_backoff_then_buried():
    consuming = Consuming([record(10)])
    attempts = 0

    async def handler(received: ReceivedEvent) -> None:
        nonlocal attempts
        attempts += 1
        raise RuntimeError("smtp down")

    await consuming.run(handler)

    assert attempts == 3
    assert consuming.sleeps == [0.5, 1.0]
    [buried] = consuming.dead_letters()
    headers = dict(buried["headers"])
    assert buried["topic"] == "orders.dlq"
    assert headers["x-dead-letter-topic"] == b"orders"
    assert headers["x-dead-letter-offset"] == b"10"
    assert b"smtp down" in headers["x-dead-letter-reason"]
    assert len(consuming.consumer.commits) == 1


async def test_an_event_its_handler_rejects_is_buried_without_retries():
    consuming = Consuming([record(12)])
    attempts = 0

    async def handler(received: ReceivedEvent) -> None:
        nonlocal attempts
        attempts += 1
        raise MalformedEventException("no recipients")

    await consuming.run(handler)

    assert attempts == 1
    assert consuming.sleeps == []
    [buried] = consuming.dead_letters()
    assert dict(buried["headers"])["x-dead-letter-reason"] == b"no recipients"


async def test_a_handler_that_recovers_is_not_buried():
    consuming = Consuming([record(10)])
    attempts = 0

    async def handler(received: ReceivedEvent) -> None:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise RuntimeError("blip")

    await consuming.run(handler)

    assert attempts == 2
    assert consuming.dead_letters() == []


async def test_a_malformed_message_is_buried_without_reaching_the_handler():
    consuming = Consuming([FakeRecord(topic="orders", partition=0, offset=3, value=b"{oops")])

    async def handler(received: ReceivedEvent) -> None:
        raise AssertionError("never called")

    await consuming.run(handler)

    [buried] = consuming.dead_letters()
    assert buried["value"] == b"{oops"
    assert len(consuming.consumer.commits) == 1


async def test_without_a_dead_letter_topic_a_failed_event_is_logged_and_skipped():
    consuming = Consuming([record(10)], dead_letter_topic=None, retries=0)

    async def handler(received: ReceivedEvent) -> None:
        raise RuntimeError("nope")

    await consuming.run(handler)

    assert consuming.producers.producers == []
    assert any("dropped" in message for message in consuming.logger.messages("warning"))


async def test_the_handler_runs_in_the_publisher_trace_with_its_request_id(spans):
    consuming = Consuming(
        [record(10, headers=[("traceparent", TRACEPARENT.encode()), ("x-request-id", b"req-9")])]
    )
    seen: list[str | None] = []

    async def handler(received: ReceivedEvent) -> None:
        seen.append(request_id_context.get())

    await consuming.run(handler)

    assert seen == ["req-9"]
    [span] = [span for span in spans.get_finished_spans() if span.name == "orders process"]
    assert span.kind is trace.SpanKind.CONSUMER
    assert format(span.context.trace_id, "032x") == TRACEPARENT.split("-")[1]


async def test_stopping_before_running_consumes_nothing():
    consuming = Consuming([record(10)])
    await consuming.subject.stop()

    async def handler(received: ReceivedEvent) -> None:
        raise AssertionError("never called")

    await consuming.subject.run(handler)

    assert consuming.consumer.commits == []
    assert consuming.consumer.stopped


def test_a_consumer_needs_a_group():
    with pytest.raises(ValueError, match="needs a group"):
        KafkaEventConsumer(operation(group=None), RecordingLogger())
