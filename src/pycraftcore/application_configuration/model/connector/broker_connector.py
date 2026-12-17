from dataclasses import dataclass, field
from typing import Literal

from pycraftcore.application_configuration.model.connector.base_connector import BaseConnector


@dataclass(slots=True)
class BrokerConnector(BaseConnector):
    engine: Literal["kafka"]
    servers: list[str]
    client_id: str
    timeout: int = 10
    sasl_mechanism: Literal["PLAIN", "SCRAM-SHA-256", "SCRAM-SHA-512"] = "PLAIN"
    parameters: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.servers = [server.strip() for server in self.servers if server.strip()]
        if not self.servers:
            raise ValueError(f"broker connector {self.name!r} needs at least one server")
        if not self.client_id.strip():
            raise ValueError(f"broker connector {self.name!r} needs a client_id")
        if self.timeout <= 0:
            raise ValueError(f"broker connector {self.name!r}: timeout must be greater than 0")
