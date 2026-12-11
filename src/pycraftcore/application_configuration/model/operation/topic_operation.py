from dataclasses import dataclass, field
from typing import Any

from pycraftcore.application_configuration.model.connector.broker_connector import (
    BrokerConnector,
)
from pycraftcore.application_configuration.model.operation.base_operation import BaseOperation


@dataclass(slots=True)
class TopicOperation(BaseOperation):
    connector: BrokerConnector
    topic: str
    group: str | None = None
    dead_letter_topic: str | None = None
    max_poll_interval: int = 300
    retries: int = 3
    retry_delay: float = 1.0
    parameters: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.topic.strip():
            raise ValueError(f"topic operation {self.name!r} needs a topic")
        if self.group is not None and not self.group.strip():
            raise ValueError(f"topic operation {self.name!r}: group cannot be blank")
        if self.dead_letter_topic is not None and not self.dead_letter_topic.strip():
            raise ValueError(f"topic operation {self.name!r}: dead_letter_topic cannot be blank")
        if self.dead_letter_topic == self.topic:
            raise ValueError(f"topic operation {self.name!r}: dead letters need their own topic")
        if self.max_poll_interval <= 0:
            raise ValueError(
                f"topic operation {self.name!r}: max_poll_interval must be greater than 0"
            )
        if self.retries < 0:
            raise ValueError(f"topic operation {self.name!r}: retries must be 0 or more")
        if self.retry_delay <= 0:
            raise ValueError(f"topic operation {self.name!r}: retry_delay must be greater than 0")

    def consumer_group(self) -> str:
        if self.group is None:
            raise ValueError(f"topic operation {self.name!r} needs a group to consume")
        return self.group
