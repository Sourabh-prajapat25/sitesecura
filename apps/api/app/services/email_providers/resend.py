"""
SiteSecura - Resend Production Email Provider
Delivers transactional emails via official Resend Python SDK (resend==2.50.0) with:
- Proper HTTP Idempotency-Key header via `options={"idempotency_key": ...}`
- Explicit credential semantics (empty string never falls back to env)
- Configured HTTP timeout propagation (`EMAIL_TIMEOUT_SECONDS`)
- Synchronized SDK module-state isolation (`_RESEND_SDK_LOCK` + save/restore)
- Structured non-PII Resend tags and sanitized error classification
"""
import re
import time
import logging
import threading
from typing import Dict, Any, Optional, List
from urllib.parse import urlparse
import resend

from app.services.email_providers.base import (
    EmailProvider,
    EmailMessage,
    EmailDeliveryResult,
    redact_email_address,
)
from app.core.config import settings, is_placeholder_or_invalid_resend_key

logger = logging.getLogger(__name__)

# Note on resend==2.50.0 SDK concurrency limitation:
# `resend.request.Request` reads module-level globals (`resend.api_key`,
# `resend.api_url`, `resend.default_http_client`) rather than per-instance
# client state. We synchronize access with an RLock and atomically save/restore
# those module globals around each call so different ResendEmailProvider
# instances cannot leak credentials or timeouts into one another.
_RESEND_SDK_LOCK = threading.RLock()

_TAG_SANITIZE_RE = re.compile(r"[^A-Za-z0-9_-]+")
_EMAIL_IN_LOG_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

_TEMPLATE_CATEGORY_MAP: Dict[str, str] = {
    "welcome": "authentication",
    "ssl_expiry": "monitoring",
    "score_drop": "monitoring",
    "critical_finding": "monitoring",
    "downtime": "monitoring",
    "monitoring_recovery": "monitoring",
    "scan_completion": "monitoring",
    "weekly_digest": "monitoring",
    "team_invitation": "team",
    "contact_internal_alert": "support",
    "support_ticket_ack": "support",
    "support_ticket_internal": "support",
    "support_ticket_public_reply": "support",
    "support_ticket_customer_reply_internal": "support",
    "partner_application_ack": "partner",
    "partner_application_internal": "partner",
    "partner_application_approved": "partner",
    "partner_application_rejected": "partner",
    "partner_invitation": "partner",
    "partner_invitation_test": "partner",
    "partner_activation_confirmation": "partner",
    "partner_referral_customer_confirmation": "partner",
    "partner_referral_customer_confirmed": "partner",
    "partner_referral_attribution_approved": "partner",
    "partner_referral_outcome_update": "partner",
    "partner_referral_partner_status": "partner",
    "partner_commission_first": "partner",
    "partner_commission_recurring": "partner",
    "partner_commission_reversed": "partner",
    "partner_payout_profile_status": "partner",
    "partner_payout_under_review": "partner",
    "partner_payout_approved": "partner",
    "partner_payout_rejected": "partner",
    "partner_payout_processing": "partner",
    "partner_payout_paid": "partner",
    "partner_payout_failed": "partner",
    "billing_subscription_activated": "billing",
    "billing_payment_success": "billing",
    "billing_payment_failed": "billing",
    "billing_renewal_reminder": "billing",
    "billing_subscription_canceled": "billing",
    "billing_refund_processed": "billing",
    "custom": "admin",
}


def _normalize_resend_api_url(raw_url: Optional[str]) -> str:
    """Normalizes `RESEND_API_BASE_URL` (often configured with `/emails` suffix) for `resend.api_url`."""
    candidate = (raw_url or "https://api.resend.com").strip().rstrip("/")
    if candidate.endswith("/emails"):
        candidate = candidate[: -len("/emails")].rstrip("/")
    parsed = urlparse(candidate)
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        return "https://api.resend.com"
    return candidate


def _sanitize_tag_token(value: str, fallback: str = "general") -> str:
    cleaned = _TAG_SANITIZE_RE.sub("_", (value or "").strip()).strip("_-")
    if not cleaned:
        return fallback
    return cleaned[:256]


def _sanitize_error_for_log(exc: BaseException, api_key: Optional[str]) -> str:
    msg = str(exc)
    if api_key:
        msg = msg.replace(api_key, "[REDACTED_KEY]")
    msg = _EMAIL_IN_LOG_RE.sub("[REDACTED_EMAIL]", msg)
    return msg[:200]


