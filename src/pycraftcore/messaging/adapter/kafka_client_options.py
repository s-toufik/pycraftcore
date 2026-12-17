from typing import Any

from pycraftcore.application_configuration.model import BrokerConnector
from pycraftcore.authentication import BasicAuth, NoAuth


def kafka_client_options(connector: BrokerConnector) -> dict[str, Any]:
    options: dict[str, Any] = {
        "bootstrap_servers": list(connector.servers),
        "client_id": connector.client_id,
        "request_timeout_ms": connector.timeout * 1000,
    }
    match connector.auth:
        case NoAuth():
            return options
        case BasicAuth(username=username, password=password):
            return options | {
                "security_protocol": "SASL_PLAINTEXT",
                "sasl_mechanism": connector.sasl_mechanism,
                "sasl_plain_username": username,
                "sasl_plain_password": password,
            }
        case _:
            raise ValueError(
                f"broker connector {connector.name!r}: Kafka takes no auth or basic auth"
            )
