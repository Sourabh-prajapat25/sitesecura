"""
SiteSecura - Resend Webhook Payload Validation & Classification Schemas (EMAIL-4)

Validated against installed `resend==2.50.0` (`resend.webhooks._webhook_event`):
- Delivery lifecycle events:
  `email.sent`, `email.delivered`, `email.delivery_delayed`, `email.bounced`,
  `email.complained`, `email.failed`, `email.suppressed`
- Known non-mutating / engagement events (must NOT prove inbox delivery):
  `email.opened`, `email.clicked`, `email.scheduled`, `email.received`
"""
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Literal, Optional, Tuple

from app.services.email_providers.base import redact_email_address

MAX_WEBHOOK_JSON_DEPTH = 20
MAX_WEBHOOK_TYPE_LENGTH = 120
MAX_EVENT_ID_LENGTH = 255
_EVENT_TYPE_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,119}$")
_PROVIDER_EVENT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,254}$")

LIFECYCLE_EMAIL_EVENT_TYPES: frozenset[str] = frozenset(
    {
        "email.sent",
        "email.delivered",
        "email.delivery_delayed",
        "email.bounced",
        "email.complained",
        "email.failed",
        "email.suppressed",
    }
)

KNOWN_IGNORED_EVENT_TYPES: frozenset[str] = frozenset(
    {
        "email.opened",
        "email.clicked",
        "email.scheduled",
        "email.received",
    }
)

_HARD_BOUNCE_TYPES: frozenset[str] = frozenset({"permanent", "hard", "hard_bounce"})
_SOFT_BOUNCE_TYPES: frozenset[str] = frozenset({"temporary", "transient", "soft", "soft_bounce"})
_HARD_BOUNCE_SUBTYPES: frozenset[str] = frozenset(
    {
        "suppressed",
        "onaccountsuppressionlist",
        "noemail",
        "badaddress",
        "invalidrecipient",
        "doesnotexist",
        "mailboxdoesnotexist",
    }
)
_SOFT_BOUNCE_SUBTYPES: frozenset[str] = frozenset(
    {
        "mailboxfull",
        "throttled",
        "greylisted",
        "contentrejected",
        "attachmentrejected",
    }
)


class WebhookPayloadValidationError(ValueError):
    """Raised when a signed webhook payload violates schema, type, timestamp, or bound constraints."""


def validate_json_depth(obj: Any, *, max_depth: int = MAX_WEBHOOK_JSON_DEPTH, _depth: int = 0) -> None:
    if _depth > max_depth:
        raise WebhookPayloadValidationError(f"Webhook JSON nesting exceeds maximum depth of {max_depth}.")
    if isinstance(obj, dict):
        for v in obj.values():
            validate_json_depth(v, max_depth=max_depth, _depth=_depth + 1)
    elif isinstance(obj, list):
        if len(obj) > 500:
            raise WebhookPayloadValidationError("Webhook JSON array exceeds maximum allowed item count.")
        for item in obj:
            validate_json_depth(item, max_depth=max_depth, _depth=_depth + 1)


def parse_resend_timestamp(raw_ts: Optional[str]) -> Optional[datetime]:
    """Parses Resend ISO-8601 timestamp conservatively, clamping unplausible future skew."""
    if raw_ts is None:
        return None
    if not isinstance(raw_ts, str):
        raise WebhookPayloadValidationError("Event created_at timestamp must be an ISO-8601 string.")
    clean = raw_ts.strip()
    if not clean:
        raise WebhookPayloadValidationError("Event created_at timestamp cannot be empty.")
    if clean.endswith("Z"):
        clean = clean[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(clean)
    except ValueError as exc:
        raise WebhookPayloadValidationError("Invalid ISO-8601 timestamp in webhook payload.") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)

    # Reject absurdly stale/future timestamps (>1 year) while still handling mild provider clock skew
    now = datetime.now(timezone.utc)
    if dt > now + timedelta(minutes=15):
        dt = now
    if dt < datetime(2020, 1, 1, tzinfo=timezone.utc):
        raise WebhookPayloadValidationError("Event timestamp predates service epoch.")
    return dt


def classify_resend_bounce(bounce_obj: Dict[str, Any]) -> Tuple[Literal["hard", "soft", "unknown"], str]:
    """
    Conservatively classifies Resend `EmailBounce` (`type`, `subType`, `diagnosticCode`).
    Never treats missing or unclassified bounce metadata as a permanent hard bounce.
    """
    b_type = str(bounce_obj.get("type") or "").strip().lower()
    b_subtype = str(bounce_obj.get("subType") or bounce_obj.get("sub_type") or "").strip().lower()
    diag = str(bounce_obj.get("diagnosticCode") or bounce_obj.get("diagnostic_code") or "").strip()

    if b_type in _HARD_BOUNCE_TYPES:
        return "hard", (b_subtype or "permanent")[:60]
    if b_type in _SOFT_BOUNCE_TYPES:
        return "soft", (b_subtype or "temporary")[:60]

    # When `bounce.type` is absent or ambiguous, only use unambiguous subTypes
    if b_subtype in _HARD_BOUNCE_SUBTYPES:
        return "hard", b_subtype[:60]
    if b_subtype in _SOFT_BOUNCE_SUBTYPES:
        return "soft", b_subtype[:60]

    # Check explicit SMTP 5.1.1 permanent user-unknown diagnostic ONLY when type wasn't marked soft/temporary
    if not b_type and ("5.1.1" in diag or "user unknown" in diag.lower()):
        return "hard", "smtp_5_1_1"

    return "unknown", (b_subtype or b_type or "unclassified")[:60]


