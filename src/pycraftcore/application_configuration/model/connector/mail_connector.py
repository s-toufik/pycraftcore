from dataclasses import dataclass
from typing import Literal

from pycraftcore.application_configuration.model.connector.base_connector import BaseConnector


@dataclass(slots=True)
class MailConnector(BaseConnector):
    engine: Literal["smtp"]
    host: str
    port: int
    sender: str
    security: Literal["starttls", "tls", "none"] = "starttls"
    timeout: int = 30

    def __post_init__(self) -> None:
        self.host = self.host.strip()
        self.sender = self.sender.strip()
        if not self.host:
            raise ValueError(f"mail connector {self.name!r} needs a host")
        if not 0 < self.port < 65536:
            raise ValueError(f"mail connector {self.name!r}: port must be between 1 and 65535")
        if "@" not in self.sender:
            raise ValueError(f"mail connector {self.name!r} needs a sender address")
        if self.timeout <= 0:
            raise ValueError(f"mail connector {self.name!r}: timeout must be greater than 0")
