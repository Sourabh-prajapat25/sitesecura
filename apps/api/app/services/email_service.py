"""
SiteSecura - Centralized Transactional Email Service
Provides unified application-facing email operations, template rendering, provider delegation,
and strict multi-provider error handling.
"""
import logging
from typing import Optional, Dict, Any, List

from app.services.email_providers.base import (
    EmailMessage,
    EmailDeliveryResult,
    EmailProvider,
    redact_email_address,
)
from app.services.email_providers import get_email_provider
from app.services.email_routing import resolve_sender_identity
from app.services.email_templates import (
    render_welcome_email,
    render_ssl_expiry_alert,
    render_score_drop_alert,
    render_critical_finding_alert,
    render_downtime_alert,
    render_monitoring_recovery_alert,
    render_scan_completed_notification,
    render_weekly_digest,
    render_team_invitation_email,
    render_contact_internal_alert,
    render_support_ticket_acknowledgement,
    render_support_ticket_internal_alert,
    render_support_ticket_public_reply_email,
    render_support_ticket_customer_reply_internal_alert,
    render_partner_application_acknowledgement,
    render_partner_application_internal_alert,
    render_partner_application_approved_email,
    render_partner_application_rejected_email,
    render_partner_invitation_email,
    render_partner_activation_confirmation_email,
    render_partner_referral_customer_confirmation_email,
    render_partner_referral_customer_confirmed_email,
    render_partner_referral_attribution_approved_email,
    render_partner_referral_outcome_update_email,
    render_partner_referral_partner_status_email,
    render_partner_commission_first_email,
    render_partner_commission_recurring_email,
    render_partner_commission_reversed_email,
    render_partner_payout_profile_status_email,
    render_partner_payout_under_review_email,
    render_partner_payout_approved_email,
    render_partner_payout_rejected_email,
    render_partner_payout_processing_email,
    render_partner_payout_paid_email,
    render_partner_payout_failed_email,
    render_billing_subscription_activated_email,
    render_billing_payment_success_email,
    render_billing_payment_failed_email,
    render_billing_renewal_reminder_email,
    render_billing_subscription_canceled_email,
    render_billing_refund_processed_email,
)
from app.core.config import settings

logger = logging.getLogger(__name__)


