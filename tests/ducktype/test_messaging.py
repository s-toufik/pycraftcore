from unittest.mock import MagicMock

from pycraftcore.messaging.adapter import (
    InMemoryEventConsumer,
    InMemoryEventPublisher,
    KafkaEventConsumer,
    KafkaEventPublisher,
)
from pycraftcore.messaging.port import EventConsumer, EventPublisher


def test_kafka_event_publisher_satisfies_event_publisher():
    publisher: EventPublisher = KafkaEventPublisher(MagicMock(), MagicMock())

    assert isinstance(publisher, EventPublisher)


def test_in_memory_event_publisher_satisfies_event_publisher():
    publisher: EventPublisher = InMemoryEventPublisher()

    assert isinstance(publisher, EventPublisher)


def test_kafka_event_consumer_satisfies_event_consumer():
    consumer: EventConsumer = KafkaEventConsumer(MagicMock(), MagicMock())

    assert isinstance(consumer, EventConsumer)


def test_in_memory_event_consumer_satisfies_event_consumer():
    consumer: EventConsumer = InMemoryEventConsumer()

    assert isinstance(consumer, EventConsumer)
