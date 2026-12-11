import json

import pytest
from opentelemetry import trace

from pycraftcore.application_configuration.enum.connector_type import ConnectorType
from pycraftcore.application_configuration.model import BrokerConnector
from pycraftcore.authentication.model.no_auth import NoAuth
from pycraftcore.context import request_id_context
from pycraftcore.messaging import Event
from pycraftcore.messaging.adapter import KafkaEventPublisher
from tests.messaging.adapter.kafka_fakes import ProducerFactory, RecordingLogger

pytestmark = pytest.mark.asyncio

BROKER = BrokerConnector(
    name="kafka",
    type=ConnectorType.broker,
    auth=NoAuth(),
    engine="kafka",
    servers=["kafka:9092"],
    client_id="orders-api",
)
TRACEPARENT = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"


async def started() -> tuple[KafkaEventPublisher, ProducerFactory]:
    factory = ProducerFactory()
    publisher = KafkaEventPublisher(BROKER, RecordingLogger(), producer_factory=factory)
    await publisher.start()
    return publisher, factory


async def test_the_producer_waits_for_every_replica_and_never_duplicates():
    _, factory = await started()

    [producer] = factory.producers
    assert producer.started
    assert producer.options["acks"] == "all"
    assert producer.options["enable_idempotence"] is True
    assert producer.options["bootstrap_servers"] == ["kafka:9092"]


async def test_an_event_is_sent_as_json_under_its_key_with_the_request_id():
    publisher, factory = await started()
    token = request_id_context.set("req-1")
    try:
        await publisher.publish("orders", Event.new("order.created", "orders-api", {"n": 1}), "o-1")
    finally:
        request_id_context.reset(token)

    [sent] = factory.producers[0].sent
    headers = dict(sent["headers"])
    assert sent["topic"] == "orders"
    assert sent["key"] == b"o-1"
    assert json.loads(sent["value"])["data"] == {"n": 1}
    assert headers["content-type"] == b"application/cloudevents+json"
    assert headers["x-request-id"] == b"req-1"


async def test_a_saved_trace_context_becomes_the_parent_of_the_publish(spans):
    publisher, factory = await started()

    await publisher.publish(
        "orders",
        Event.new("order.created", "orders-api", {}),
        trace_context={"traceparent": TRACEPARENT},
    )

    [span] = [span for span in spans.get_finished_spans() if span.name == "orders publish"]
    assert span.kind is trace.SpanKind.PRODUCER
    assert format(span.context.trace_id, "032x") == TRACEPARENT.split("-")[1]
    headers = dict(factory.producers[0].sent[0]["headers"])
    assert TRACEPARENT.split("-")[1] in headers["traceparent"].decode()


async def test_publishing_before_start_is_refused():
    publisher = KafkaEventPublisher(BROKER, RecordingLogger(), producer_factory=ProducerFactory())

    with pytest.raises(RuntimeError, match="not started"):
        await publisher.publish("orders", Event.new("order.created", "orders-api", {}))


async def test_closing_stops_the_producer_once():
    publisher, factory = await started()

    await publisher.close()
    await publisher.close()

    assert factory.producers[0].stopped
