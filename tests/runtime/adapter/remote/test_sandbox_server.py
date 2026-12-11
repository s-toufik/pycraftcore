import json
from collections.abc import Mapping
from string import Template
from typing import Any

import httpx
import pytest

from pycraftcore.runtime.adapter.remote import RemoteCodeFactory, SandboxServer
from pycraftcore.runtime.schema import CodeStdout, HostBridgeConfig, SafeCodeSettings

pytestmark = pytest.mark.asyncio


class EchoCode:
    def __init__(self, code: str, inputs: Mapping[str, Any], timeout: int | None) -> None:
        self._answer = json.dumps({"code": code, "inputs": dict(inputs), "timeout": timeout})

    async def execute(self) -> CodeStdout:
        return CodeStdout(self._answer, "")


class EchoFactory:
    def __init__(self, settings: SafeCodeSettings) -> None:
        self._timeout = settings.code_timeout

    def __call__(
        self,
        code: str,
        code_template: Template | None = None,
        host_bridge: HostBridgeConfig | None = None,
        inputs: Mapping[str, Any] | None = None,
    ) -> EchoCode:
        return EchoCode(code, inputs or {}, self._timeout)


def sandbox(max_body_bytes: int = 1024) -> httpx.AsyncClient:
    server = SandboxServer(SafeCodeSettings(code_timeout=10), EchoFactory, max_body_bytes)
    return httpx.AsyncClient(base_url="http://sandbox", transport=httpx.ASGITransport(server))


async def test_code_runs_with_the_shorter_of_the_two_timeouts() -> None:
    factory = RemoteCodeFactory(sandbox(), timeout=3)

    output = await factory(code="result = 1", inputs={"input": [1]}).execute()

    assert json.loads(output.stdout) == {
        "code": "result = 1",
        "inputs": {"input": [1]},
        "timeout": 3,
    }
    assert output.stderr == ""


async def test_the_server_keeps_its_own_ceiling() -> None:
    output = await RemoteCodeFactory(sandbox()).bounded(60)(code="x").execute()

    assert json.loads(output.stdout)["timeout"] == 10


async def test_a_wrong_request_is_reported_as_stderr() -> None:
    output = await RemoteCodeFactory(sandbox(max_body_bytes=10))(code="result = 1").execute()

    assert output.stdout == ""
    assert "413" in output.stderr


async def test_a_bad_body_is_refused() -> None:
    async with sandbox() as http:
        response = await http.post("/execute", json={"code": ""})

    assert response.status_code == 400


async def test_the_sandbox_answers_its_health_check_and_nothing_else() -> None:
    async with sandbox() as http:
        health, wrong_method, unknown = (
            await http.get("/health"),
            await http.get("/execute"),
            await http.get("/"),
        )

    assert (health.status_code, wrong_method.status_code, unknown.status_code) == (200, 405, 404)


async def test_an_unreachable_sandbox_is_reported_as_stderr() -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down", request=request)

    http = httpx.AsyncClient(base_url="http://sandbox", transport=httpx.MockTransport(fail))

    output = await RemoteCodeFactory(http)(code="x").execute()

    assert "could not be reached" in output.stderr


def test_a_remote_sandbox_takes_no_host_bridge() -> None:
    with pytest.raises(ValueError, match="host bridge"):
        RemoteCodeFactory(sandbox())(code="x", code_template=Template("$code"))
