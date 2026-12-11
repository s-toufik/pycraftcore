import asyncio
import json
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any

from pycraftcore.runtime.adapter.remote.sandbox_request import SandboxRequest
from pycraftcore.runtime.port.code import CodeFactory
from pycraftcore.runtime.schema.safe_code_settings import SafeCodeSettings

type Scope = MutableMapping[str, Any]
type Receive = Callable[[], Awaitable[MutableMapping[str, Any]]]
type Send = Callable[[MutableMapping[str, Any]], Awaitable[None]]
type CodeFactoryBuilder = Callable[[SafeCodeSettings], CodeFactory]


class SandboxServer:
    def __init__(
        self,
        settings: SafeCodeSettings,
        build: CodeFactoryBuilder,
        max_body_bytes: int = 8 * 1024 * 1024,
        max_concurrency: int = 4,
    ) -> None:
        if max_body_bytes < 1 or max_concurrency < 1:
            raise ValueError("the body limit and the concurrency are positive")
        self._settings = settings
        self._build = build
        self._max_body_bytes = max_body_bytes
        self._slots = asyncio.Semaphore(max_concurrency)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await _lifespan(receive, send)
            return
        if scope["type"] != "http":
            return
        route = (scope["method"], scope["path"])
        if route == ("GET", "/health"):
            await _answer(send, 200, {"status": "ok"})
        elif route == ("POST", "/execute"):
            await self._execute(receive, send)
        elif scope["path"] in ("/health", "/execute"):
            await _answer(send, 405, {"detail": "method not allowed"})
        else:
            await _answer(send, 404, {"detail": "not found"})

    async def _execute(self, receive: Receive, send: Send) -> None:
        body = await self._body(receive)
        if body is None:
            await _answer(send, 413, {"detail": "the body is too large"})
            return
        try:
            request = SandboxRequest.parse(body)
        except ValueError as error:
            await _answer(send, 400, {"detail": str(error)})
            return
        async with self._slots:
            factory = self._build(self._bounded(request.timeout))
            output = await factory(code=request.code, inputs=request.inputs).execute()
        await _answer(send, 200, {"stdout": output.stdout, "stderr": output.stderr})

    def _bounded(self, timeout: int | None) -> SafeCodeSettings:
        ceiling = self._settings.code_timeout
        if timeout is None or (ceiling is not None and timeout >= ceiling):
            return self._settings
        return self._settings.model_copy(update={"code_timeout": timeout})

    async def _body(self, receive: Receive) -> bytes | None:
        chunks: list[bytes] = []
        size = 0
        while True:
            message = await receive()
            chunk: bytes = message.get("body", b"")
            size += len(chunk)
            if size > self._max_body_bytes:
                return None
            chunks.append(chunk)
            if not message.get("more_body", False):
                return b"".join(chunks)


async def _lifespan(receive: Receive, send: Send) -> None:
    while True:
        message = await receive()
        if message["type"] == "lifespan.startup":
            await send({"type": "lifespan.startup.complete"})
        elif message["type"] == "lifespan.shutdown":
            await send({"type": "lifespan.shutdown.complete"})
            return


async def _answer(send: Send, status: int, payload: dict[str, Any]) -> None:
    body = json.dumps(payload).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode()),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})
