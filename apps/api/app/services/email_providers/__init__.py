"""
SiteSecura - Email Providers Package
Exports normalized interfaces and Resend email provider with development/testing doubles.
Production strictly uses Resend transactional delivery; ConsoleEmailProvider is restricted
to explicit development/test opt-in and never selectable in production.
"""
import logging
from typing import Optional
from app.services.email_providers.base import EmailProvider, EmailMessage, EmailDeliveryResult
from app.services.email_providers.resend import ResendEmailProvider
from app.services.email_providers.fake import FakeEmailProvider
from app.services.email_providers.console import ConsoleEmailProvider
from app.core.config import settings

logger = logging.getLogger(__name__)

_active_provider: Optional[EmailProvider] = None
_DEV_ENVIRONMENTS = ("development", "dev", "local", "test")


def get_email_provider(force_provider: Optional[str] = None) -> EmailProvider:
    """
    Returns the active EmailProvider.
    In production, always resolves to ResendEmailProvider (unless an explicit
    in-memory test double was injected via `set_email_provider()`).
    In non-production environments, `force_provider` or explicit `EMAIL_PROVIDER`
    ("console" / "fake") may select local development providers safely.
    """
    global _active_provider
    if _active_provider is not None and not force_provider:
        return _active_provider

    is_prod = settings.ENVIRONMENT.lower() in ("production", "prod")
    requested = (force_provider or getattr(settings, "EMAIL_PROVIDER", None) or "resend").strip().lower()

    if force_provider == "fake":
        return FakeEmailProvider()

    if requested == "fake" and not is_prod:
        return FakeEmailProvider()

    if requested == "console":
        if is_prod or settings.ENVIRONMENT.lower() not in _DEV_ENVIRONMENTS:
            raise ValueError("ConsoleEmailProvider is strictly prohibited outside local development/test environments.")
        return ConsoleEmailProvider()

    # Default / Production delivery: Resend-only
    provider = ResendEmailProvider()

    if not force_provider:
        _active_provider = provider
    return provider


def set_email_provider(provider: Optional[EmailProvider]):
    """Testing hook to explicitly inject an in-memory email provider double during tests."""
    global _active_provider
    _active_provider = provider


__all__ = [
    "EmailProvider",
    "EmailMessage",
    "EmailDeliveryResult",
    "ResendEmailProvider",
    "FakeEmailProvider",
    "ConsoleEmailProvider",
    "get_email_provider",
    "set_email_provider",
]
