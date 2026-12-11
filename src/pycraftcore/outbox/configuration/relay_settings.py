from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RelaySettings:
    batch_size: int = 100
    interval: float = 1.0
    max_attempts: int = 10

    def __post_init__(self) -> None:
        if self.batch_size < 1:
            raise ValueError("batch_size must be 1 or more")
        if self.interval <= 0:
            raise ValueError("interval must be greater than 0")
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be 1 or more")
