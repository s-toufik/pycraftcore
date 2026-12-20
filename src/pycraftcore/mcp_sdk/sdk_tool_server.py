import inspect
import keyword
import re
from collections.abc import Callable
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import Field
from pydantic.fields import FieldInfo

from pycraftcore.mcp.exception.tool_call_error import ToolCallError
from pycraftcore.mcp.schema.served_tool import ServedTool


class SdkToolServer:
    def __init__(self, server: MCPServer) -> None:
        self._server = server

    def add_tool(self, tool: ServedTool) -> None:
        self._server.add_tool(
            _handler(tool), name=tool.name, description=tool.description, structured_output=True
        )

    def remove_tool(self, name: str) -> None:
        try:
            self._server.remove_tool(name)
        except ToolError:
            pass


def _handler(tool: ServedTool) -> Callable[..., Any]:
    async def handler(**arguments: Any) -> Any:
        try:
            return await tool.handler(arguments)
        except ToolCallError as failure:
            raise ToolError(str(failure)) from failure

    taken: set[str] = set(tool.input_model.model_fields)
    parameters: list[inspect.Parameter] = [
        _parameter(name, field, taken) for name, field in tool.input_model.model_fields.items()
    ]
    handler.__name__ = tool.name
    handler.__signature__ = inspect.Signature(  # ty: ignore[missing-attribute]
        parameters, return_annotation=tool.output_model
    )
    handler.__annotations__ = {parameter.name: parameter.annotation for parameter in parameters}
    handler.__annotations__["return"] = tool.output_model
    return handler


def _parameter(name: str, field: FieldInfo, taken: set[str]) -> inspect.Parameter:
    python_name: str = _python_name(name, taken)
    annotation: Any = (
        Annotated[field.annotation, field]  # ty: ignore[invalid-type-form]
        if python_name == name
        else Annotated[field.annotation, field, Field(alias=field.alias or name)]  # ty: ignore[invalid-type-form]
    )
    return inspect.Parameter(
        python_name,
        inspect.Parameter.KEYWORD_ONLY,
        annotation=annotation,
        default=inspect.Parameter.empty if field.is_required() else field.default,
    )


def _python_name(name: str, taken: set[str]) -> str:
    if name.isidentifier() and not keyword.iskeyword(name) and not name.startswith("_"):
        return name
    candidate: str = re.sub(r"\W", "_", name).lstrip("_") or "argument"
    if candidate[0].isdigit():
        candidate = f"argument_{candidate}"
    while keyword.iskeyword(candidate) or candidate in taken:
        candidate = f"{candidate}_"
    taken.add(candidate)
    return candidate
