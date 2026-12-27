"""Password hashing and login tokens. Spring equivalent: PasswordEncoder plus JWT."""

from datetime import UTC, datetime, timedelta
from typing import NamedTuple

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

ALGORITHM = "HS256"

password_hasher = PasswordHash.recommended()  # Argon2


class TokenData(NamedTuple):
    """What a valid token tells us. Spring equivalent: a small record."""

    user_id: int
    token_version: int


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)


def create_access_token(user_id: int, token_version: int) -> str:
    """The token is signed, not encrypted: anyone can read it, but not change it."""
    expires_at = datetime.now(UTC) + timedelta(minutes=settings.access_token_minutes)
    claims = {"sub": str(user_id), "ver": token_version, "exp": expires_at}
    return jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITHM)


def read_access_token(token: str) -> TokenData | None:
    """Return what the token says, or None if it is invalid or has expired."""
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "ver", "exp"]},
        )
        return TokenData(int(claims["sub"]), int(claims["ver"]))
    except (jwt.InvalidTokenError, ValueError):
        return None
