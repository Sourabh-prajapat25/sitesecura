"""
SiteSecura - Repositories Package
Provides persistence and transactional state management abstractions.
"""
from app.repositories.email_ledger import (
    EmailLedgerTransitionError,
    EmailPrivacyConfigError,
    EmailTenantAccessError,
    ALLOWED_DELIVERY_TRANSITIONS,
    build_email_idempotency_key,
    compute_email_hmac_hash,
    compute_payload_hash,
    evaluate_delivery_transition,
    minimize_webhook_payload,
    normalize_email,
    EmailDeliveryRepository,
    EmailSuppressionRepository,
    EmailWebhookEventRepository,
)

__all__ = [
    "EmailLedgerTransitionError",
    "EmailPrivacyConfigError",
    "EmailTenantAccessError",
    "ALLOWED_DELIVERY_TRANSITIONS",
    "build_email_idempotency_key",
    "compute_email_hmac_hash",
    "compute_payload_hash",
    "evaluate_delivery_transition",
    "minimize_webhook_payload",
    "normalize_email",
    "EmailDeliveryRepository",
    "EmailSuppressionRepository",
    "EmailWebhookEventRepository",
]
