from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import httpx
import jwt

from pycraftcore.jwt.exception.invalid_token_exception import InvalidTokenException
from pycraftcore.jwt.schema.token_claims import TokenClaims
from pycraftcore.oidc.adapter.json_web_key_set import JsonWebKeySet
from pycraftcore.oidc.constant import (
    DEFAULT_ALGORITHMS,
    DEFAULT_GROUPS_CLAIM,
    DEFAULT_ROLES_CLAIM,
    REQUIRED_CLAIMS,
    USERNAME_CLAIM,
)
from pycraftcore.oidc.exception.key_set_exception import KeySetException
from pycraftcore.oidc.schema.resource_server_settings import ResourceServerSettings


class JwksTokenVerifier:
    def __init__(
        self,
        keys: JsonWebKeySet,
        issuer: str,
        audience: str,
        roles_claim: str = DEFAULT_ROLES_CLAIM,
        groups_claim: str = DEFAULT_GROUPS_CLAIM,
        algorithms: Sequence[str] = DEFAULT_ALGORITHMS,
    ) -> None:
        if not issuer.strip():
            raise ValueError("a token verifier needs the issuer it trusts")
        if not audience.strip():
            raise ValueError("a token verifier needs the audience tokens are meant for")
        self._keys = keys
        self._issuer = issuer
        self._audience = audience
        self._roles_path: tuple[str, ...] = tuple(roles_claim.split("."))
        self._groups_path: tuple[str, ...] = tuple(groups_claim.split("."))
        self._algorithms: list[str] = list(algorithms)

    @classmethod
    def of(cls, settings: ResourceServerSettings, http: httpx.AsyncClient) -> JwksTokenVerifier:
        return cls(
            JsonWebKeySet(http, settings.jwks_url),
            settings.issuer,
            settings.audience,
            roles_claim=settings.roles_claim,
            groups_claim=settings.groups_claim,
        )

    async def verify(self, token: str) -> TokenClaims:
        try:
            header: dict[str, Any] = jwt.get_unverified_header(token)
        except jwt.InvalidTokenError as error:
            raise InvalidTokenException(f"the token is not valid: {error}") from error
        if header.get("alg") not in self._algorithms:
            raise InvalidTokenException("the token is not valid: its algorithm is not accepted")
        try:
            key = await self._keys.key(str(header.get("kid", "")))
        except KeySetException as error:
            raise InvalidTokenException(f"the token is not valid: {error}") from error
        try:
            claims: dict[str, Any] = jwt.decode(
                token,
                key.key,
                algorithms=self._algorithms,
                audience=self._audience,
                issuer=self._issuer,
                options={"require": list(REQUIRED_CLAIMS)},
            )
        except jwt.ExpiredSignatureError as error:
            raise InvalidTokenException("the token has expired") from error
        except jwt.InvalidTokenError as error:
            raise InvalidTokenException(f"the token is not valid: {error}") from error
        return TokenClaims(
            subject=claims["sub"],
            issued_at=datetime.fromtimestamp(claims["iat"], UTC),
            expires_at=datetime.fromtimestamp(claims["exp"], UTC),
            username=claims.get(USERNAME_CLAIM),
            roles=self._strings(claims, self._roles_path),
            groups=self._strings(claims, self._groups_path),
        )

    @staticmethod
    def _strings(claims: dict[str, Any], path: tuple[str, ...]) -> frozenset[str]:
        value: Any = claims
        for part in path:
            if not isinstance(value, dict):
                return frozenset()
            value = value.get(part)
        if not isinstance(value, list):
            return frozenset()
        return frozenset(item for item in value if isinstance(item, str))
