import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from pycraftcore.oidc.constant import DEFAULT_TOKEN_LIFETIME, TOKEN_REFRESH_MARGIN
from pycraftcore.oidc.exception.token_request_exception import TokenRequestException
from pycraftcore.oidc.schema.client_credentials_settings import ClientCredentialsSettings


class ClientCredentialsTokenProvider:
    def __init__(
        self,
        http: httpx.AsyncClient,
        token_url: str,
        client_id: str,
        client_secret: str,
        scope: str | None = None,
        refresh_margin: timedelta = TOKEN_REFRESH_MARGIN,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if not token_url.strip():
            raise ValueError("a token provider needs the token endpoint")
        if not client_id.strip() or not client_secret.strip():
            raise ValueError("a token provider needs a client id and a client secret")
        self._http = http
        self._token_url = token_url
        self._credentials = (client_id, client_secret)
        self._form: dict[str, str] = {"grant_type": "client_credentials"} | (
            {"scope": scope} if scope else {}
        )
        self._refresh_margin = refresh_margin
        self._clock = clock
        self._token: str | None = None
        self._expires_at: datetime = datetime.min.replace(tzinfo=UTC)
        self._lock = asyncio.Lock()

    @classmethod
    def of(
        cls, settings: ClientCredentialsSettings, http: httpx.AsyncClient
    ) -> ClientCredentialsTokenProvider:
        return cls(http, settings.token_url, settings.client_id, settings.client_secret)

    async def access_token(self) -> str:
        if self._valid():
            return self._token or ""
        async with self._lock:
            if not self._valid():
                await self._request()
        return self._token or ""

    def _valid(self) -> bool:
        return self._token is not None and self._clock() < self._expires_at - self._refresh_margin

    async def _request(self) -> None:
        try:
            response = await self._http.post(
                self._token_url, data=self._form, auth=self._credentials
            )
        except httpx.HTTPError as error:
            raise TokenRequestException(
                f"the token endpoint could not be reached: {error}"
            ) from error
        if response.status_code != httpx.codes.OK:
            raise TokenRequestException(
                f"the token endpoint refused the client: {response.status_code}"
            )
        body: dict[str, Any] = response.json()
        token: Any = body.get("access_token")
        if not isinstance(token, str) or not token:
            raise TokenRequestException("the token endpoint answered without an access token")
        self._token = token
        self._expires_at = self._clock() + timedelta(
            seconds=int(body.get("expires_in", DEFAULT_TOKEN_LIFETIME))
        )
