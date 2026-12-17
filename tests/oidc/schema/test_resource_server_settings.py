import pytest

from pycraftcore.oidc import ResourceServerSettings

VALUES = {
    "issuer": "https://sso.example.com/realms/example",
    "jwks_url": "http://sso.internal:8080/realms/example/certs",
    "audience": "example-api",
}


def test_settings_are_read_from_configuration_values() -> None:
    settings = ResourceServerSettings.of(VALUES | {"required_role": " orders:read "})

    assert settings.issuer == VALUES["issuer"]
    assert settings.required_role == "orders:read"
    assert settings.roles_claim == "realm_access.roles"
    assert settings.groups_claim == "groups"


def test_an_empty_role_requires_none() -> None:
    assert ResourceServerSettings.of(VALUES | {"required_role": ""}).required_role is None


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"issuer": "sso.example.com"}, "issuer"),
        ({"jwks_url": ""}, "jwks_url"),
        ({"audience": " "}, "audience"),
    ],
)
def test_invalid_settings_are_refused(override, message) -> None:
    with pytest.raises(ValueError, match=message):
        ResourceServerSettings.of(VALUES | override)