class ResendEmailProvider(EmailProvider):
    """
    Production-grade Resend transactional email adapter.
    Uses official Resend Python SDK with Bearer authentication, instance-configured
    HTTP timeouts, SDK `options={"idempotency_key": ...}`, and credential isolation.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        from_email: str = settings.EMAIL_FROM,
        from_name: str = settings.EMAIL_FROM_NAME,
        reply_to: Optional[str] = settings.EMAIL_REPLY_TO,
        timeout_seconds: Optional[float] = None,
        api_base_url: Optional[str] = None,
    ):
        # Explicit empty string / whitespace means explicitly unconfigured — never fall back.
        raw_key = settings.RESEND_API_KEY if api_key is None else api_key
        stripped_key = raw_key.strip() if isinstance(raw_key, str) else ""
        self.api_key: Optional[str] = stripped_key if stripped_key else None

        self.from_email = from_email
        self.from_name = from_name
        self.reply_to = reply_to

        raw_timeout = settings.EMAIL_TIMEOUT_SECONDS if timeout_seconds is None else timeout_seconds
        try:
            timeout_val = float(raw_timeout)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"EMAIL_TIMEOUT_SECONDS must be a positive number (got {raw_timeout!r}).") from exc
        if timeout_val <= 0:
            raise ValueError(f"EMAIL_TIMEOUT_SECONDS must be greater than 0 (got {timeout_val}).")
        self.timeout_seconds: float = timeout_val
        self.api_url: str = _normalize_resend_api_url(api_base_url or settings.RESEND_API_BASE_URL)
        self._http_client = resend.RequestsClient(timeout=int(max(1, round(self.timeout_seconds))))
        # Preserve exact float timeout on RequestsClient if needed by callers/tests
        self._http_client._timeout = self.timeout_seconds

    def _format_sender(self, message: EmailMessage) -> str:
        """Constructs sender header, e.g. 'SiteSecura Security <alerts@sitesecura.com>'."""
        sender = message.from_email or self.from_email
        if "<" in sender:
            return sender
        name = message.from_name or self.from_name
        return f"{name} <{sender}>" if name else sender

    def _build_tags(self, message: EmailMessage) -> List[resend.Tag]:
        """Builds structured non-PII tags conforming to Resend SDK Tag specification."""
        tags_map: Dict[str, str] = {}
        category = _TEMPLATE_CATEGORY_MAP.get(
            (message.template_id or "").lower().strip(),
            "transactional",
        )
        tags_map["category"] = _sanitize_tag_token(category, "transactional")

        if message.template_id:
            tags_map["template"] = _sanitize_tag_token(message.template_id.lower(), "custom")

        env_tag = _sanitize_tag_token(settings.ENVIRONMENT.lower(), "development")
        tags_map["environment"] = env_tag

        if message.tags:
            for item in message.tags:
                name = item.get("name")
                val = item.get("value")
                if name and val:
                    tags_map[_sanitize_tag_token(name)] = _sanitize_tag_token(val)

        return [{"name": k, "value": v} for k, v in list(tags_map.items())[:10]]

    def send(self, message: EmailMessage) -> EmailDeliveryResult:
        start_t = time.perf_counter()

        if not self.api_key:
            return EmailDeliveryResult(
                success=False,
                provider="resend",
                status="failed",
                error_code="MISSING_CREDENTIALS",
                error_message="RESEND_API_KEY is not configured.",
                is_transient=False,
                attempts=1,
                idempotency_key=message.idempotency_key,
            )

        sender = self._format_sender(message)
        params: resend.Emails.SendParams = {
            "from": sender,
            "to": [message.to],
            "subject": message.subject,
            "text": message.text_body,
        }

        if message.html_body:
            params["html"] = message.html_body

        reply_to = message.reply_to or self.reply_to
        if reply_to:
            params["reply_to"] = reply_to

        # Preserve legitimate custom MIME headers only — NEVER place HTTP Idempotency-Key here.
        if message.headers:
            clean_headers = {
                k: v for k, v in message.headers.items()
                if k.lower() != "idempotency-key"
            }
            if clean_headers:
                params["headers"] = clean_headers

        tags = self._build_tags(message)
        if tags:
            params["tags"] = tags

        options: Optional[resend.Emails.SendOptions] = (
            {"idempotency_key": message.idempotency_key}
            if message.idempotency_key
            else None
        )

        masked_to = redact_email_address(message.to)

        try:
            with _RESEND_SDK_LOCK:
                prev_api_key = resend.api_key
                prev_http_client = resend.default_http_client
                prev_api_url = resend.api_url
                try:
                    resend.api_key = self.api_key
                    resend.default_http_client = self._http_client
                    resend.api_url = self.api_url
                    if options is not None:
                        response = resend.Emails.send(params, options=options)
                    else:
                        response = resend.Emails.send(params)
                finally:
                    resend.api_key = prev_api_key
                    resend.default_http_client = prev_http_client
                    resend.api_url = prev_api_url

            latency = int((time.perf_counter() - start_t) * 1000)

            msg_id = None
            if isinstance(response, dict):
                msg_id = response.get("id")
            elif hasattr(response, "id"):
                msg_id = getattr(response, "id")

            logger.info(
                f"[Resend Success] Accepted email to '{masked_to}' | "
                f"Template: '{message.template_id or 'custom'}' | Message ID: '{msg_id}' ({latency}ms)"
            )
            return EmailDeliveryResult(
                success=True,
                provider="resend",
                provider_message_id=msg_id,
                status="provider_accepted",
                latency_ms=latency,
                attempts=1,
                idempotency_key=message.idempotency_key,
            )

        except resend.exceptions.RateLimitError as exc:
            latency = int((time.perf_counter() - start_t) * 1000)
            safe_msg = _sanitize_error_for_log(exc, self.api_key)
            logger.warning(f"[Resend Rate Limit] 429 Rate limit exceeded for '{masked_to}': {safe_msg}")
            return EmailDeliveryResult(
                success=False,
                provider="resend",
                status="failed",
                error_code="RATE_LIMIT_EXCEEDED",
                error_message=safe_msg,
                is_transient=True,
                attempts=1,
                latency_ms=latency,
                idempotency_key=message.idempotency_key,
            )
        except resend.exceptions.InvalidApiKeyError:
            latency = int((time.perf_counter() - start_t) * 1000)
            logger.error("[Resend Auth Error] Authentication failed: invalid or expired Resend API key.")
            return EmailDeliveryResult(
                success=False,
                provider="resend",
                status="failed",
                error_code="AUTHENTICATION_ERROR",
                error_message="Authentication failed: invalid or expired Resend API key.",
                is_transient=False,
                attempts=1,
                latency_ms=latency,
                idempotency_key=message.idempotency_key,
            )
        except (resend.exceptions.ValidationError, resend.exceptions.MissingRequiredFieldsError) as exc:
            latency = int((time.perf_counter() - start_t) * 1000)
            safe_msg = _sanitize_error_for_log(exc, self.api_key)
            logger.error(f"[Resend Validation Error] For '{masked_to}': {safe_msg}")
            return EmailDeliveryResult(
                success=False,
                provider="resend",
                status="failed",
                error_code="VALIDATION_ERROR",
                error_message=safe_msg,
                is_transient=False,
                attempts=1,
                latency_ms=latency,
                idempotency_key=message.idempotency_key,
            )
        except resend.exceptions.ResendError as exc:
            latency = int((time.perf_counter() - start_t) * 1000)
            safe_msg = _sanitize_error_for_log(exc, self.api_key)
            logger.error(f"[Resend API Error] For '{masked_to}': {safe_msg}")
            code = getattr(exc, "code", "RESEND_API_ERROR")
            err_type = str(getattr(exc, "error_type", "")).lower()
            is_transient = (
                "5" in str(code)
                or "server" in safe_msg.lower()
                or "timeout" in safe_msg.lower()
                or "httpclienterror" in err_type
            )
            err_code = "TIMEOUT" if "timeout" in safe_msg.lower() or "timed out" in safe_msg.lower() else (str(code) if code else "RESEND_API_ERROR")
            return EmailDeliveryResult(
                success=False,
                provider="resend",
                status="failed",
                error_code=err_code,
                error_message=safe_msg,
                is_transient=is_transient,
                attempts=1,
                latency_ms=latency,
                idempotency_key=message.idempotency_key,
            )
        except Exception as exc:
            latency = int((time.perf_counter() - start_t) * 1000)
            safe_msg = _sanitize_error_for_log(exc, self.api_key)
            exc_lower = safe_msg.lower()
            is_timeout = "timeout" in exc_lower or "timed out" in exc_lower
            is_network = "connection" in exc_lower or "network" in exc_lower or "request failed" in exc_lower
            is_transient = is_timeout or is_network
            err_code = "TIMEOUT" if is_timeout else ("NETWORK_ERROR" if is_network else "UNEXPECTED_ERROR")
            logger.error(f"[Resend Exception] {type(exc).__name__} for '{masked_to}': {safe_msg}")
            return EmailDeliveryResult(
                success=False,
                provider="resend",
                status="failed",
                error_code=err_code,
                error_message=safe_msg,
                is_transient=is_transient,
                attempts=1,
                latency_ms=latency,
                idempotency_key=message.idempotency_key,
            )

    def health_check(self) -> Dict[str, Any]:
        has_key = bool(self.api_key) and not is_placeholder_or_invalid_resend_key(self.api_key)
        return {
            "provider": "resend",
            "status": "configured" if has_key else "missing_or_placeholder_key",
            "mode": "production" if settings.ENVIRONMENT.lower() in ("production", "prod") else settings.ENVIRONMENT.lower(),
            "api_key_configured": has_key,
            "from_email": self.from_email,
            "timeout_seconds": self.timeout_seconds,
        }
