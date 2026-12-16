"""Sending email. Locally it prints to the log; on AWS it uses SES (added in Stage 4)."""

import logging
from dataclasses import dataclass
from typing import Protocol

from app.config import get_settings

log = logging.getLogger("proplens.email")


@dataclass
class Email:
    to: str
    subject: str
    body: str


class EmailSender(Protocol):
    def send(self, email: Email) -> None: ...


class ConsoleEmailSender:
    """Prints emails instead of sending them. Safe default for development and tests."""

    def __init__(self) -> None:
        self.sent: list[Email] = []

    def send(self, email: Email) -> None:
        self.sent.append(email)
        log.info("EMAIL to=%s subject=%s\n%s", email.to, email.subject, email.body)


def get_email_sender() -> EmailSender:
    backend = get_settings().email_backend
    if backend == "console":
        return ConsoleEmailSender()
    raise ValueError(f"Unknown EMAIL_BACKEND {backend!r}. The 'ses' backend is added in Stage 4.")
