import json
from collections.abc import Iterable

from pycraftcore.jwt.exception.invalid_token_exception import InvalidTokenException
from pycraftcore.jwt.port.token_verifier import TokenVerifier
from pycraftcore.jwt.schema.token_claims import TokenClaims
from pycraftcore.web.asgi import ASGIApp, Receive, Scope, Send, route_path
from pycraftcore.web.constant import TOKEN_CLAIMS_STATE

_AUTHORIZATION: bytes = b"authorization"
_SCHEME: str = "bearer "


class BearerTokenMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        verifier: TokenVerifier,
        protected: Iterable[str],
        required_role: str | None = None,
    ) -> None:
        self.app = app
        self._verifier = verifier
        self._protected: tuple[str, ...] = tuple(path.rstrip("/") for path in protected)
        self._required_role = required_role

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not self._protects(route_path(scope)):
            await self.app(scope, receive, send)
            return

        token: str | None = self._bearer_token(scope)
        if token is None:
            await self._refuse(send, 401, "invalid_token", "a bearer token is required")
            return
        try:
            claims: TokenClaims = await self._verifier.verify(token)
        except InvalidTokenException as error:
            await self._refuse(send, 401, "invalid_token", str(error))
            return
        if self._required_role is not None and not claims.has_role(self._required_role):
            await self._refuse(
                send, 403, "insufficient_scope", f"the role {self._required_role} is required"
            )
            return

        scope.setdefault("state", {})[TOKEN_CLAIMS_STATE] = claims
        await self.app(scope, receive, send)

    def _protects(self, path: str) -> bool:
        return any(path == prefix or path.startswith(f"{prefix}/") for prefix in self._protected)

    @staticmethod
    def _bearer_token(scope: Scope) -> str | None:
        for name, value in scope.get("headers", []):
            if name.lower() == _AUTHORIZATION:
                header: str = value.decode("latin-1")
                if header.lower().startswith(_SCHEME) and header[len(_SCHEME) :].strip():
                    return header[len(_SCHEME) :].strip()
        return None

    @staticmethod
    async def _refuse(send: Send, status: int, error: str, detail: str) -> None:
        body: bytes = json.dumps({"detail": detail}).encode()
        await send(
            {
                "type": "http.response.start",
                "status": status,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                    (b"www-authenticate", f'Bearer error="{error}"'.encode()),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
