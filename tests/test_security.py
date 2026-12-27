from datetime import UTC, datetime, timedelta

import jwt

from app.core.config import settings
from app.core.security import (
    ALGORITHM,
    create_access_token,
    hash_password,
    read_access_token,
    verify_password,
)


def test_password_is_hashed_and_can_be_checked():
    password_hash = hash_password("correct-password")

    assert "correct-password" not in password_hash
    assert verify_password("correct-password", password_hash)
    assert not verify_password("wrong-password", password_hash)


def test_token_returns_the_user_id_and_version():
    token = create_access_token(7, token_version=3)

    assert read_access_token(token) == (7, 3)


def test_token_without_a_version_is_rejected():
    # Tokens looked like this before versions were added.
    claims = {"sub": "7", "exp": datetime.now(UTC) + timedelta(minutes=5)}
    token = jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITHM)

    assert read_access_token(token) is None


def test_expired_token_is_rejected():
    claims = {"sub": "7", "ver": 1, "exp": datetime.now(UTC) - timedelta(minutes=1)}
    token = jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITHM)

    assert read_access_token(token) is None


def test_token_signed_with_another_secret_is_rejected():
    claims = {"sub": "7", "ver": 1, "exp": datetime.now(UTC) + timedelta(minutes=5)}
    token = jwt.encode(claims, "another-secret-that-is-long-enough", ALGORITHM)

    assert read_access_token(token) is None
