from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class GatewayIdentity:
    user: str
    email: str | None = None
    groups: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        if not self.user.strip():
            raise ValueError("A gateway identity needs a user")

    def in_group(self, group: str) -> bool:
        return group in self.groups