class EmailService:
    """Centralized email application service encapsulating provider selection and template dispatch."""

    def __init__(self, provider: Optional[EmailProvider] = None):
        self._provider = provider

    @property
    def provider(self) -> EmailProvider:
        if self._provider is None:
            return get_email_provider()
        return self._provider

    def send_message(self, message: EmailMessage) -> EmailDeliveryResult:
        """Core delivery method delegating validated message to the configured provider."""
        try:
            return self.provider.send(message)
        except Exception as exc:
            logger.error(
                f"[EmailService Error] Delivery failed to '{redact_email_address(message.to)}': {type(exc).__name__}"
            )
            return EmailDeliveryResult(
                success=False,
                provider="unknown",
                status="failed",
                error_code="DELIVERY_DISPATCH_EXCEPTION",
                error_message=str(exc)[:200],
                is_transient=False,
                attempts=1,
                idempotency_key=message.idempotency_key,
            )

    def send_email(
        self,
        to_email: str,
        subject: str,
        text_content: str,
        html_content: Optional[str] = None,
        reply_to: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
        tags: Optional[List[Dict[str, str]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        template_id: Optional[str] = None,
    ) -> bool:
        """
        Backward-compatible plain/HTML email dispatcher.
        Returns True on successful delivery or capture, False on error.
        """
        try:
            sender_identity = resolve_sender_identity(template_id=template_id)
            msg = EmailMessage(
                to=to_email,
                subject=subject,
                text_body=text_content,
                html_body=html_content,
                from_email=sender_identity.from_email,
                from_name=sender_identity.from_name,
                reply_to=reply_to or sender_identity.reply_to,
                idempotency_key=idempotency_key,
                headers=headers,
                tags=tags,
                metadata=metadata,
                template_id=template_id,
            )
            result = self.send_message(msg)
            return result.success
        except Exception as exc:
            logger.error(
                f"[EmailService Error] Validation or dispatch error for '{redact_email_address(to_email)}': {type(exc).__name__}"
            )
            return False

    def send_template_email(
        self,
        to_email: str,
        template_id: str,
        template_context: Dict[str, Any],
        reply_to: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        subject_prefix: Optional[str] = None,
    ) -> EmailDeliveryResult:
        """Renders registered template and delivers via configured provider."""
        tid = (template_id or "").lower().strip()

        if tid == "welcome":
            subj, html, text = render_welcome_email(
                user_name=template_context.get("user_name")
            )
        elif tid == "ssl_expiry":
            subj, html, text = render_ssl_expiry_alert(
                domain=template_context.get("domain", "example.com"),
                days_remaining=int(template_context.get("days_remaining", 0)),
            )
        elif tid == "score_drop":
            subj, html, text = render_score_drop_alert(
                domain=template_context.get("domain", "example.com"),
                previous_score=int(template_context.get("previous_score", 100)),
                current_score=int(template_context.get("current_score", 0)),
                website_id=template_context.get("website_id"),
            )
        elif tid == "critical_finding":
            subj, html, text = render_critical_finding_alert(
                domain=template_context.get("domain", "example.com"),
                finding_title=template_context.get("finding_title", "Security Finding"),
                severity=template_context.get("severity", "critical"),
                summary=template_context.get("summary", ""),
                scan_id=template_context.get("scan_id"),
            )
        elif tid == "downtime":
            subj, html, text = render_downtime_alert(
                domain=template_context.get("domain", "example.com"),
                error_details=template_context.get("error_details", "Connection timeout"),
                status_code=template_context.get("status_code"),
            )
        elif tid == "scan_completion":
            subj, html, text = render_scan_completed_notification(
                domain=template_context.get("domain", "example.com"),
                score=int(template_context.get("score", 0)),
                risk_level=template_context.get("risk_level", "Medium Risk"),
                scan_id=str(template_context.get("scan_id", "")),
                passed_checks=int(template_context.get("passed_checks", 0)),
                total_checks=int(template_context.get("total_checks", 0)),
            )
        elif tid == "weekly_digest":
            subj, html, text = render_weekly_digest(
                organization_name=template_context.get("organization_name", "Organization"),
                website_summaries=template_context.get("website_summaries", []),
                period_label=template_context.get("period_label", "Last 7 Days"),
            )
        elif tid == "contact_internal_alert":
            subj, html, text = render_contact_internal_alert(
                sender_name=template_context.get("sender_name", "Visitor"),
                sender_email=template_context.get("sender_email", ""),
                inquiry_subject=template_context.get("inquiry_subject", "Contact Inquiry"),
                message_text=template_context.get("message_text", ""),
                contact_id=template_context.get("contact_id"),
            )
        elif tid == "support_ticket_ack":
            subj, html, text = render_support_ticket_acknowledgement(
                user_name=template_context.get("user_name"),
                ticket_ref=str(template_context.get("ticket_ref", "")),
                ticket_subject=template_context.get("ticket_subject", "Support Request"),
                priority=template_context.get("priority", "normal"),
            )
        elif tid == "support_ticket_internal":
            subj, html, text = render_support_ticket_internal_alert(
                organization_name=template_context.get("organization_name", "Workspace"),
                ticket_ref=str(template_context.get("ticket_ref", "")),
                ticket_subject=template_context.get("ticket_subject", "Support Ticket"),
                message_text=template_context.get("message_text", ""),
                priority=template_context.get("priority", "normal"),
            )
        elif tid == "monitoring_recovery":
            subj, html, text = render_monitoring_recovery_alert(
                domain=template_context.get("domain", "example.com"),
                incident_duration_label=template_context.get("incident_duration_label", "a brief period"),
                recovery_summary=template_context.get("recovery_summary", "Service checks succeeded."),
                website_id=template_context.get("website_id"),
            )
        elif tid == "team_invitation":
            subj, html, text = render_team_invitation_email(
                organization_name=template_context.get("organization_name", "Workspace"),
                inviter_name=template_context.get("inviter_name", "A team administrator"),
                role=template_context.get("role", "member"),
                accept_url=template_context.get("accept_url", ""),
                expires_hours=int(template_context.get("expires_hours", 72)),
            )
        elif tid == "support_ticket_public_reply":
            subj, html, text = render_support_ticket_public_reply_email(
                user_name=template_context.get("user_name"),
                ticket_ref=str(template_context.get("ticket_ref", "")),
                ticket_subject=template_context.get("ticket_subject", "Support Ticket"),
                reply_body=template_context.get("reply_body", ""),
                responder_name=template_context.get("responder_name"),
            )
        elif tid == "support_ticket_customer_reply_internal":
            subj, html, text = render_support_ticket_customer_reply_internal_alert(
                organization_name=template_context.get("organization_name", "Workspace"),
                ticket_ref=str(template_context.get("ticket_ref", "")),
                ticket_subject=template_context.get("ticket_subject", "Support Ticket"),
                reply_body=template_context.get("reply_body", ""),
                customer_name=template_context.get("customer_name"),
            )
        elif tid == "partner_application_ack":
            subj, html, text = render_partner_application_acknowledgement(
                full_name=str(template_context.get("full_name", "Applicant")),
                application_reference=str(template_context.get("application_reference", "")),
            )
        elif tid == "partner_application_internal":
            subj, html, text = render_partner_application_internal_alert(
                full_name=str(template_context.get("full_name", "")),
                business_name=str(template_context.get("business_name", "Partner Applicant")),
                business_email=str(template_context.get("business_email", "")),
                country=str(template_context.get("country", "")),
                business_type=str(template_context.get("business_type", "")),
                client_website_count=str(template_context.get("client_website_count", "")),
                application_reference=str(template_context.get("application_reference", "")),
                submitted_at=str(template_context.get("submitted_at", "")),
                website_url=template_context.get("website_url"),
                business_description=str(template_context.get("business_description") or ""),
                partnership_interests=template_context.get("partnership_interests"),
            )
        elif tid == "partner_application_approved":
            subj, html, text = render_partner_application_approved_email(
                full_name=str(template_context.get("full_name", "Applicant")),
                application_reference=str(template_context.get("application_reference", "")),
            )
        elif tid == "partner_application_rejected":
            subj, html, text = render_partner_application_rejected_email(
                full_name=str(template_context.get("full_name", "Applicant")),
                application_reference=str(template_context.get("application_reference", "")),
            )
        elif tid in ("partner_invitation", "partner_invitation_test"):
            subj, html, text = render_partner_invitation_email(
                full_name=str(template_context.get("full_name", "Partner Applicant")),
                application_reference=str(template_context.get("application_reference", "")),
                expires_at=str(template_context.get("expires_at", "")),
                accept_url=str(template_context.get("accept_url", "")),
                business_name=template_context.get("business_name"),
                applicant_email=template_context.get("applicant_email"),
                support_email=template_context.get("support_email"),
                is_test_preview=(tid == "partner_invitation_test" or bool(template_context.get("is_test_preview"))),
            )
        elif tid == "partner_activation_confirmation":
            subj, html, text = render_partner_activation_confirmation_email(
                full_name=str(template_context.get("full_name", "Partner")),
                business_name=str(template_context.get("business_name", "Partner Business")),
                partner_reference=str(template_context.get("partner_reference", "")),
            )
        elif tid == "partner_referral_customer_confirmation":
            subj, html, text = render_partner_referral_customer_confirmation_email(
                partner_business_name=str(template_context.get("partner_business_name", "SiteSecura Partner")),
                customer_business_name=str(template_context.get("customer_business_name", "Your Business")),
                submitted_website_domain=str(template_context.get("submitted_website_domain", "")),
                referral_reference=str(template_context.get("referral_reference", "")),
                expires_at=str(template_context.get("expires_at", "")),
                confirm_url=str(template_context.get("confirm_url", "")),
                customer_contact_name=template_context.get("customer_contact_name"),
            )
        elif tid == "partner_referral_customer_confirmed":
            subj, html, text = render_partner_referral_customer_confirmed_email(
                referral_reference=str(template_context.get("referral_reference", "")),
                customer_business_name=str(template_context.get("customer_business_name", "Your Business")),
                partner_business_name=str(template_context.get("partner_business_name", "SiteSecura Partner")),
            )
        elif tid == "partner_referral_attribution_approved":
            subj, html, text = render_partner_referral_attribution_approved_email(
                referral_reference=str(template_context.get("referral_reference", "")),
                customer_business_name=str(template_context.get("customer_business_name", "Your Business")),
                partner_business_name=str(template_context.get("partner_business_name", "SiteSecura Partner")),
                organization_name=str(template_context.get("organization_name", "")),
            )
        elif tid == "partner_referral_outcome_update":
            subj, html, text = render_partner_referral_outcome_update_email(
                referral_reference=str(template_context.get("referral_reference", "")),
                customer_business_name=str(template_context.get("customer_business_name", "Your Business")),
                outcome=str(template_context.get("outcome", "closed")),
            )
        elif tid == "partner_referral_partner_status":
            subj, html, text = render_partner_referral_partner_status_email(
                partner_name=str(template_context.get("partner_name", "Partner")),
                referral_reference=str(template_context.get("referral_reference", "")),
                customer_business_name=str(template_context.get("customer_business_name", "Client")),
                new_status=str(template_context.get("new_status", "")),
                safe_reason=template_context.get("safe_reason"),
            )
        elif tid == "partner_commission_first":
            subj, html, text = render_partner_commission_first_email(
                partner_name=str(template_context.get("partner_name", "Partner")),
                entry_reference=str(template_context.get("entry_reference", "")),
                customer_organization_name=str(template_context.get("customer_organization_name", "Customer Organization")),
                eligible_amount_display=str(template_context.get("eligible_amount_display", "$0.00")),
                commission_amount_display=str(template_context.get("commission_amount_display", "$0.00")),
                commission_rate_percent=str(template_context.get("commission_rate_percent", "50%")),
                currency=str(template_context.get("currency", "USD")),
                status_label=str(template_context.get("status_label", "pending")),
            )
        elif tid == "partner_commission_recurring":
            subj, html, text = render_partner_commission_recurring_email(
                partner_name=str(template_context.get("partner_name", "Partner")),
                entry_reference=str(template_context.get("entry_reference", "")),
                customer_organization_name=str(template_context.get("customer_organization_name", "Customer Organization")),
                eligible_amount_display=str(template_context.get("eligible_amount_display", "$0.00")),
                commission_amount_display=str(template_context.get("commission_amount_display", "$0.00")),
                commission_rate_percent=str(template_context.get("commission_rate_percent", "20%")),
                currency=str(template_context.get("currency", "USD")),
                status_label=str(template_context.get("status_label", "pending")),
            )
        elif tid == "partner_commission_reversed":
            subj, html, text = render_partner_commission_reversed_email(
                partner_name=str(template_context.get("partner_name", "Partner")),
                entry_reference=str(template_context.get("entry_reference", "")),
                original_entry_reference=str(template_context.get("original_entry_reference", "")),
                customer_organization_name=str(template_context.get("customer_organization_name", "Customer Organization")),
                reversal_type_label=str(template_context.get("reversal_type_label", "Refund Reversal")),
                commission_amount_display=str(template_context.get("commission_amount_display", "-$0.00")),
                currency=str(template_context.get("currency", "USD")),
                reason_summary=str(template_context.get("reason_summary", "Commission reversal recorded.")),
            )
        elif tid == "partner_payout_profile_status":
            subj, html, text = render_partner_payout_profile_status_email(
                partner_name=str(template_context.get("partner_name", "Partner")),
                profile_reference=str(template_context.get("profile_reference", "")),
                masked_destination=str(template_context.get("masked_destination", "")),
                new_status=str(template_context.get("new_status", "pending_review")),
                safe_notes=str(template_context.get("safe_notes", "")),
            )
        elif tid == "partner_payout_under_review":
            subj, html, text = render_partner_payout_under_review_email(
                partner_name=str(template_context.get("partner_name", "Partner")),
                payout_reference=str(template_context.get("payout_reference", "")),
                payout_amount_display=str(template_context.get("payout_amount_display", "$0.00")),
                currency=str(template_context.get("currency", "USD")),
                masked_destination=str(template_context.get("masked_destination", "")),
                period_label=str(template_context.get("period_label", "")),
            )
        elif tid == "partner_payout_approved":
            subj, html, text = render_partner_payout_approved_email(
                partner_name=str(template_context.get("partner_name", "Partner")),
                payout_reference=str(template_context.get("payout_reference", "")),
                payout_amount_display=str(template_context.get("payout_amount_display", "$0.00")),
                currency=str(template_context.get("currency", "USD")),
                masked_destination=str(template_context.get("masked_destination", "")),
            )
        elif tid == "partner_payout_rejected":
            subj, html, text = render_partner_payout_rejected_email(
                partner_name=str(template_context.get("partner_name", "Partner")),
                payout_reference=str(template_context.get("payout_reference", "")),
                payout_amount_display=str(template_context.get("payout_amount_display", "$0.00")),
                currency=str(template_context.get("currency", "USD")),
                reason_summary=str(template_context.get("reason_summary", "")),
            )
        elif tid == "partner_payout_processing":
            subj, html, text = render_partner_payout_processing_email(
                partner_name=str(template_context.get("partner_name", "Partner")),
                payout_reference=str(template_context.get("payout_reference", "")),
                payout_amount_display=str(template_context.get("payout_amount_display", "$0.00")),
                currency=str(template_context.get("currency", "USD")),
                masked_destination=str(template_context.get("masked_destination", "")),
            )
        elif tid == "partner_payout_paid":
            subj, html, text = render_partner_payout_paid_email(
                partner_name=str(template_context.get("partner_name", "Partner")),
                payout_reference=str(template_context.get("payout_reference", "")),
                payout_amount_display=str(template_context.get("payout_amount_display", "$0.00")),
                currency=str(template_context.get("currency", "USD")),
                masked_destination=str(template_context.get("masked_destination", "")),
                external_payment_reference=str(template_context.get("external_payment_reference", "")),
                paid_date_label=str(template_context.get("paid_date_label", "")),
            )
        elif tid == "partner_payout_failed":
            subj, html, text = render_partner_payout_failed_email(
                partner_name=str(template_context.get("partner_name", "Partner")),
                payout_reference=str(template_context.get("payout_reference", "")),
                payout_amount_display=str(template_context.get("payout_amount_display", "$0.00")),
                currency=str(template_context.get("currency", "USD")),
                reason_summary=str(template_context.get("reason_summary", "")),
            )
        elif tid == "billing_subscription_activated":
            subj, html, text = render_billing_subscription_activated_email(
                plan_name=str(template_context.get("plan_name", "basic")),
                billing_interval=str(template_context.get("billing_interval", "month")),
                currency=str(template_context.get("currency", "inr")),
                activation_date=str(template_context.get("activation_date") or "Confirmed"),
                provider=str(template_context.get("provider", "razorpay")),
                customer_name=template_context.get("customer_name"),
                organization_name=template_context.get("organization_name"),
                next_renewal_date=template_context.get("next_renewal_date"),
            )
        elif tid == "billing_payment_success":
            raw_amt = template_context.get("amount_minor")
            subj, html, text = render_billing_payment_success_email(
                plan_name=str(template_context.get("plan_name", "basic")),
                amount_minor=int(raw_amt) if raw_amt is not None else 0,
                currency=str(template_context.get("currency", "inr")),
                transaction_date=str(template_context.get("transaction_date") or "Confirmed"),
                provider=str(template_context.get("provider", "razorpay")),
                customer_name=template_context.get("customer_name"),
                organization_name=template_context.get("organization_name"),
                billing_interval=template_context.get("billing_interval"),
                payment_reference=template_context.get("payment_reference"),
                invoice_url=template_context.get("invoice_url"),
            )
        elif tid == "billing_payment_failed":
            subj, html, text = render_billing_payment_failed_email(
                plan_name=str(template_context.get("plan_name", "basic")),
                failed_date=str(template_context.get("failed_date") or "Recent payment attempt"),
                provider=str(template_context.get("provider", "razorpay")),
                subscription_status=str(template_context.get("subscription_status", "past_due")),
                amount_minor=(
                    int(template_context["amount_minor"])
                    if template_context.get("amount_minor") is not None
                    else None
                ),
                currency=template_context.get("currency"),
                customer_name=template_context.get("customer_name"),
                organization_name=template_context.get("organization_name"),
            )
        elif tid == "billing_renewal_reminder":
            subj, html, text = render_billing_renewal_reminder_email(
                plan_name=str(template_context.get("plan_name", "basic")),
                billing_interval=str(template_context.get("billing_interval", "month")),
                renewal_date=str(template_context.get("renewal_date") or "Upcoming renewal date"),
                currency=str(template_context.get("currency", "inr")),
                provider=str(template_context.get("provider", "razorpay")),
                expected_amount_minor=(
                    int(template_context["expected_amount_minor"])
                    if template_context.get("expected_amount_minor") is not None
                    else None
                ),
                customer_name=template_context.get("customer_name"),
                organization_name=template_context.get("organization_name"),
            )
        elif tid == "billing_subscription_canceled":
            subj, html, text = render_billing_subscription_canceled_email(
                plan_name=str(template_context.get("plan_name", "basic")),
                confirmation_date=str(template_context.get("confirmation_date") or "Confirmed"),
                cancellation_mode=str(template_context.get("cancellation_mode", "scheduled_period_end")),
                provider=str(template_context.get("provider", "razorpay")),
                access_end_date=template_context.get("access_end_date"),
                customer_name=template_context.get("customer_name"),
                organization_name=template_context.get("organization_name"),
            )
        elif tid == "billing_refund_processed":
            raw_refund = template_context.get("refund_amount_minor")
            subj, html, text = render_billing_refund_processed_email(
                refund_amount_minor=int(raw_refund) if raw_refund is not None else 100,
                currency=str(template_context.get("currency", "inr")),
                refund_date=str(template_context.get("refund_date") or "Confirmed"),
                provider=str(template_context.get("provider", "razorpay")),
                original_payment_reference=template_context.get("original_payment_reference"),
                refund_reference=template_context.get("refund_reference"),
                is_partial=bool(template_context.get("is_partial", False)),
                customer_name=template_context.get("customer_name"),
                organization_name=template_context.get("organization_name"),
            )
        else:
            raise ValueError(f"Unknown email template identifier '{template_id}'")

        sender_identity = resolve_sender_identity(template_id=tid)
        final_subject = subj
        if subject_prefix:
            clean_prefix = (
                str(subject_prefix)
                .replace("\r", "")
                .replace("\n", "")
                .replace("\x00", "")
                .strip()
            )
            if clean_prefix:
                final_subject = f"{clean_prefix} {subj}"[:255]
        msg = EmailMessage(
            to=to_email,
            subject=final_subject,
            html_body=html,
            text_body=text,
            from_email=sender_identity.from_email,
            from_name=sender_identity.from_name,
            reply_to=reply_to or sender_identity.reply_to,
            idempotency_key=idempotency_key,
            template_id=tid,
        )
        return self.send_message(msg)

    # -------------------------------------------------------------------------
    # High-level helper methods for event dispatch
    # -------------------------------------------------------------------------

    def send_ssl_expiry_alert(self, to_email: str, domain: str, days_remaining: int) -> bool:
        """Sends an SSL/TLS expiration notification."""
        result = self.send_template_email(
            to_email=to_email,
            template_id="ssl_expiry",
            template_context={"domain": domain, "days_remaining": days_remaining},
            idempotency_key=f"ssl_{domain}_{days_remaining}_{to_email}",
        )
        return result.success

    def send_score_drop_alert(
        self,
        to_email: str,
        domain: str,
        previous_score: int,
        current_score: int,
        website_id: Optional[str] = None,
    ) -> bool:
        """Sends a security score drop notification."""
        result = self.send_template_email(
            to_email=to_email,
            template_id="score_drop",
            template_context={
                "domain": domain,
                "previous_score": previous_score,
                "current_score": current_score,
                "website_id": website_id,
            },
            idempotency_key=f"score_drop_{domain}_{current_score}_{to_email}",
        )
        return result.success

    def send_critical_finding_alert(
        self,
        to_email: str,
        domain: str,
        finding_title: str,
        severity: str,
        summary: str,
        scan_id: Optional[str] = None,
    ) -> bool:
        """Sends a new critical or high-severity finding alert."""
        result = self.send_template_email(
            to_email=to_email,
            template_id="critical_finding",
            template_context={
                "domain": domain,
                "finding_title": finding_title,
                "severity": severity,
                "summary": summary,
                "scan_id": scan_id,
            },
            idempotency_key=f"finding_{domain}_{finding_title[:20]}_{to_email}",
        )
        return result.success

    def send_downtime_alert(
        self,
        to_email: str,
        domain: str,
        error_details: str,
        status_code: Optional[int] = None,
    ) -> bool:
        """Sends a website downtime / reachability failure alert."""
        result = self.send_template_email(
            to_email=to_email,
            template_id="downtime",
            template_context={
                "domain": domain,
                "error_details": error_details,
                "status_code": status_code,
            },
        )
        return result.success

    def send_scan_completed_notification(
        self,
        to_email: str,
        domain: str,
        score: int,
        risk_level: str,
        scan_id: str,
        passed_checks: int = 0,
        total_checks: int = 0,
    ) -> bool:
        """Sends a scan completion alert."""
        result = self.send_template_email(
            to_email=to_email,
            template_id="scan_completion",
            template_context={
                "domain": domain,
                "score": score,
                "risk_level": risk_level,
                "scan_id": scan_id,
                "passed_checks": passed_checks,
                "total_checks": total_checks,
            },
            idempotency_key=f"scan_done_{scan_id}_{to_email}",
        )
        return result.success

    def send_welcome_email(self, to_email: str, user_name: Optional[str] = None) -> bool:
        """Sends a new account welcome email."""
        result = self.send_template_email(
            to_email=to_email,
            template_id="welcome",
            template_context={"user_name": user_name},
            idempotency_key=f"welcome_{to_email}",
        )
        return result.success

    def send_weekly_digest(
        self,
        to_email: str,
        organization_name: str,
        website_summaries: List[Dict[str, Any]],
        period_label: str = "Last 7 Days",
    ) -> bool:
        """Sends a weekly security summary."""
        result = self.send_template_email(
            to_email=to_email,
            template_id="weekly_digest",
            template_context={
                "organization_name": organization_name,
                "website_summaries": website_summaries,
                "period_label": period_label,
            },
        )
        return result.success

    def health_check(self) -> Dict[str, Any]:
        """Performs a provider configuration and readiness diagnostic."""
        return self.provider.health_check()


# Default service instance
default_email_service = EmailService()

# Module-level convenience functions preserving existing signatures
send_email = default_email_service.send_email
send_ssl_expiry_alert = default_email_service.send_ssl_expiry_alert
send_score_drop_alert = default_email_service.send_score_drop_alert
send_critical_finding_alert = default_email_service.send_critical_finding_alert
send_downtime_alert = default_email_service.send_downtime_alert
send_scan_completed_notification = default_email_service.send_scan_completed_notification
send_welcome_email = default_email_service.send_welcome_email
send_weekly_digest = default_email_service.send_weekly_digest
health_check = default_email_service.health_check
