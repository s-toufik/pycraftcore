from dataclasses import dataclass

DEFAULT_PORT: str = "out"


@dataclass(frozen=True, slots=True)
class Edge:
    source: str
    target: str
    port: str = DEFAULT_PORT

    def __post_init__(self) -> None:
        if not self.source or not self.target or not self.port:
            raise ValueError("An edge joins two nodes through a named port")
