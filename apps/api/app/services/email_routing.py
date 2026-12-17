"""
SiteSecura - Server-Side Email Sender Identity & Reply-To Policy (EMAIL-12)

Centralizes category-aware sender (`From`) and `Reply-To` selection for all
transactional email templates and plain-text monitoring alerts without accepting
arbitrary frontend/user sender overrides.
"""
import logging
from dataclasses import dataclass
from email.utils import parseaddr
from typing import Dict, Optional

from email_validator import EmailNotValidError, validate_email

from app.core.config import Settings, settings

logger = logging.getLogger(__name__)

VERIFIED_SENDING_DOMAINS = frozenset({"sitesecura.com"})

_INTERNAL_STAFF_TEMPLATES = frozenset(
    {
        "contact_internal_alert",
        "support_ticket_internal",
        "support_ticket_customer_reply_internal",
        "partner_application_internal",
    }
)


@dataclass(frozen=True)
class EmailSenderIdentity:
    """Resolved server-authoritative sender and reply-to routing tuple."""
    sender_category: str
    from_name: str
    from_email: str
    reply_to: Optional[str]
    used_fallback: bool = False
    fallback_reason: Optional[str] = None

    @property
    def formatted_from(self) -> str:
        return f"{self.from_name} <{self.from_email}>" if self.from_name else self.from_email


_TEMPLATE_SENDER_SPECS: Dict[str, tuple[str, str, str, str]] = {
    # Account & onboarding
    "welcome": ("account", "SiteSecura Accounts", "accounts@sitesecura.com", "support@sitesecura.com"),
    "team_invitation": ("account", "SiteSecura Accounts", "accounts@sitesecura.com", "support@sitesecura.com"),
    # Scan & weekly posture reports
    "scan_completion": ("reports", "SiteSecura Reports", "reports@sitesecura.com", "support@sitesecura.com"),
    "weekly_digest": ("reports", "SiteSecura Reports", "reports@sitesecura.com", "support@sitesecura.com"),
    # Security & monitoring alerts
    "ssl_expiry": ("security_alerts", "SiteSecura Security", "alerts@sitesecura.com", "support@sitesecura.com"),
    "score_drop": ("security_alerts", "SiteSecura Security", "alerts@sitesecura.com", "support@sitesecura.com"),
    "critical_finding": ("security_alerts", "SiteSecura Security", "alerts@sitesecura.com", "support@sitesecura.com"),
    "downtime": ("security_alerts", "SiteSecura Security", "alerts@sitesecura.com", "support@sitesecura.com"),
    "monitoring_recovery": ("security_alerts", "SiteSecura Security", "alerts@sitesecura.com", "support@sitesecura.com"),
    # Customer support
    "support_ticket_ack": ("support", "SiteSecura Support", "support@sitesecura.com", "support@sitesecura.com"),
    "support_ticket_public_reply": ("support", "SiteSecura Support", "support@sitesecura.com", "support@sitesecura.com"),
    # Agency Partner Program
    "partner_application_ack": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_application_approved": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_application_rejected": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_invitation": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_invitation_test": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_activation_confirmation": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_referral_customer_confirmation": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_referral_customer_confirmed": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_referral_attribution_approved": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_referral_outcome_update": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_referral_partner_status": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_commission_first": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_commission_recurring": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_commission_reversed": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_payout_profile_status": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_payout_under_review": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_payout_approved": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_payout_rejected": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_payout_processing": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_payout_paid": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    "partner_payout_failed": ("support", "SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com"),
    # Customer Billing (PAY-5)
    "billing_subscription_activated": ("billing", "SiteSecura Billing", "billing@sitesecura.com", "support@sitesecura.com"),
    "billing_payment_success": ("billing", "SiteSecura Billing", "billing@sitesecura.com", "support@sitesecura.com"),
    "billing_payment_failed": ("billing", "SiteSecura Billing", "billing@sitesecura.com", "support@sitesecura.com"),
    "billing_renewal_reminder": ("billing", "SiteSecura Billing", "billing@sitesecura.com", "support@sitesecura.com"),
    "billing_subscription_canceled": ("billing", "SiteSecura Billing", "billing@sitesecura.com", "support@sitesecura.com"),
    "billing_refund_processed": ("billing", "SiteSecura Billing", "billing@sitesecura.com", "support@sitesecura.com"),
}

