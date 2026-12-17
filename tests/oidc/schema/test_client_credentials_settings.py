import pytest

from pycraftcore.oidc import ClientCredentialsSettings

VALUES = {
    "token_url": "http://sso.internal:8080/realms/example/token",
    "client_id": "orders-api",
    "client_secret": "<password>",
}


def test_settings_are_read_from_configuration_values() -> None:
    settings = ClientCredentialsSettings.of(VALUES)

    assert settings.client_id == "orders-api"
    assert "<password>" not in repr(settings)


@pytest.mark.parametrize(
    "override", [{"token_url": "sso.internal/token"}, {"client_id": ""}, {"client_secret": " "}]
)
def test_invalid_settings_are_refused(override) -> None:
    with pytest.raises(ValueError):
        ClientCredentialsSettings.of(VALUES | override)
