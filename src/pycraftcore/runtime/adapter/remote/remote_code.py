import httpx

from pycraftcore.runtime.adapter.remote.sandbox_request import SandboxRequest
from pycraftcore.runtime.schema.code_stdout import CodeStdout


class RemoteCode:
    def __init__(self, http: httpx.AsyncClient, request: SandboxRequest) -> None:
        self._http = http
        self._request = request

    async def execute(self) -> CodeStdout:
        try:
            response = await self._http.post(
                "/execute", json=self._request.body(), timeout=self._wait()
            )
        except httpx.HTTPError as error:
            return CodeStdout("", f"The sandbox could not be reached: {error!r}")
        if response.status_code != 200:
            return CodeStdout("", f"The sandbox answered {response.status_code}: {response.text}")
        try:
            answer = response.json()
            return CodeStdout(str(answer["stdout"]), str(answer["stderr"]))
        except (ValueError, KeyError) as error:
            return CodeStdout("", f"The sandbox gave an unreadable answer: {error!r}")

    def _wait(self) -> float | None:
        return None if self._request.timeout is None else self._request.timeout + 5.0
