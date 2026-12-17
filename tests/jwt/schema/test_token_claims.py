from datetime import UTC, datetime

from pycraftcore.jwt import TokenClaims

ISSUED = datetime(2026, 1, 1, tzinfo=UTC)


def test_the_principal_is_the_username_when_the_token_has_one() -> None:
    assert TokenClaims("a1b2", ISSUED, username="you").principal == "you"


def test_the_principal_falls_back_to_the_subject() -> None:
    assert TokenClaims("a1b2", ISSUED).principal == "a1b2"
