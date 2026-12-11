import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class SandboxRequest:
    code: str
    inputs: dict[str, Any]
    timeout: int | None = None

    @classmethod
    def parse(cls, body: bytes) -> SandboxRequest:
        try:
            raw = json.loads(body)
        except ValueError as error:
            raise ValueError(f"not JSON: {error}") from error
        if not isinstance(raw, dict):
            raise ValueError("the body is a JSON object")
        code, inputs, timeout = raw.get("code"), raw.get("inputs") or {}, raw.get("timeout")
        if not isinstance(code, str) or not code.strip():
            raise ValueError("code is a non-empty string")
        if not isinstance(inputs, dict):
            raise ValueError("inputs is an object")
        if timeout is not None and (not isinstance(timeout, int) or timeout < 1):
            raise ValueError("timeout is a positive number of seconds")
        return cls(code, inputs, timeout)

    def body(self) -> dict[str, Any]:
        return {"code": self.code, "inputs": self.inputs, "timeout": self.timeout}
