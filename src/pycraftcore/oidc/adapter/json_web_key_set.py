import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from jwt import PyJWK
from jwt.exceptions import PyJWKError

from pycraftcore.oidc.constant import JWKS_CACHE_LIFETIME, JWKS_MINIMUM_REFRESH
from pycraftcore.oidc.exception.key_set_exception import KeySetException


class JsonWebKeySet:
    def __init__(
        self,
        http: httpx.AsyncClient,
        url: str,
        cache_lifetime: timedelta = JWKS_CACHE_LIFETIME,
        minimum_refresh: timedelta = JWKS_MINIMUM_REFRESH,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if not url.strip():
            raise ValueError("a key set needs the URL of its keys")
        self._http = http
        self._url = url
        self._cache_lifetime = cache_lifetime
        self._minimum_refresh = minimum_refresh
        self._clock = clock
        self._keys: dict[str, PyJWK] = {}
        self._fetched_at: datetime | None = None
        self._lock = asyncio.Lock()

    async def key(self, key_id: str) -> PyJWK:
        if key_id not in self._keys or self._expired():
            async with self._lock:
                if (key_id not in self._keys and self._may_refresh()) or self._expired():
                    await self._fetch()
        try:
            return self._keys[key_id]
        except KeyError:
            raise KeySetException(f"no signing key {key_id!r} in {self._url}") from None

    def _expired(self) -> bool:
        return self._fetched_at is None or self._clock() - self._fetched_at >= self._cache_lifetime

    def _may_refresh(self) -> bool:
        return self._fetched_at is None or self._clock() - self._fetched_at >= self._minimum_refresh

    async def _fetch(self) -> None:
        try:
            response = await self._http.get(self._url)
            response.raise_for_status()
            document: dict[str, Any] = response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise KeySetException(f"the keys at {self._url} could not be read: {error}") from error
        self._keys = self._signing_keys(document)
        self._fetched_at = self._clock()

    @staticmethod
    def _signing_keys(document: dict[str, Any]) -> dict[str, PyJWK]:
        keys: dict[str, PyJWK] = {}
        for entry in document.get("keys", []):
            if entry.get("use", "sig") != "sig" or "kid" not in entry:
                continue
            try:
                keys[entry["kid"]] = PyJWK.from_dict(entry)
            except PyJWKError:
                continue
        return keys
