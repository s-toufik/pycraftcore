from collections.abc import Mapping
from dataclasses import dataclass

from pycraftcore.oidc.constant import DEFAULT_GROUPS_CLAIM, DEFAULT_ROLES_CLAIM


@dataclass(frozen=True, slots=True)
class ResourceServerSettings:
    issuer: str
    jwks_url: str
    audience: str
    required_role: str | None = None
    roles_claim: str = DEFAULT_ROLES_CLAIM
    groups_claim: str = DEFAULT_GROUPS_CLAIM

    def __post_init__(self) -> None:
        for name in ("issuer", "jwks_url"):
            if not getattr(self, name).startswith(("https://", "http://")):
                raise ValueError(f"{name} is an http(s) URL")
        if not self.audience.strip():
            raise ValueError("audience names the API tokens are meant for")

    @classmethod
    def of(cls, values: Mapping[str, object]) -> ResourceServerSettings:
        role: str = str(values.get("required_role") or "").strip()
        return cls(
            issuer=str(values["issuer"]).strip(),
            jwks_url=str(values["jwks_url"]).strip(),
            audience=str(values["audience"]).strip(),
            required_role=role or None,
            roles_claim=str(values.get("roles_claim") or DEFAULT_ROLES_CLAIM),
            groups_claim=str(values.get("groups_claim") or DEFAULT_GROUPS_CLAIM),
        )
