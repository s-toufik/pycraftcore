from collections.abc import Mapping
from string import Template
from typing import Any

import httpx

from pycraftcore.runtime.adapter.remote.remote_code import RemoteCode
from pycraftcore.runtime.adapter.remote.sandbox_request import SandboxRequest
from pycraftcore.runtime.port.code import Code
from pycraftcore.runtime.schema.host_bridge import HostBridgeConfig


class RemoteCodeFactory:
    def __init__(self, http: httpx.AsyncClient, timeout: int | None = None) -> None:
        self._http = http
        self._timeout = timeout

    @classmethod
    def at(cls, base_url: str, timeout: int | None = None) -> RemoteCodeFactory:
        return cls(httpx.AsyncClient(base_url=base_url), timeout)

    def __call__(
        self,
        code: str,
        code_template: Template | None = None,
        host_bridge: HostBridgeConfig | None = None,
        inputs: Mapping[str, Any] | None = None,
    ) -> Code:
        if code_template is not None or host_bridge is not None:
            raise ValueError("A remote sandbox runs plain code: no template, no host bridge")
        return RemoteCode(self._http, SandboxRequest(code, dict(inputs or {}), self._timeout))

    def bounded(self, timeout: int) -> RemoteCodeFactory:
        return RemoteCodeFactory(self._http, timeout)

    async def close(self) -> None:
        await self._http.aclose()
