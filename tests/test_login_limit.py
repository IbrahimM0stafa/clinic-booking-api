from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, update

from app.auth.models import LoginAttempt
from app.core.database import SessionLocal

ALI = "ali@example.com"
PASSWORD = "correct-password"


@pytest.fixture
def log_in(client):
    """Registers Ali and returns a function that logs in and gives the status code."""
    account = {
        "email": ALI,
        "password": PASSWORD,
        "full_name": "Ali Hassan",
        "phone": "+201000000000",
    }
    client.post("/auth/register", json=account)

    def attempt(password: str = PASSWORD, email: str = ALI) -> int:
        form = {"username": email, "password": password}
        return client.post("/auth/login", data=form).status_code

    return attempt


def saved_attempts() -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(LoginAttempt)) or 0


def make_attempts_older(minutes: int) -> None:
    with SessionLocal() as db:
        earlier = datetime.now(UTC) - timedelta(minutes=minutes)
        db.execute(update(LoginAttempt).values(created_at=earlier))
        db.commit()


def test_five_wrong_passwords_block_even_the_right_one(client, log_in):
    assert [log_in("wrong") for _ in range(5)] == [401] * 5

    form = {"username": ALI, "password": PASSWORD}
    response = client.post("/auth/login", data=form)

    assert response.status_code == 429
    assert response.json()["detail"] == "Too many attempts. Try again in 15 minutes"
    assert response.headers["Retry-After"] == "900"


def test_unknown_email_is_blocked_the_same_way(log_in):
    # Otherwise a 429 would reveal which emails have an account.
    answers = [log_in("wrong", "nobody@example.com") for _ in range(6)]

    assert answers == [401] * 5 + [429]


def test_capital_letters_do_not_avoid_the_limit(log_in):
    emails = ["ali@example.com", "ALI@example.com", "Ali@Example.com"] * 2

    assert [log_in("wrong", email) for email in emails] == [401] * 5 + [429]


def test_other_accounts_are_not_blocked(log_in):
    for _ in range(6):
        log_in("wrong", "nobody@example.com")

    assert log_in() == 200


def test_block_ends_after_15_minutes(log_in):
    for _ in range(5):
        log_in("wrong")
    make_attempts_older(minutes=14)
    assert log_in() == 429

    make_attempts_older(minutes=16)
    assert log_in() == 200


def test_trying_while_blocked_does_not_make_it_longer(log_in):
    for _ in range(5):
        log_in("wrong")
    for _ in range(3):
        assert log_in("wrong") == 429

    assert saved_attempts() == 5


def test_successful_login_starts_the_count_again(log_in):
    for _ in range(4):
        log_in("wrong")
    assert log_in() == 200

    assert saved_attempts() == 0
    assert [log_in("wrong") for _ in range(5)] == [401] * 5


def test_old_attempts_are_deleted(log_in):
    log_in("wrong", "nobody@example.com")
    make_attempts_older(minutes=16)

    log_in()

    assert saved_attempts() == 0


def test_guessing_at_the_same_moment_does_not_avoid_the_limit(log_in):
    with ThreadPoolExecutor(max_workers=10) as pool:
        answers = list(pool.map(log_in, ["wrong"] * 20))

    assert set(answers) <= {401, 429}
    assert answers.count(401) <= 5
