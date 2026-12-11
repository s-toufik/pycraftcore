import pytest

from pycraftcore.application_configuration.enum.connector_type import ConnectorType
from pycraftcore.application_configuration.model import ChatConnector, ConnectorRegistry
from pycraftcore.authentication import TokenAuth


def chat_connector(**overrides) -> ChatConnector:
    values = {
        "name": "slack",
        "type": ConnectorType.chat,
        "auth": TokenAuth("Authorization", "Bearer <token>"),
        "engine": "slack",
    }
    values.update(overrides)
    return ChatConnector(**values)


def test_a_chat_connector_defaults_to_the_slack_api() -> None:
    connector = chat_connector()

    assert (connector.base_url, connector.timeout) == ("https://slack.com/api", 10)


def test_the_registry_hands_out_chat_connectors_by_name() -> None:
    registry = ConnectorRegistry({ConnectorType.chat: {"slack": chat_connector()}})

    assert registry.chat("slack").engine == "slack"


@pytest.mark.parametrize(
    ("overrides", "message"),
    [({"base_url": "slack.com"}, "http"), ({"timeout": 0}, "timeout must be greater than 0")],
)
def test_an_incomplete_chat_connector_is_refused(overrides, message) -> None:
    with pytest.raises(ValueError, match=message):
        chat_connector(**overrides)
