"""
Email provider abstraction layer.
Swap out SES for SendGrid/Mailgun by implementing the EmailProvider interface.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class EmailMessage:
    to_email: str
    to_name: str | None
    subject: str
    body_html: str
    body_text: str | None
    from_email: str
    reply_to: str | None = None


@dataclass
class SendResult:
    success: bool
    provider_message_id: str | None = None
    error: str | None = None


class EmailProvider(ABC):
    @abstractmethod
    async def send(self, message: EmailMessage) -> SendResult:
        pass


class SESEmailProvider(EmailProvider):
    """AWS SES implementation."""

    def __init__(self, region: str, sender: str):
        self.region = region
        self.sender = sender
        self._client = None

    def _get_client(self):
        if not self._client:
            import boto3
            self._client = boto3.client("ses", region_name=self.region)
        return self._client

    async def send(self, message: EmailMessage) -> SendResult:
        try:
            client = self._get_client()
            destination = message.to_email
            if message.to_name:
                destination = f"{message.to_name} <{message.to_email}>"

            body = {"Html": {"Charset": "UTF-8", "Data": message.body_html}}
            if message.body_text:
                body["Text"] = {"Charset": "UTF-8", "Data": message.body_text}

            response = client.send_email(
                Source=self.sender,
                Destination={"ToAddresses": [destination]},
                Message={
                    "Subject": {"Charset": "UTF-8", "Data": message.subject},
                    "Body": body,
                },
            )
            return SendResult(
                success=True,
                provider_message_id=response["MessageId"]
            )
        except Exception as e:
            logger.error(f"SES send failed: {e}")
            return SendResult(success=False, error=str(e))


class MockEmailProvider(EmailProvider):
    """
    Mock provider for local development and testing.
    Logs emails instead of sending them.
    """

    async def send(self, message: EmailMessage) -> SendResult:
        logger.info(
            f"[MOCK EMAIL] To: {message.to_email} | Subject: {message.subject}"
        )
        # Simulate occasional failure for testing retry logic
        import random
        if random.random() < 0.05:  # 5% failure rate
            return SendResult(success=False, error="Simulated provider failure")

        return SendResult(
            success=True,
            provider_message_id=f"mock-msg-{id(message)}"
        )


def get_email_provider() -> EmailProvider:
    from app.core.config import settings
    if settings.ENVIRONMENT == "production":
        return SESEmailProvider(
            region=settings.AWS_REGION,
            sender=settings.AWS_SES_SENDER,
        )
    return MockEmailProvider()
