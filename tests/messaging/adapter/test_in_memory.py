from datetime import UTC, datetime

import pytest

from pycraftcore.messaging import Event, EventConsumer, EventPublisher, ReceivedEvent
from pycraftcore.messaging.adapter import InMemoryEventConsumer, InMemoryEventPublisher

pytestmark = pytest.mark.asyncio

EVENT = Event(id="e-1", type="order.created", source="orders-api", time=datetime.now(UTC), data={})


async def test_the_in_memory_publisher_keeps_what_it_published():
    publisher = InMemoryEventPublisher()

    await publisher.publish("orders", EVENT, "o-1", {"traceparent": "x"})

    assert isinstance(publisher, EventPublisher)
    assert publisher.events("orders") == [EVENT]
    assert publisher.published[0].key == "o-1"
    assert publisher.published[0].trace_context == {"traceparent": "x"}


async def test_the_in_memory_consumer_hands_over_each_event_and_keeps_failures():
    good = ReceivedEvent(EVENT, "orders", "o-1", 0, 1)
    bad = ReceivedEvent(EVENT, "orders", "o-2", 0, 2)
    consumer = InMemoryEventConsumer([good, bad])

    async def handler(received: ReceivedEvent) -> None:
        if received.key == "o-2":
            raise RuntimeError("no")

    await consumer.run(handler)

    assert isinstance(consumer, EventConsumer)
    assert consumer.handled == [good]
    assert [received for received, _ in consumer.failed] == [bad]
