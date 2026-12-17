import json
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

ISSUER = "https://sso.example.com/realms/example"
AUDIENCE = "example-api"
JWKS_URL = "https://sso.example.com/realms/example/certs"
NOW = datetime.now(UTC).replace(microsecond=0)


class SigningKey:
    def __init__(self, key_id: str) -> None:
        self.key_id = key_id
        self._private = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def jwk(self) -> dict[str, Any]:
        public: dict[str, Any] = json.loads(RSAAlgorithm.to_jwk(self._private.public_key()))
        return public | {"kid": self.key_id, "use": "sig", "alg": "RS256"}

    def token(self, **overrides: Any) -> str:
        claims: dict[str, Any] = {
            "sub": "a1b2",
            "iss": ISSUER,
            "aud": AUDIENCE,
            "iat": int(NOW.timestamp()),
            "exp": int((NOW + timedelta(minutes=5)).timestamp()),
            "preferred_username": "you",
            "realm_access": {"roles": ["orders:read", "orders:write"]},
            "groups": ["operators"],
        } | overrides
        claims = {name: value for name, value in claims.items() if value is not None}
        return jwt.encode(claims, self._private, algorithm="RS256", headers={"kid": self.key_id})


class KeyServer:
    def __init__(self, *keys: SigningKey) -> None:
        self.keys = list(keys)
        self.requests = 0

    def transport(self) -> httpx.MockTransport:
        def handle(request: httpx.Request) -> httpx.Response:
            self.requests += 1
            return httpx.Response(200, json={"keys": [key.jwk() for key in self.keys]})

        return httpx.MockTransport(handle)
