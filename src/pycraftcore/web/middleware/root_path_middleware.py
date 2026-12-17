from pycraftcore.web.asgi import ASGIApp, Receive, Scope, Send

_ROUTED: frozenset[str] = frozenset({"http", "websocket"})


class RootPathMiddleware:
    def __init__(self, app: ASGIApp, root_path: str) -> None:
        self.app = app
        self._root_path = root_path

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in _ROUTED and self._proxied(scope["path"]):
            scope["root_path"] = self._root_path
        await self.app(scope, receive, send)

    def _proxied(self, path: str) -> bool:
        return path == self._root_path or path.startswith(f"{self._root_path}/")
