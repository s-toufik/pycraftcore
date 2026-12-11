from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from pycraftcore.a2a.schema.a2a_task_state import A2aTaskState


@dataclass(frozen=True, slots=True)
class A2aUpdate:
    task_id: str
    state: A2aTaskState
    status: tuple[str, ...] = ()
    metadata: Mapping[str, Any] = field(default_factory=dict)
