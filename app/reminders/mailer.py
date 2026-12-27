"""Sends emails. Spring equivalent: JavaMailSender."""

import smtplib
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
        server.send_message(message)
