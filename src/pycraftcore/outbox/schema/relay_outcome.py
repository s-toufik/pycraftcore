from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RelayOutcome:
    published: int
    failed: bool
