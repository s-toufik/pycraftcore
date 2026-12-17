import pytest

from pycraftcore.application_configuration.enum.connector_type import ConnectorType
from pycraftcore.application_configuration.model import BrokerConnector
from pycraftcore.authentication.model.basic_auth import BasicAuth
from pycraftcore.authentication.model.no_auth import NoAuth
from pycraftcore.authentication.model.token_auth import TokenAuth
from pycraftcore.messaging.adapter import kafka_client_options


def broker(auth, sasl_mechanism="PLAIN") -> BrokerConnector:
    return BrokerConnector(
        name="kafka",
        type=ConnectorType.broker,
        auth=auth,
        engine="kafka",
        servers=["kafka:9092", "kafka-2:9092"],
        client_id="orders-api",
        timeout=7,
        sasl_mechanism=sasl_mechanism,
    )


def test_without_auth_kafka_is_reached_in_plaintext():
    assert kafka_client_options(broker(NoAuth())) == {
        "bootstrap_servers": ["kafka:9092", "kafka-2:9092"],
        "client_id": "orders-api",
        "request_timeout_ms": 7000,
    }


def test_basic_auth_signs_in_with_sasl_plain():
    options = kafka_client_options(broker(BasicAuth(username="orders", password="<password>")))

    assert options["security_protocol"] == "SASL_PLAINTEXT"
    assert options["sasl_mechanism"] == "PLAIN"
    assert (options["sasl_plain_username"], options["sasl_plain_password"]) == (
        "orders",
        "<password>",
    )


def test_basic_auth_signs_in_with_the_mechanism_the_broker_names():
    options = kafka_client_options(
        broker(BasicAuth(username="orders", password="<password>"), "SCRAM-SHA-512")
    )

    assert options["security_protocol"] == "SASL_PLAINTEXT"
    assert options["sasl_mechanism"] == "SCRAM-SHA-512"


def test_a_token_is_refused():
    with pytest.raises(ValueError, match="no auth or basic auth"):
        kafka_client_options(broker(TokenAuth(key_name="token", key_value="<token>")))
