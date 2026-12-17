from datetime import timedelta
from urllib.parse import parse_qs

import httpx
import pytest

from pycraftcore.oidc import (
    AccessTokenAuth,
    ClientCredentialsSettings,
    ClientCredentialsTokenProvider,
    TokenRequestException,
)
from tests.oidc.support import NOW

pytestmark = pytest.mark.asyncio

TOKEN_URL = "https://sso.example.com/realms/example/token"


class Clock:
    def __init__(self) -> None:
        self.now = NOW

    def __call__(self):
        return self.now


class TokenEndpoint:
    def __init__(self, status: int = 200) -> None:
        self.status = status
        self.requests: list[httpx.Request] = []

    def transport(self) -> httpx.MockTransport:
        def handle(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            if self.status != 200:
                return httpx.Response(self.status, json={"error": "unauthorized_client"})
            return httpx.Response(
                200, json={"access_token": f"token-{len(self.requests)}", "expires_in": 300}
            )

        return httpx.MockTransport(handle)


def provider(endpoint: TokenEndpoint, clock: Clock, scope: str | None = None):
    return ClientCredentialsTokenProvider(
        httpx.AsyncClient(transport=endpoint.transport()),
        TOKEN_URL,
        "orders-api",
        "<password>",
        scope=scope,
        clock=clock,
    )


async def test_the_client_signs_in_with_its_credentials() -> None:
    endpoint = TokenEndpoint()

    token = await provider(endpoint, Clock(), scope="billing").access_token()

    request = endpoint.requests[0]
    assert token == "token-1"
    assert parse_qs(request.content.decode()) == {
        "grant_type": ["client_credentials"],
        "scope": ["billing"],
    }
    assert request.headers["authorization"].startswith("Basic ")


async def test_a_token_is_reused_until_shortly_before_it_expires() -> None:
    endpoint = TokenEndpoint()
    clock = Clock()
    tokens = provider(endpoint, clock)

    first = await tokens.access_token()
    clock.now = NOW + timedelta(seconds=200)
    second = await tokens.access_token()
    clock.now = NOW + timedelta(seconds=280)
    third = await tokens.access_token()

    assert (first, second, third) == ("token-1", "token-1", "token-2")


async def test_a_refusal_is_reported() -> None:
    with pytest.raises(TokenRequestException, match="refused the client: 401"):
        await provider(TokenEndpoint(status=401), Clock()).access_token()


async def test_the_auth_puts_the_token_on_each_request() -> None:
    endpoint = TokenEndpoint()
    seen: list[str] = []

    def api(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["authorization"])
        return httpx.Response(204)

    client = httpx.AsyncClient(
        transport=httpx.MockTransport(api), auth=AccessTokenAuth(provider(endpoint, Clock()))
    )
    await client.get("https://orders.example.com/orders")

    assert seen == ["Bearer token-1"]


async def test_a_provider_is_built_from_the_client_credentials_settings() -> None:
    endpoint = TokenEndpoint()
    settings = ClientCredentialsSettings(TOKEN_URL, "orders-api", "s3cret")
    http = httpx.AsyncClient(transport=endpoint.transport())

    assert await ClientCredentialsTokenProvider.of(settings, http).access_token() == "token-1"
    assert endpoint.requests[0].url == TOKEN_URL
