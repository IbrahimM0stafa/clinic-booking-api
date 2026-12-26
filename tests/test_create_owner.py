import pytest
from sqlalchemy import func, select

from app.auth import create_owner
from app.auth.models import User
from app.core.database import SessionLocal


def answer(monkeypatch, *answers: str, password: str) -> None:
    """Types the answers for the command, in order."""
    remaining = iter(answers)
    monkeypatch.setattr("builtins.input", lambda _: next(remaining))
    monkeypatch.setattr(create_owner, "getpass", lambda _: password)


def test_command_creates_a_platform_owner(client, monkeypatch):
    answer(
        monkeypatch, "owner@example.com", "Owner", "+201000000000", password="a" * 12
    )

    create_owner.main()

    login = client.post(
        "/auth/login", data={"username": "owner@example.com", "password": "a" * 12}
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get("/auth/me", headers=headers).json()["role"] == "platform_owner"


def test_command_refuses_bad_input_without_showing_the_password(
    client, monkeypatch, capsys
):
    answer(
        monkeypatch, "owner@example.com", "Owner", "+201000000000", password="secret"
    )

    with pytest.raises(SystemExit) as error:
        create_owner.main()

    assert "password" in str(error.value)
    assert "secret" not in str(error.value) + capsys.readouterr().out
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(User)) == 0
