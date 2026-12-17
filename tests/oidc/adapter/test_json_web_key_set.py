from datetime import timedelta

import httpx
import pytest

from pycraftcore.oidc import JsonWebKeySet, KeySetException
from tests.oidc.support import JWKS_URL, NOW, KeyServer, SigningKey

pytestmark = pytest.mark.asyncio


class Clock:
    def __init__(self) -> None:
        self.now = NOW

    def __call__(self):
        return self.now


async def test_keys_are_fetched_once_and_served_from_the_cache() -> None:
    server = KeyServer(SigningKey("one"))
    keys = JsonWebKeySet(httpx.AsyncClient(transport=server.transport()), JWKS_URL, clock=Clock())

    await keys.key("one")
    await keys.key("one")

    assert server.requests == 1


async def test_an_unknown_key_refreshes_the_set_after_the_minimum_interval() -> None:
    server = KeyServer(SigningKey("one"))
    clock = Clock()
    keys = JsonWebKeySet(httpx.AsyncClient(transport=server.transport()), JWKS_URL, clock=clock)
    await keys.key("one")
    server.keys.append(SigningKey("two"))

    with pytest.raises(KeySetException, match="no signing key 'two'"):
        await keys.key("two")
    clock.now = NOW + timedelta(minutes=1)

    assert (await keys.key("two")).key_id == "two"
    assert server.requests == 2


async def test_the_cache_expires() -> None:
    server = KeyServer(SigningKey("one"))
    clock = Clock()
    keys = JsonWebKeySet(httpx.AsyncClient(transport=server.transport()), JWKS_URL, clock=clock)
    await keys.key("one")
    clock.now = NOW + timedelta(hours=1)

    await keys.key("one")

    assert server.requests == 2


async def test_an_unreachable_key_set_is_reported() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    keys = JsonWebKeySet(httpx.AsyncClient(transport=httpx.MockTransport(fail)), JWKS_URL)

    with pytest.raises(KeySetException, match="could not be read"):
        await keys.key("one")


async def test_encryption_keys_are_ignored() -> None:
    signing = SigningKey("one")
    encryption = SigningKey("enc").jwk() | {"use": "enc", "alg": "RSA-OAEP"}

    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"keys": [signing.jwk(), encryption]})

    keys = JsonWebKeySet(httpx.AsyncClient(transport=httpx.MockTransport(handle)), JWKS_URL)

    assert (await keys.key("one")).key_id == "one"
    with pytest.raises(KeySetException):
        await keys.key("enc")
