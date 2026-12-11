import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from pycraftcore.templating.constant.placeholder import PATH_SEPARATOR, PLACEHOLDER_PATTERN


def path_value(value: Any, path: str) -> Any:
    for key in (segment for segment in path.split(PATH_SEPARATOR) if segment):
        if isinstance(value, Mapping):
            value = value.get(key)
        elif _is_list(value) and key.isdigit() and int(key) < len(value):
            value = value[int(key)]
        else:
            return None
    return value


def references(text: str) -> tuple[str, ...]:
    names = (match.group(1).partition(PATH_SEPARATOR)[0] for match in _matches(text))
    return tuple(dict.fromkeys(names))


def resolve(text: str, context: Mapping[str, Any]) -> str:
    def replace(match: re.Match[str]) -> str:
        name, _, rest = match.group(1).partition(PATH_SEPARATOR)
        if name not in context:
            return match.group(0)
        value = path_value(context[name], rest) if rest else context[name]
        return match.group(0) if value is None else _text(value)

    return PLACEHOLDER_PATTERN.sub(replace, text)


def resolve_all(value: Any, context: Mapping[str, Any]) -> Any:
    if isinstance(value, str):
        return resolve(value, context)
    if isinstance(value, Mapping):
        return {key: resolve_all(item, context) for key, item in value.items()}
    if _is_list(value):
        return [resolve_all(item, context) for item in value]
    return value


def _matches(text: str) -> list[re.Match[str]]:
    return list(PLACEHOLDER_PATTERN.finditer(text))


def _is_list(value: Any) -> bool:
    return isinstance(value, Sequence) and not isinstance(value, str | bytes)


def _text(value: Any) -> str:
    if isinstance(value, Mapping) or _is_list(value):
        return json.dumps(value, default=str, ensure_ascii=False)
    return str(value)
