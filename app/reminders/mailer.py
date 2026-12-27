"""Sends emails. Spring equivalent: JavaMailSender."""

import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import settings


def send_email(to: str, subject: str, text: str) -> None:
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    # The timeout stops a silent email server from blocking the worker forever.
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
        if settings.smtp_user:
            # Encrypt first, so the password is never sent in the open.
            server.starttls(context=ssl.create_default_context())
            server.login(settings.smtp_user, settings.smtp_password)
        server.send_message(message)
