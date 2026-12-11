from collections.abc import Mapping
from string import Template
from typing import Any

from pycraftcore.runtime.port.code import Code
from pycraftcore.runtime.adapter.python.adapter import PythonSafeCode
from pycraftcore.runtime.schema.host_bridge import HostBridgeConfig
from pycraftcore.runtime.schema.safe_code_settings import SafeCodeSettings


class PythonSafeCodeFactory:
    def __init__(self, settings: SafeCodeSettings | None = None) -> None:
        self._settings = settings or SafeCodeSettings()

    def __call__(
        self,
        code: str,
        code_template: Template | None = None,
        host_bridge: HostBridgeConfig | None = None,
        inputs: Mapping[str, Any] | None = None,
    ) -> Code:
        return PythonSafeCode(
            code=code,
            code_template=code_template,
            code_timeout=self._settings.code_timeout,
            max_memory_mb=self._settings.max_memory_mb,
            working_directory=self._settings.working_directory,
            host_bridge_config=host_bridge,
            inputs=inputs,
        )
