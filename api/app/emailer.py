"""Sending email. Locally it prints to the log; on AWS it uses Amazon SES."""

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


class SesEmailSender:
    """Sends through Amazon SES. The ECS task role grants ses:SendEmail for the sender identity only.

    New SES accounts start in the sandbox, where mail is delivered only to verified addresses.
    """

    def __init__(self, sender: str, region: str, client=None) -> None:
        if client is None:
            import boto3  # imported lazily so local runs and tests don't need AWS libraries loaded

            client = boto3.client("sesv2", region_name=region)
        self.client = client
        self.sender = sender

    def send(self, email: Email) -> None:
        self.client.send_email(
            FromEmailAddress=self.sender,
            Destination={"ToAddresses": [email.to]},
            Content={
                "Simple": {
                    "Subject": {"Data": email.subject, "Charset": "UTF-8"},
                    "Body": {"Text": {"Data": email.body, "Charset": "UTF-8"}},
                }
            },
        )
        log.info("EMAIL sent via SES to=%s subject=%s", email.to, email.subject)


def get_email_sender() -> EmailSender:
    settings = get_settings()
    if settings.email_backend == "console":
        return ConsoleEmailSender()
    if settings.email_backend == "ses":
        return SesEmailSender(settings.email_from, settings.aws_region)
    raise ValueError(f"Unknown EMAIL_BACKEND {settings.email_backend!r}; use 'console' or 'ses'.")
