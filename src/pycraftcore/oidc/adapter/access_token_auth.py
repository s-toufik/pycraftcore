from collections.abc import AsyncGenerator, Generator

import httpx

from pycraftcore.authentication.port import AccessTokenProvider


class AccessTokenAuth(httpx.Auth):
    def __init__(self, provider: AccessTokenProvider) -> None:
        self._provider = provider

    def sync_auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response]:
        raise RuntimeError("an access token is only fetched by an async client")

    async def async_auth_flow(
        self, request: httpx.Request
    ) -> AsyncGenerator[httpx.Request, httpx.Response]:
        request.headers["Authorization"] = f"Bearer {await self._provider.access_token()}"
        yield request
