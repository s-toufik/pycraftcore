from dataclasses import dataclass
from typing import Literal

from pycraftcore.application_configuration.model.connector.base_connector import BaseConnector


@dataclass(slots=True)
class ChatConnector(BaseConnector):
    engine: Literal["slack"]
    base_url: str = "https://slack.com/api"
    timeout: int = 10

    def __post_init__(self) -> None:
        self.base_url = self.base_url.strip().rstrip("/")
        if not self.base_url.startswith(("https://", "http://")):
            raise ValueError(f"chat connector {self.name!r} needs an http(s) base_url")
        if self.timeout <= 0:
            raise ValueError(f"chat connector {self.name!r}: timeout must be greater than 0")
