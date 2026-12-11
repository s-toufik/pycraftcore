import json
from typing import Any

import pytest

from pycraftcore.web.middleware import GatewayIdentityMiddleware
from pycraftcore.web.schema import GatewayIdentity

pytestmark = pytest.mark.asyncio

SECRET = "s" * 32


def http_scope(path: str, headers: dict[str, str]) -> dict[str, Any]:
    return {
        "type": "http",
        "path": path,
        "headers": [(name.encode(), value.encode()) for name, value in headers.items()],
    }


async def receive() -> dict[str, Any]:
    return {"type": "http.request", "body": b"", "more_body": False}


class RecordingSend:
    def __init__(self) -> None:
        self.messages: list[dict[str, Any]] = []

    async def __call__(self, message: dict[str, Any]) -> None:
        self.messages.append(message)

    @property
    def status(self) -> int:
        return next(m for m in self.messages if m["type"] == "http.response.start")["status"]

    @property
    def body(self) -> dict[str, Any]:
        return json.loads(
            next(m for m in self.messages if m["type"] == "http.response.body")["body"]
        )


class RecordingApp:
    def __init__(self) -> None:
        self.scopes: list[dict[str, Any]] = []

    async def __call__(self, scope, receive, send) -> None:
        self.scopes.append(scope)


async def test_a_request_from_the_gateway_carries_its_identity() -> None:
    app = RecordingApp()
    middleware = GatewayIdentityMiddleware(app, SECRET, protected=["/v1"])
    headers = {"X-Gateway-Secret": SECRET, "Remote-User": "you", "Remote-Email": "you@example.com"}

    await middleware(http_scope("/v1/tasks", headers), receive, RecordingSend())

    [scope] = app.scopes
    assert scope["state"]["gateway_identity"] == GatewayIdentity("you", "you@example.com")


async def test_the_gateway_groups_come_with_the_identity() -> None:
    app = RecordingApp()
    middleware = GatewayIdentityMiddleware(app, SECRET, protected=["/v1"])
    headers = {
        "X-Gateway-Secret": SECRET,
        "Remote-User": "you",
        "Remote-Groups": "role:admin, role:app:tasker,,",
    }

    await middleware(http_scope("/v1/tasks", headers), receive, RecordingSend())

    identity = app.scopes[0]["state"]["gateway_identity"]
    assert identity.groups == frozenset({"role:admin", "role:app:tasker"})
    assert identity.in_group("role:admin")
    assert not identity.in_group("role:app:issues")


async def test_a_request_without_the_secret_is_refused() -> None:
    app = RecordingApp()
    send = RecordingSend()
    middleware = GatewayIdentityMiddleware(app, SECRET, protected=["/v1"])

    await middleware(http_scope("/v1/tasks", {"Remote-User": "you"}), receive, send)

    assert app.scopes == []
    assert send.status == 401
    assert send.body == {"detail": "the request did not come through the gateway"}


async def test_a_request_without_a_user_is_refused() -> None:
    send = RecordingSend()
    middleware = GatewayIdentityMiddleware(RecordingApp(), SECRET, protected=["/v1"])

    await middleware(http_scope("/v1", {"X-Gateway-Secret": SECRET}), receive, send)

    assert send.status == 401


async def test_a_request_without_an_email_has_none() -> None:
    app = RecordingApp()
    middleware = GatewayIdentityMiddleware(app, SECRET, protected=["/v1"])

    await middleware(
        http_scope("/v1", {"X-Gateway-Secret": SECRET, "Remote-User": "you"}),
        receive,
        RecordingSend(),
    )

    assert app.scopes[0]["state"]["gateway_identity"].email is None


async def test_other_paths_pass_untouched() -> None:
    app = RecordingApp()
    middleware = GatewayIdentityMiddleware(app, SECRET, protected=["/v1"])

    await middleware(http_scope("/actuator/health", {}), receive, RecordingSend())

    assert "state" not in app.scopes[0]


def test_a_short_secret_is_refused() -> None:
    with pytest.raises(ValueError, match="16 characters"):
        GatewayIdentityMiddleware(RecordingApp(), "short", protected=["/v1"])
