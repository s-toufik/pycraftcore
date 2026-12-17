import pytest

from pycraftcore.web.asgi import Receive, Scope, Send
from pycraftcore.web.middleware import RootPathMiddleware


class Seen:
    def __init__(self) -> None:
        self.scopes: list[Scope] = []

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        self.scopes.append(scope)


async def nothing() -> dict:
    return {}


async def ignore(_message) -> None: ...


@pytest.mark.asyncio
async def test_only_requests_under_the_root_path_carry_it() -> None:
    seen = Seen()
    middleware = RootPathMiddleware(seen, "/api/orders")

    for kind, path in (
        ("http", "/api/orders/x"),
        ("websocket", "/api/orders"),
        ("http", "/x"),
        ("http", "/api/ordersx"),
        ("lifespan", "/api/orders/x"),
    ):
        await middleware({"type": kind, "path": path}, nothing, ignore)

    assert [scope.get("root_path") for scope in seen.scopes] == [
        "/api/orders",
        "/api/orders",
        None,
        None,
        None,
    ]
