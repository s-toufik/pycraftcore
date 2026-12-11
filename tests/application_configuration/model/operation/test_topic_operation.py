import pytest

from pycraftcore.application_configuration.enum.connector_type import ConnectorType
from pycraftcore.application_configuration.enum.operation_type import OperationType
from pycraftcore.application_configuration.model import (
    BrokerConnector,
    ConnectorRegistry,
    OperationRegistry,
    TopicOperation,
)
from pycraftcore.authentication.model.no_auth import NoAuth


def broker(**overrides) -> BrokerConnector:
    values = dict(
        name="kafka",
        type=ConnectorType.broker,
        auth=NoAuth(),
        engine="kafka",
        servers=["kafka:9092"],
        client_id="orders-api",
    )
    values.update(overrides)
    return BrokerConnector(**values)


def topic(**overrides) -> TopicOperation:
    values = dict(
        name="orders",
        type=OperationType.topic,
        connector=broker(),
        topic="orders",
        group="orders-api",
    )
    values.update(overrides)
    return TopicOperation(**values)


def test_a_broker_keeps_only_the_servers_it_was_given():
    assert broker(servers=["kafka:9092", " ", "kafka-2:9092 "]).servers == [
        "kafka:9092",
        "kafka-2:9092",
    ]


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"servers": [" "]}, "at least one server"),
        ({"client_id": " "}, "client_id"),
        ({"timeout": 0}, "timeout"),
    ],
)
def test_a_broker_refuses_what_cannot_reach_kafka(overrides, message):
    with pytest.raises(ValueError, match=message):
        broker(**overrides)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"topic": " "}, "needs a topic"),
        ({"group": " "}, "group"),
        ({"dead_letter_topic": "orders"}, "own topic"),
        ({"max_poll_interval": 0}, "max_poll_interval"),
        ({"retries": -1}, "retries"),
        ({"retry_delay": 0}, "retry_delay"),
    ],
)
def test_a_topic_operation_refuses_settings_that_cannot_work(overrides, message):
    with pytest.raises(ValueError, match=message):
        topic(**overrides)


def test_consuming_needs_a_group():
    with pytest.raises(ValueError, match="needs a group"):
        topic(group=None).consumer_group()


def test_the_registries_give_brokers_and_topics_by_name():
    connectors = ConnectorRegistry({ConnectorType.broker: {"kafka": broker()}})
    operations = OperationRegistry({"orders": topic()})

    assert connectors.broker("kafka").client_id == "orders-api"
    assert operations.topic("orders").consumer_group() == "orders-api"
    with pytest.raises(KeyError, match="no broker connector"):
        connectors.broker("missing")
