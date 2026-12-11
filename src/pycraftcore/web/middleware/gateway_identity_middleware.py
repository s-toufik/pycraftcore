import hmac
import json
from collections.abc import Iterable

from pycraftcore.web.asgi import ASGIApp, Receive, Scope, Send
from pycraftcore.web.constant.gateway_headers import (
    GATEWAY_EMAIL_HEADER,
    GATEWAY_GROUP_SEPARATOR,
    GATEWAY_GROUPS_HEADER,
    GATEWAY_IDENTITY_STATE,
    GATEWAY_SECRET_HEADER,
    GATEWAY_USER_HEADER,
)
from pycraftcore.web.schema.gateway_identity import GatewayIdentity


class GatewayIdentityMiddleware:
    def __init__(self, app: ASGIApp, secret: str, protected: Iterable[str]) -> None:
        if len(secret.strip()) < 16:
            raise ValueError("The gateway secret needs at least 16 characters")
        self.app = app
        self._secret: bytes = secret.strip().encode()
        self._protected: tuple[str, ...] = tuple(path.rstrip("/") for path in protected)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self._protects(scope["path"]):
            await self.app(scope, receive, send)
            return

        headers: dict[str, str] = self._headers(scope)
        if not hmac.compare_digest(headers.get(GATEWAY_SECRET_HEADER, "").encode(), self._secret):
            await self._refuse(send, "the request did not come through the gateway")
            return
        user: str = headers.get(GATEWAY_USER_HEADER, "").strip()
        if not user:
            await self._refuse(send, "the gateway named no user")
            return

        email: str = headers.get(GATEWAY_EMAIL_HEADER, "").strip()
        groups: frozenset[str] = frozenset(
            group.strip()
            for group in headers.get(GATEWAY_GROUPS_HEADER, "").split(GATEWAY_GROUP_SEPARATOR)
            if group.strip()
        )
        scope.setdefault("state", {})[GATEWAY_IDENTITY_STATE] = GatewayIdentity(
            user, email or None, groups
        )
        await self.app(scope, receive, send)

    def _protects(self, path: str) -> bool:
        return any(path == prefix or path.startswith(f"{prefix}/") for prefix in self._protected)

    @staticmethod
    def _headers(scope: Scope) -> dict[str, str]:
        wanted = {
            GATEWAY_SECRET_HEADER,
            GATEWAY_USER_HEADER,
            GATEWAY_EMAIL_HEADER,
            GATEWAY_GROUPS_HEADER,
        }
        return {
            name.decode("latin-1").lower(): value.decode("latin-1")
            for name, value in scope.get("headers", [])
            if name.decode("latin-1").lower() in wanted
        }

    @staticmethod
    async def _refuse(send: Send, detail: str) -> None:
        body: bytes = json.dumps({"detail": detail}).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