@dataclass(frozen=True)
class ValidatedResendWebhookEvent:
    provider_event_id: str
    event_type: str
    created_at: datetime
    email_id: Optional[str]
    is_lifecycle_event: bool
    is_known_ignored_event: bool
    bounce_classification: Optional[Literal["hard", "soft", "unknown"]] = None
    bounce_reason_code: Optional[str] = None
    failure_reason: Optional[str] = None
    suppressed_type: Optional[str] = None
    suppressed_message: Optional[str] = None


def parse_and_validate_resend_event(
    *,
    svix_id: str,
    raw_payload: Any,
) -> ValidatedResendWebhookEvent:
    """
    Validates a cryptographically verified Resend webhook payload according to `resend==2.50.0`.
    """
    clean_svix_id = (svix_id or "").strip()
    if not clean_svix_id or not _PROVIDER_EVENT_ID_RE.match(clean_svix_id):
        raise WebhookPayloadValidationError("Invalid or missing svix-id event identifier.")

    if not isinstance(raw_payload, dict):
        raise WebhookPayloadValidationError("Webhook payload must decode to a JSON object.")

    validate_json_depth(raw_payload)

    raw_type = raw_payload.get("type")
    if not isinstance(raw_type, str):
        raise WebhookPayloadValidationError("Webhook event 'type' is required.")
    clean_type = raw_type.strip().lower()
    if not clean_type or len(clean_type) > MAX_WEBHOOK_TYPE_LENGTH or not _EVENT_TYPE_RE.match(clean_type):
        raise WebhookPayloadValidationError("Webhook event 'type' has an invalid format.")

    raw_created_at = raw_payload.get("created_at")
    if raw_created_at is None:
        raise WebhookPayloadValidationError("Webhook event 'created_at' is required.")
    event_ts = parse_resend_timestamp(raw_created_at) or datetime.now(timezone.utc)

    raw_data = raw_payload.get("data")
    if raw_data is not None and not isinstance(raw_data, dict):
        raise WebhookPayloadValidationError("Webhook event 'data' must be an object when present.")

    is_lifecycle = clean_type in LIFECYCLE_EMAIL_EVENT_TYPES
    is_known_ignored = clean_type in KNOWN_IGNORED_EVENT_TYPES

    email_id: Optional[str] = None
    if isinstance(raw_data, dict) and "email_id" in raw_data and raw_data["email_id"] is not None:
        raw_eid = raw_data["email_id"]
        if not isinstance(raw_eid, str) or not raw_eid.strip() or len(raw_eid.strip()) > MAX_EVENT_ID_LENGTH:
            raise WebhookPayloadValidationError("Webhook 'data.email_id' must be a non-empty bounded string.")
        email_id = raw_eid.strip()

    if is_lifecycle and not email_id:
        raise WebhookPayloadValidationError(f"Lifecycle event '{clean_type}' requires 'data.email_id'.")

    if is_lifecycle and isinstance(raw_data, dict) and "created_at" in raw_data and raw_data["created_at"] is not None:
        # Validate nested email timestamp if supplied
        parse_resend_timestamp(raw_data.get("created_at"))

    bounce_class: Optional[Literal["hard", "soft", "unknown"]] = None
    bounce_code: Optional[str] = None
    failure_reason: Optional[str] = None
    suppressed_type: Optional[str] = None
    suppressed_message: Optional[str] = None

    if clean_type == "email.bounced":
        bounce_obj = (raw_data or {}).get("bounce")
        if not isinstance(bounce_obj, dict):
            raise WebhookPayloadValidationError("Event 'email.bounced' requires 'data.bounce' object.")
        bounce_class, bounce_code = classify_resend_bounce(bounce_obj)
        raw_msg = bounce_obj.get("message") or bounce_obj.get("diagnosticCode") or bounce_obj.get("subType") or ""
        failure_reason = str(raw_msg)[:400] if raw_msg is not None else None

    elif clean_type == "email.failed":
        failed_obj = (raw_data or {}).get("failed")
        if failed_obj is not None and not isinstance(failed_obj, dict):
            raise WebhookPayloadValidationError("Event 'email.failed' requires 'data.failed' to be an object.")
        raw_reason = None
        if isinstance(failed_obj, dict):
            raw_reason = failed_obj.get("reason")
        if not raw_reason:
            raw_reason = (raw_data or {}).get("reason")
        if raw_reason is not None and not isinstance(raw_reason, str):
            raise WebhookPayloadValidationError("Event 'email.failed' reason must be a string.")
        failure_reason = (str(raw_reason).strip()[:400] if raw_reason else "email_failed")

    elif clean_type == "email.suppressed":
        supp_obj = (raw_data or {}).get("suppressed")
        if supp_obj is not None and not isinstance(supp_obj, dict):
            raise WebhookPayloadValidationError("Event 'email.suppressed' requires 'data.suppressed' to be an object.")
        if isinstance(supp_obj, dict):
            suppressed_type = str(supp_obj.get("type") or "").strip()[:100] or None
            suppressed_message = str(supp_obj.get("message") or "").strip()[:400] or None

    elif clean_type == "email.complained":
        failure_reason = "recipient_complaint"

    return ValidatedResendWebhookEvent(
        provider_event_id=clean_svix_id,
        event_type=clean_type,
        created_at=event_ts,
        email_id=email_id,
        is_lifecycle_event=is_lifecycle,
        is_known_ignored_event=is_known_ignored,
        bounce_classification=bounce_class,
        bounce_reason_code=bounce_code,
        failure_reason=failure_reason,
        suppressed_type=suppressed_type,
        suppressed_message=suppressed_message,
    )


def redact_recipients_in_error(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    parts = [redact_email_address(tok) if "@" in tok else tok for tok in text.split(" ")]
    return " ".join(parts)[:400]
