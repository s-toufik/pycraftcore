import pytest

from pycraftcore.application_configuration.enum.connector_type import ConnectorType
from pycraftcore.application_configuration.model import MailConnector
from pycraftcore.authentication.model.no_auth import NoAuth


def mail_connector(**overrides) -> MailConnector:
    values = {
        "name": "mail",
        "type": ConnectorType.mail,
        "auth": NoAuth(),
        "engine": "smtp",
        "host": " smtp.example.com ",
        "port": 587,
        "sender": "orders-api@example.com",
    }
    values.update(overrides)
    return MailConnector(**values)


def test_a_mail_connector_defaults_to_starttls() -> None:
    connector = mail_connector()

    assert (connector.host, connector.security, connector.timeout) == (
        "smtp.example.com",
        "starttls",
        30,
    )


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"host": " "}, "needs a host"),
        ({"port": 0}, "port must be between"),
        ({"sender": "orders-api"}, "needs a sender address"),
        ({"timeout": 0}, "timeout must be greater than 0"),
    ],
)
def test_an_incomplete_mail_connector_is_refused(overrides, message) -> None:
    with pytest.raises(ValueError, match=message):
        mail_connector(**overrides)
