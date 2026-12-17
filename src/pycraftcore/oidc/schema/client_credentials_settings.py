from collections.abc import Mapping
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class ClientCredentialsSettings:
    token_url: str
    client_id: str
    client_secret: str = field(repr=False)

    def __post_init__(self) -> None:
        if not self.token_url.startswith(("https://", "http://")):
            raise ValueError("token_url is an http(s) URL")
        if not self.client_id.strip() or not self.client_secret.strip():
            raise ValueError("a client signs in with its id and secret")

    @classmethod
    def of(cls, values: Mapping[str, object]) -> ClientCredentialsSettings:
        return cls(
            token_url=str(values["token_url"]).strip(),
            client_id=str(values["client_id"]).strip(),
            client_secret=str(values["client_secret"]).strip(),
        )
