from datetime import timedelta

import httpx
import pytest

from pycraftcore.jwt import InvalidTokenException
from pycraftcore.oidc import JsonWebKeySet, JwksTokenVerifier, ResourceServerSettings
from tests.oidc.support import AUDIENCE, ISSUER, JWKS_URL, NOW, KeyServer, SigningKey

pytestmark = pytest.mark.asyncio

KEY = SigningKey("one")


def verifier(*, roles_claim: str = "realm_access.roles") -> JwksTokenVerifier:
    keys = JsonWebKeySet(httpx.AsyncClient(transport=KeyServer(KEY).transport()), JWKS_URL)
    return JwksTokenVerifier(keys, ISSUER, AUDIENCE, roles_claim=roles_claim)


async def test_a_valid_token_gives_its_subject_username_roles_and_groups() -> None:
    claims = await verifier().verify(KEY.token())

    assert claims.subject == "a1b2"
    assert claims.username == "you"
    assert claims.roles == frozenset({"orders:read", "orders:write"})
    assert claims.has_role("orders:write")
    assert claims.groups == frozenset({"operators"})
    assert claims.in_group("operators")
    assert claims.expires_at == NOW + timedelta(minutes=5)


async def test_roles_are_read_where_the_issuer_puts_them() -> None:
    claims = await verifier(roles_claim="roles").verify(KEY.token(roles=["admin"]))

    assert claims.roles == frozenset({"admin"})


async def test_a_token_without_roles_has_none() -> None:
    claims = await verifier().verify(KEY.token(realm_access=None))

    assert claims.roles == frozenset()


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"iss": "https://elsewhere.example.com"}, "the token is not valid"),
        ({"aud": "another-api"}, "the token is not valid"),
        ({"exp": int((NOW - timedelta(minutes=1)).timestamp())}, "the token has expired"),
        ({"exp": None}, "the token is not valid"),
    ],
)
async def test_a_token_for_someone_else_or_out_of_date_is_refused(overrides, reason) -> None:
    with pytest.raises(InvalidTokenException, match=reason):
        await verifier().verify(KEY.token(**overrides))


async def test_a_token_signed_by_an_unknown_key_is_refused() -> None:
    with pytest.raises(InvalidTokenException, match="no signing key 'other'"):
        await verifier().verify(SigningKey("other").token())


async def test_a_malformed_token_is_refused() -> None:
    with pytest.raises(InvalidTokenException, match="the token is not valid"):
        await verifier().verify("not.a.token")


@pytest.mark.parametrize("field", ["issuer", "audience"])
async def test_issuer_and_audience_are_required(field) -> None:
    keys = JsonWebKeySet(httpx.AsyncClient(), JWKS_URL)
    arguments = {"issuer": ISSUER, "audience": AUDIENCE} | {field: " "}

    with pytest.raises(ValueError, match=field):
        JwksTokenVerifier(keys, **arguments)


async def test_a_verifier_is_built_from_the_resource_server_settings() -> None:
    settings = ResourceServerSettings(ISSUER, JWKS_URL, AUDIENCE, groups_claim="teams")
    http = httpx.AsyncClient(transport=KeyServer(KEY).transport())

    claims = await JwksTokenVerifier.of(settings, http).verify(KEY.token(teams=["blue"]))

    assert claims.groups == frozenset({"blue"})
