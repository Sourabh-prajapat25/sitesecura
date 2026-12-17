"""
SiteSecura - Console Email Provider
Logs sanitized transactional email summaries to logger/stdout without network calls.
Strictly restricted to local development/testing — never active in production.
"""
import re
import time
import logging
from typing import Dict, Any
from app.services.email_providers.base import (
    EmailProvider,
    EmailMessage,
    EmailDeliveryResult,
    redact_email_address,
)
from app.core.config import settings

logger = logging.getLogger(__name__)

_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_TOKEN_RE = re.compile(r"(?:token|code|key|secret|oobCode)=[^\s&]+", re.IGNORECASE)
_PREVIEW_LIMIT = 160


def _sanitize_body_preview(text_body: str) -> str:
    """Redacts URLs/tokens and truncates body text so secrets never enter console logs."""
    cleaned = _URL_RE.sub("[REDACTED_URL]", text_body or "")
    cleaned = _TOKEN_RE.sub("[REDACTED_CREDENTIAL]", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > _PREVIEW_LIMIT:
        return cleaned[:_PREVIEW_LIMIT] + "... [truncated]"
    return cleaned


class ConsoleEmailProvider(EmailProvider):
    """Local development email provider that logs redacted email summaries safely."""

    def __init__(self, from_email: str = settings.EMAIL_FROM):
        self.from_email = from_email

    def send(self, message: EmailMessage) -> EmailDeliveryResult:
        start_t = time.perf_counter()
        sender = message.from_email or self.from_email
        masked_to = redact_email_address(message.to)
        masked_reply = redact_email_address(message.reply_to) if message.reply_to else "None"
        preview = _sanitize_body_preview(message.text_body)

        logger.info(
            "\n"
            "==================== [SITESECURA TRANSACTIONAL EMAIL] ====================\n"
            f"PROVIDER:    CONSOLE (Local Development Mode)\n"
            f"TO:          {masked_to}\n"
            f"FROM:        {sender}\n"
            f"REPLY-TO:    {masked_reply}\n"
            f"SUBJECT:     {message.subject}\n"
            f"TEMPLATE:    {message.template_id or 'None'}\n"
            f"IDEMPOTENCY: {message.idempotency_key or 'None'}\n"
            f"PREVIEW:     {preview}\n"
            "=========================================================================="
        )

        latency = int((time.perf_counter() - start_t) * 1000)
        return EmailDeliveryResult(
            success=True,
            provider="console",
            provider_message_id=f"console_{int(time.time() * 1000)}",
            status="captured",
            latency_ms=latency,
            idempotency_key=message.idempotency_key,
        )

    def health_check(self) -> Dict[str, Any]:
        return {
            "provider": "console",
            "status": "healthy",
            "mode": "development",
            "from_email": self.from_email,
        }
