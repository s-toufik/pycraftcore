from datetime import timedelta

DEFAULT_ALGORITHMS: tuple[str, ...] = ("RS256", "ES256", "PS256")
DEFAULT_ROLES_CLAIM: str = "realm_access.roles"
DEFAULT_GROUPS_CLAIM: str = "groups"
USERNAME_CLAIM: str = "preferred_username"
REQUIRED_CLAIMS: tuple[str, ...] = ("sub", "iat", "exp", "iss", "aud")
JWKS_CACHE_LIFETIME: timedelta = timedelta(minutes=10)
JWKS_MINIMUM_REFRESH: timedelta = timedelta(seconds=30)
TOKEN_REFRESH_MARGIN: timedelta = timedelta(seconds=30)
DEFAULT_TOKEN_LIFETIME: int = 60

__all__ = [
    "DEFAULT_ALGORITHMS",
    "DEFAULT_GROUPS_CLAIM",
    "DEFAULT_ROLES_CLAIM",
    "DEFAULT_TOKEN_LIFETIME",
    "JWKS_CACHE_LIFETIME",
    "JWKS_MINIMUM_REFRESH",
    "REQUIRED_CLAIMS",
    "TOKEN_REFRESH_MARGIN",
    "USERNAME_CLAIM",
]