_CATEGORY_SENDER_SPECS: Dict[str, tuple[str, str, str, str]] = {
    "authentication": ("account", "SiteSecura Accounts", "accounts@sitesecura.com", "support@sitesecura.com"),
    "billing": ("billing", "SiteSecura Billing", "billing@sitesecura.com", "support@sitesecura.com"),
    "team": ("account", "SiteSecura Accounts", "accounts@sitesecura.com", "support@sitesecura.com"),
    "digest": ("reports", "SiteSecura Reports", "reports@sitesecura.com", "support@sitesecura.com"),
    "monitoring": ("security_alerts", "SiteSecura Security", "alerts@sitesecura.com", "support@sitesecura.com"),
    "security": ("security_alerts", "SiteSecura Security", "alerts@sitesecura.com", "support@sitesecura.com"),
    "support": ("support", "SiteSecura Support", "support@sitesecura.com", "support@sitesecura.com"),
}


def _parse_configured_fallback_sender(cfg: Settings) -> tuple[str, str, Optional[str]]:
    raw_from = (cfg.EMAIL_FROM or "").strip()
    parsed_name, parsed_addr = parseaddr(raw_from)
    fallback_addr = (parsed_addr or "alerts@sitesecura.com").strip().lower()
    fallback_name = (parsed_name or cfg.EMAIL_FROM_NAME or "SiteSecura Security").strip()
    try:
        validate_email(fallback_addr, check_deliverability=False)
    except EmailNotValidError:
        fallback_addr = "alerts@sitesecura.com"

    raw_reply = (cfg.EMAIL_REPLY_TO or "").strip() or None
    if raw_reply:
        _, r_addr = parseaddr(raw_reply)
        try:
            validate_email(r_addr or raw_reply, check_deliverability=False)
            raw_reply = (r_addr or raw_reply).strip().lower()
        except EmailNotValidError:
            raw_reply = None

    return fallback_name, fallback_addr, raw_reply


def _extract_domain(email_addr: str) -> str:
    return email_addr.rsplit("@", 1)[1].lower() if "@" in email_addr else ""


def resolve_sender_identity(
    *,
    template_id: Optional[str] = None,
    category: Optional[str] = None,
    alert_type: Optional[str] = None,
    cfg: Optional[Settings] = None,
) -> EmailSenderIdentity:
    """
    Deterministically resolves server-controlled `(From, Reply-To)` for an outbound email.
    Retains configured `EMAIL_FROM` fallback when internal operations mailboxes are
    unverified, when a template is unknown, or when `EMAIL_FROM` points to a non-domain
    sandbox (e.g. `onboarding@resend.dev`).
    """
    active_cfg = cfg or settings
    fallback_name, fallback_addr, fallback_reply = _parse_configured_fallback_sender(active_cfg)
    configured_domain = _extract_domain(fallback_addr)
    verified_domain_active = configured_domain in VERIFIED_SENDING_DOMAINS

    tid = (template_id or "").strip().lower()
    cat = (category or "").strip().lower()
    atype = (alert_type or "").strip().lower()

    # Internal staff alerts remain separated from customer-facing identities;
    # keep verified fallback sender unless an operations inbox is explicitly verified.
    if tid in _INTERNAL_STAFF_TEMPLATES:
        return EmailSenderIdentity(
            sender_category="internal_operations",
            from_name="SiteSecura Operations",
            from_email=fallback_addr,
            reply_to=fallback_reply,
            used_fallback=True,
            fallback_reason="internal_operations_uses_verified_fallback",
        )

    spec = _TEMPLATE_SENDER_SPECS.get(tid)
    if spec is None and atype in ("dns_change", "header_removed"):
        spec = _CATEGORY_SENDER_SPECS["monitoring"]
    if spec is None and not tid and cat in _CATEGORY_SENDER_SPECS:
        spec = _CATEGORY_SENDER_SPECS[cat]

    if spec is None:
        logger.info(
            "email_metric=sender_fallback_used template=%s category=%s reason=unmapped_template",
            tid or "none",
            cat or "none",
        )
        return EmailSenderIdentity(
            sender_category="fallback",
            from_name=fallback_name,
            from_email=fallback_addr,
            reply_to=fallback_reply,
            used_fallback=True,
            fallback_reason="unmapped_template",
        )

    sender_cat, target_name, target_addr, target_reply = spec
    if not verified_domain_active:
        logger.warning(
            "email_metric=sender_fallback_used template=%s configured_domain=%s reason=unverified_configured_domain",
            tid or "none",
            configured_domain or "unknown",
        )
        return EmailSenderIdentity(
            sender_category=sender_cat,
            from_name=fallback_name,
            from_email=fallback_addr,
            reply_to=fallback_reply or target_reply,
            used_fallback=True,
            fallback_reason="configured_sender_domain_not_sitesecura",
        )

    return EmailSenderIdentity(
        sender_category=sender_cat,
        from_name=target_name,
        from_email=target_addr,
        reply_to=target_reply or fallback_reply,
        used_fallback=False,
        fallback_reason=None,
    )
