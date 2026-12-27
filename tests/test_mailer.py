import pytest

from app.core.config import settings
from app.reminders import mailer


@pytest.fixture
def steps(monkeypatch) -> list[str]:
    """Replaces the email server with a fake one that records what happens."""
    recorded: list[str] = []

    class FakeServer:
        def __init__(self, host, port, timeout):
            recorded.append(f"connect {host}:{port}")

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def starttls(self, context):
            recorded.append("encrypt")

        def login(self, user, password):
            recorded.append(f"login {user}")

        def send_message(self, message):
            recorded.append(f"send to {message['To']}")

    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeServer)
    monkeypatch.setattr(settings, "smtp_host", "mail.example.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    return recorded


def test_encrypts_before_logging_in(steps, monkeypatch):
    monkeypatch.setattr(settings, "smtp_user", "clinic")
    monkeypatch.setattr(settings, "smtp_password", "made-up")

    mailer.send_email("ali@example.com", "Hello", "Text")

    # The password must never travel over an unencrypted connection.
    assert steps == [
        "connect mail.example.com:587",
        "encrypt",
        "login clinic",
        "send to ali@example.com",
    ]


def test_no_login_without_a_user(steps, monkeypatch):
    monkeypatch.setattr(settings, "smtp_user", "")

    mailer.send_email("ali@example.com", "Hello", "Text")

    assert steps == ["connect mail.example.com:587", "send to ali@example.com"]
