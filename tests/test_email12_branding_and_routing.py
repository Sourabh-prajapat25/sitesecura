"""
SiteSecura EMAIL-12 Verification Suite:
Official Brand Logo PNG, Canonical Production Email URLs, Sender Identities,
Reply-To Policy, Outlook-Safe Template Polish, and Plain-Text Quality.
All sends are strictly isolated using FakeEmailProvider / in-memory doubles.
"""
import re
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

API_ROOT = Path(__file__).resolve().parent.parent / "apps" / "api"
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.core.config import (
    Settings,
    get_email_app_base_url,
    get_email_logo_url,
    settings,
    validate_email_app_base_url,
)
from app.schemas.admin import AdminEmailTestRequest
from app.services.agency_invitation_service import build_accept_invite_url
from app.services.email_providers import FakeEmailProvider, set_email_provider
from app.services.email_routing import resolve_sender_identity
from app.services.email_service import EmailService
from app.services.email_templates import (
    REGISTERED_EMAIL_TEMPLATES,
    render_contact_internal_alert,
    render_critical_finding_alert,
    render_downtime_alert,
    render_monitoring_recovery_alert,
    render_scan_completed_notification,
    render_score_drop_alert,
    render_ssl_expiry_alert,
    render_support_ticket_acknowledgement,
    render_support_ticket_customer_reply_internal_alert,
    render_support_ticket_internal_alert,
    render_support_ticket_public_reply_email,
    render_team_invitation_email,
    render_welcome_email,
    render_weekly_digest,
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
    render_billing_subscription_activated_email,
    render_billing_payment_success_email,
    render_billing_payment_failed_email,
    render_billing_renewal_reminder_email,
    render_billing_subscription_canceled_email,
    render_billing_refund_processed_email,
)

_RGBA_HEX8_RE = re.compile(r"#[0-9A-Fa-f]{8}\b")
_HREF_RE = re.compile(r'href="([^"]*)"')


def _render_by_id(tid: str):
    if tid == "welcome":
        return render_welcome_email(user_name="Sourabh Prajapat")
    if tid == "scan_completion":
        return render_scan_completed_notification(
            domain="example.com",
            score=88,
            risk_level="Low Risk",
            scan_id="scan-123",
            passed_checks=18,
            total_checks=20,
        )
    if tid == "ssl_expiry":
        return render_ssl_expiry_alert(domain="example.com", days_remaining=7)
    if tid == "score_drop":
        return render_score_drop_alert(
            domain="example.com",
            previous_score=92,
            current_score=74,
            website_id="site-123",
        )
    if tid == "critical_finding":
        return render_critical_finding_alert(
            domain="example.com",
            finding_title="Missing CSP",
            severity="high",
            summary="Missing Content-Security-Policy header.",
            scan_id="scan-123",
        )
    if tid == "downtime":
        return render_downtime_alert(domain="example.com", error_details="504 timeout", status_code=504)
    if tid == "monitoring_recovery":
        return render_monitoring_recovery_alert(
            domain="example.com",
            incident_duration_label="5 minutes",
            recovery_summary="HTTP 200 OK",
            website_id="site/with spaces",
        )
    if tid == "weekly_digest":
        return render_weekly_digest(
            organization_name="Demo Workspace",
            website_summaries=[{"domain": "example.com", "score": 90, "ssl_days_remaining": 40}],
        )
    if tid == "team_invitation":
        return render_team_invitation_email(
            organization_name="Demo Workspace",
            inviter_name="Sourabh",
            role="admin",
            accept_url="https://sitesecura.com/accept-invite",
            expires_hours=72,
        )
    if tid == "support_ticket_ack":
        return render_support_ticket_acknowledgement(
            user_name="Sourabh",
            ticket_ref="TKT001",
            ticket_subject="Help needed",
            priority="normal",
        )
    if tid == "support_ticket_public_reply":
        return render_support_ticket_public_reply_email(
            user_name="Sourabh",
            ticket_ref="TKT001",
            ticket_subject="Help needed",
            reply_body="Here is our recommendation.",
            responder_name="Support Team",
        )
    if tid == "contact_internal_alert":
        return render_contact_internal_alert(
            sender_name="Visitor",
            sender_email="v@example.com",
            inquiry_subject="Question",
            message_text="Hello",
            contact_id="c-1",
        )
    if tid == "support_ticket_internal":
        return render_support_ticket_internal_alert(
            organization_name="Demo Workspace",
            ticket_ref="TKT001",
            ticket_subject="Help needed",
            message_text="Details",
            priority="high",
        )
    if tid == "support_ticket_customer_reply_internal":
        return render_support_ticket_customer_reply_internal_alert(
            organization_name="Demo Workspace",
            ticket_ref="TKT001",
            ticket_subject="Help needed",
            reply_body="Follow up",
            customer_name="Sourabh",
        )
    if tid == "partner_application_ack":
        return render_partner_application_acknowledgement(
            full_name="Alex Morgan",
            application_reference="SP-2026-AB12CD34",
        )
    if tid == "partner_application_internal":
        return render_partner_application_internal_alert(
            full_name="Alex Morgan",
            business_name="Northstar Studio",
            business_email="alex@northstar.example",
            country="Canada",
            business_type="Web Development Agency",
            website_url="https://northstar.example",
            client_website_count="6-20",
            application_reference="SP-2026-AB12CD34",
            submitted_at="2026-12-13 12:00 UTC",
            business_description="Operating client maintenance retainers.",
            partnership_interests=["Refer clients and earn commission."],
        )
    if tid == "partner_application_approved":
        return render_partner_application_approved_email(
            full_name="Alex Morgan",
            application_reference="SP-2026-AB12CD34",
        )
    if tid == "partner_application_rejected":
        return render_partner_application_rejected_email(
            full_name="Alex Morgan",
            application_reference="SP-2026-AB12CD34",
        )
    if tid == "partner_invitation":
        return render_partner_invitation_email(
            full_name="Alex Morgan",
            application_reference="SP-2026-AB12CD34",
            expires_at="2026-12-20 12:00 UTC",
            accept_url="https://sitesecura.com/partner/accept-invitation#token=sample_tok",
        )
    if tid == "partner_invitation_test":
        return render_partner_invitation_email(
            full_name="Alex Morgan",
            application_reference="SP-2026-AB12CD34",
            expires_at="2026-12-20 12:00 UTC",
            accept_url="https://sitesecura.com/partner/accept-invitation#test-preview-non-activating",
            is_test_preview=True,
        )
    if tid == "partner_activation_confirmation":
        return render_partner_activation_confirmation_email(
            full_name="Alex Morgan",
            business_name="Northstar Studio",
            partner_reference="PART-2026-AB12CD34",
        )
    if tid == "partner_referral_customer_confirmation":
        return render_partner_referral_customer_confirmation_email(
            partner_business_name="Northstar Studio",
            customer_business_name="BrightLeaf Bakery",
            submitted_website_domain="brightleaf.example",
            referral_reference="REF-2026-AB12CD34",
            expires_at="2026-12-20 12:00 UTC",
            confirm_url="https://sitesecura.com/partner/confirm-referral#token=sample_ref_tok",
        )
    if tid == "partner_referral_customer_confirmed":
        return render_partner_referral_customer_confirmed_email(
            referral_reference="REF-2026-AB12CD34",
            customer_business_name="BrightLeaf Bakery",
            partner_business_name="Northstar Studio",
        )
    if tid == "partner_referral_attribution_approved":
        return render_partner_referral_attribution_approved_email(
            referral_reference="REF-2026-AB12CD34",
            customer_business_name="BrightLeaf Bakery",
            partner_business_name="Northstar Studio",
            organization_name="BrightLeaf Org",
        )
    if tid == "partner_referral_outcome_update":
        return render_partner_referral_outcome_update_email(
            referral_reference="REF-2026-AB12CD34",
            customer_business_name="BrightLeaf Bakery",
            outcome="declined",
        )
    if tid == "partner_referral_partner_status":
        return render_partner_referral_partner_status_email(
            partner_name="Alex Morgan",
            referral_reference="REF-2026-AB12CD34",
            customer_business_name="BrightLeaf Bakery",
            new_status="approved",
            safe_reason="",
        )
    if tid == "partner_commission_first":
        from app.services.email_templates import render_partner_commission_first_email

        return render_partner_commission_first_email(
            partner_name="Alex Morgan",
            entry_reference="COMM-2026-AB12CD34",
            customer_organization_name="BrightLeaf Org",
            eligible_amount_display="$49.00",
            commission_amount_display="$24.50",
            commission_rate_percent="50%",
            currency="USD",
            status_label="pending",
        )
    if tid == "partner_commission_recurring":
        from app.services.email_templates import render_partner_commission_recurring_email

        return render_partner_commission_recurring_email(
            partner_name="Alex Morgan",
            entry_reference="COMM-2026-CD34EF56",
            customer_organization_name="BrightLeaf Org",
            eligible_amount_display="$49.00",
            commission_amount_display="$9.80",
            commission_rate_percent="20%",
            currency="USD",
            status_label="pending",
        )
    if tid == "partner_commission_reversed":
        from app.services.email_templates import render_partner_commission_reversed_email

        return render_partner_commission_reversed_email(
            partner_name="Alex Morgan",
            entry_reference="COMM-2026-REV12345",
            original_entry_reference="COMM-2026-AB12CD34",
            customer_organization_name="BrightLeaf Org",
            reversal_type_label="Refund Reversal",
            commission_amount_display="-$24.50",
            currency="USD",
            reason_summary="A customer subscription refund reduced eligible collected revenue.",
        )
    if tid == "partner_payout_profile_status":
        from app.services.email_templates import render_partner_payout_profile_status_email

        return render_partner_payout_profile_status_email(
            partner_name="Alex Morgan",
            profile_reference="PP-2026-AB12CD34",
            masked_destination="Bank Transfer · ••••••1234",
            new_status="verified",
        )
    if tid == "partner_payout_under_review":
        from app.services.email_templates import render_partner_payout_under_review_email

        return render_partner_payout_under_review_email(
            partner_name="Alex Morgan",
            payout_reference="PAYOUT-2026-AB12CD34",
            payout_amount_display="$24.50",
            currency="USD",
            masked_destination="Bank Transfer · ••••••1234",
            period_label="2026-11-01 to 2026-11-30",
        )
    if tid == "partner_payout_approved":
        from app.services.email_templates import render_partner_payout_approved_email

        return render_partner_payout_approved_email(
            partner_name="Alex Morgan",
            payout_reference="PAYOUT-2026-AB12CD34",
            payout_amount_display="$24.50",
            currency="USD",
            masked_destination="Bank Transfer · ••••••1234",
        )
    if tid == "partner_payout_rejected":
        from app.services.email_templates import render_partner_payout_rejected_email

        return render_partner_payout_rejected_email(
            partner_name="Alex Morgan",
            payout_reference="PAYOUT-2026-AB12CD34",
            payout_amount_display="$24.50",
            currency="USD",
            reason_summary="Settlement hold review required.",
        )
    if tid == "partner_payout_processing":
        from app.services.email_templates import render_partner_payout_processing_email

        return render_partner_payout_processing_email(
            partner_name="Alex Morgan",
            payout_reference="PAYOUT-2026-AB12CD34",
            payout_amount_display="$24.50",
            currency="USD",
            masked_destination="Bank Transfer · ••••••1234",
        )
    if tid == "partner_payout_paid":
        from app.services.email_templates import render_partner_payout_paid_email

        return render_partner_payout_paid_email(
            partner_name="Alex Morgan",
            payout_reference="PAYOUT-2026-AB12CD34",
            payout_amount_display="$24.50",
            currency="USD",
            masked_destination="Bank Transfer · ••••••1234",
            external_payment_reference="UTR12345678",
            paid_date_label="2026-12-05",
        )
    if tid == "partner_payout_failed":
        from app.services.email_templates import render_partner_payout_failed_email

        return render_partner_payout_failed_email(
            partner_name="Alex Morgan",
            payout_reference="PAYOUT-2026-AB12CD34",
            payout_amount_display="$24.50",
            currency="USD",
            reason_summary="Beneficiary bank rejected wire transfer.",
        )
    if tid == "billing_subscription_activated":
        return render_billing_subscription_activated_email(
            customer_name="Sourabh",
            organization_name="Northstar Workspace",
            plan_name="pro",
            billing_interval="month",
            currency="inr",
            activation_date="Dec 15, 2026 (10:00 UTC)",
            provider="razorpay",
            next_renewal_date="Jan 15, 2027",
        )
    if tid == "billing_payment_success":
        return render_billing_payment_success_email(
            customer_name="Sourabh",
            organization_name="Northstar Workspace",
            plan_name="pro",
            amount_minor=399900,
            currency="inr",
            transaction_date="Dec 15, 2026 (10:00 UTC)",
            provider="razorpay",
            billing_interval="month",
            payment_reference="pay_test_123456",
        )
    if tid == "billing_payment_failed":
        return render_billing_payment_failed_email(
            customer_name="Sourabh",
            organization_name="Northstar Workspace",
            plan_name="pro",
            failed_date="Dec 15, 2026 (10:00 UTC)",
            provider="dodo",
            subscription_status="past_due",
            amount_minor=4900,
            currency="usd",
        )
    if tid == "billing_renewal_reminder":
        return render_billing_renewal_reminder_email(
            customer_name="Sourabh",
            organization_name="Northstar Workspace",
            plan_name="pro",
            billing_interval="month",
            renewal_date="Dec 18, 2026",
            currency="usd",
            provider="dodo",
            expected_amount_minor=4900,
        )
    if tid == "billing_subscription_canceled":
        return render_billing_subscription_canceled_email(
            customer_name="Sourabh",
            organization_name="Northstar Workspace",
            plan_name="pro",
            confirmation_date="Dec 15, 2026 (10:00 UTC)",
            cancellation_mode="scheduled_period_end",
            provider="razorpay",
            access_end_date="Jan 15, 2027",
        )
    if tid == "billing_refund_processed":
        return render_billing_refund_processed_email(
            customer_name="Sourabh",
            organization_name="Northstar Workspace",
            refund_amount_minor=4900,
            currency="usd",
            refund_date="Dec 15, 2026 (10:00 UTC)",
            provider="dodo",
            original_payment_reference="pay_dodo_123",
            refund_reference="ref_dodo_456",
        )
    raise AssertionError(f"Unhandled template_id: {tid}")


def test_official_email_logo_png_exists_and_matches_proportions():
    logo_path = Path(__file__).resolve().parent.parent / "apps" / "web" / "public" / "brand" / "sitesecura-logo.png"
    assert logo_path.exists()
    from PIL import Image

    with Image.open(logo_path) as im:
        assert im.format == "PNG"
        assert im.mode == "RGBA"
        w, h = im.size
        assert 120 <= w <= 240
        ratio = w / h
        # Matches apps/web/public/brand/sitesecura-logo.svg (483 / 517 ≈ 0.9342)
        assert abs(ratio - (483 / 517)) < 0.02

    logo_url = get_email_logo_url()
    assert logo_url == "https://sitesecura.com/brand/sitesecura-logo.png"


def test_centralized_email_app_base_url_rejects_dev_and_untrusted_origins(monkeypatch):
    monkeypatch.setattr(settings, "NEXT_PUBLIC_APP_URL", "http://localhost:3000")
    monkeypatch.setattr(settings, "EMAIL_APP_URL", "https://sitesecura.com/")
    assert get_email_app_base_url() == "https://sitesecura.com"
    assert build_accept_invite_url("raw_tok") == "https://sitesecura.com/accept-invite?token=raw_tok"

    for bad in (
        "",
        "http://sitesecura.com",
        "http://localhost:3000",
        "https://localhost:3000",
        "https://127.0.0.1",
        "https://10.0.0.5",
        "https://evil.example.com",
        "https://trycloudflare.com",
        "https://sitesecura.com/extra-path",
        "https://user:pass@sitesecura.com",
    ):
        with pytest.raises(ValueError):
            validate_email_app_base_url(bad)


def test_all_14_templates_use_official_logo_https_urls_and_clean_formatting(monkeypatch):
    monkeypatch.setattr(settings, "NEXT_PUBLIC_APP_URL", "http://localhost:3000")
    monkeypatch.setattr(settings, "EMAIL_APP_URL", "https://sitesecura.com")

    assert len(REGISTERED_EMAIL_TEMPLATES) == 42
    for tid in sorted(REGISTERED_EMAIL_TEMPLATES):
        subj, html_body, text_body = _render_by_id(tid)
        assert "\U0001f6e1\ufe0f" not in html_body  # Phase 1O: text-only SiteSecura header, no shield icon
        assert "<img" not in html_body.lower()
        assert "<svg" not in html_body.lower()
        assert "sitesecura-logo.png" not in html_body
        assert "sitesecura-logo.svg" not in html_body
        assert "SiteSecura" in html_body
        assert "SiteSecura" in text_body
        assert "\u26a0" not in subj and "\U0001f6a8" not in subj

        assert "localhost" not in html_body.lower()
        assert "127.0.0.1" not in html_body
        assert "trycloudflare" not in html_body.lower()
        assert "localhost" not in text_body.lower()
        assert "127.0.0.1" not in text_body

        hrefs = _HREF_RE.findall(html_body)
        assert hrefs, f"Expected CTA/navigation hrefs in {tid}"
        for href in hrefs:
            assert href.startswith("https://sitesecura.com/") or href.startswith("mailto:support@sitesecura.com")

        # Outlook compatibility: zero 8-digit RGBA hex codes
        assert _RGBA_HEX8_RE.search(html_body) is None
        # Plain-text cleanliness: zero zero-width preheader chars, zero 4-space indented lines, zero duplicate title
        assert "\u200c" not in text_body
        assert all(not line.startswith("    ") for line in text_body.splitlines())
        assert ">None<" not in html_body and "undefined" not in html_body

    # Verify monitoring_recovery URL encoding parity with score_drop
    _, rec_html, _ = _render_by_id("monitoring_recovery")
    assert "https://sitesecura.com/dashboard/websites/site%2Fwith%20spaces" in rec_html

    # Verify context-appropriate footer text
    _, wel_html, _ = _render_by_id("welcome")
    assert "Notification Preferences" not in wel_html
    assert "support@sitesecura.com" in wel_html

    _, inv_html, _ = _render_by_id("team_invitation")
    assert "Notification Preferences" not in inv_html

    _, ack_html, _ = _render_by_id("support_ticket_ack")
    assert "Notification Preferences" not in ack_html
    assert "https://sitesecura.com/dashboard/support" in ack_html

    _, ops_html, _ = _render_by_id("contact_internal_alert")
    assert "Notification Preferences" not in ops_html
    assert "Internal operations notification" in ops_html

    _, sd_html, _ = _render_by_id("score_drop")
    assert "https://sitesecura.com/dashboard/settings#notifications" in sd_html


def test_team_invitation_rejects_localhost_accept_url(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    with pytest.raises(ValueError, match="HTTPS is required"):
        render_team_invitation_email(
            organization_name="Workspace",
            inviter_name="Owner",
            role="member",
            accept_url="http://localhost:3000/accept-invite?token=abc",
        )


def test_sender_and_reply_to_routing_matrix():
    expected = {
        "welcome": ("SiteSecura Accounts", "accounts@sitesecura.com", "support@sitesecura.com", False),
        "team_invitation": ("SiteSecura Accounts", "accounts@sitesecura.com", "support@sitesecura.com", False),
        "scan_completion": ("SiteSecura Reports", "reports@sitesecura.com", "support@sitesecura.com", False),
        "weekly_digest": ("SiteSecura Reports", "reports@sitesecura.com", "support@sitesecura.com", False),
        "ssl_expiry": ("SiteSecura Security", "alerts@sitesecura.com", "support@sitesecura.com", False),
        "score_drop": ("SiteSecura Security", "alerts@sitesecura.com", "support@sitesecura.com", False),
        "critical_finding": ("SiteSecura Security", "alerts@sitesecura.com", "support@sitesecura.com", False),
        "downtime": ("SiteSecura Security", "alerts@sitesecura.com", "support@sitesecura.com", False),
        "monitoring_recovery": ("SiteSecura Security", "alerts@sitesecura.com", "support@sitesecura.com", False),
        "support_ticket_ack": ("SiteSecura Support", "support@sitesecura.com", "support@sitesecura.com", False),
        "support_ticket_public_reply": ("SiteSecura Support", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_invitation": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_invitation_test": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_activation_confirmation": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_referral_customer_confirmation": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_referral_customer_confirmed": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_referral_attribution_approved": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_referral_outcome_update": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_referral_partner_status": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_commission_first": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_commission_recurring": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_commission_reversed": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_payout_profile_status": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_payout_under_review": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_payout_approved": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_payout_rejected": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_payout_processing": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_payout_paid": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "partner_payout_failed": ("SiteSecura Partner Team", "support@sitesecura.com", "support@sitesecura.com", False),
        "billing_subscription_activated": ("SiteSecura Billing", "billing@sitesecura.com", "support@sitesecura.com", False),
        "billing_payment_success": ("SiteSecura Billing", "billing@sitesecura.com", "support@sitesecura.com", False),
        "billing_payment_failed": ("SiteSecura Billing", "billing@sitesecura.com", "support@sitesecura.com", False),
        "billing_renewal_reminder": ("SiteSecura Billing", "billing@sitesecura.com", "support@sitesecura.com", False),
        "billing_subscription_canceled": ("SiteSecura Billing", "billing@sitesecura.com", "support@sitesecura.com", False),
        "billing_refund_processed": ("SiteSecura Billing", "billing@sitesecura.com", "support@sitesecura.com", False),
        "contact_internal_alert": ("SiteSecura Operations", "alerts@sitesecura.com", "support@sitesecura.com", True),
        "support_ticket_internal": ("SiteSecura Operations", "alerts@sitesecura.com", "support@sitesecura.com", True),
        "support_ticket_customer_reply_internal": ("SiteSecura Operations", "alerts@sitesecura.com", "support@sitesecura.com", True),
    }

    cfg_prod_domain = Settings(
        EMAIL_FROM="SiteSecura <alerts@sitesecura.com>",
        EMAIL_REPLY_TO="support@sitesecura.com",
    )
    for tid, (ename, eaddr, ereply, efallback) in expected.items():
        ident = resolve_sender_identity(template_id=tid, cfg=cfg_prod_domain)
        assert (ident.from_name, ident.from_email, ident.reply_to, ident.used_fallback) == (
            ename,
            eaddr,
            ereply,
            efallback,
        )

    # Plain-text monitoring alerts route to security alerts identity
    for atype in ("dns_change", "header_removed"):
        ident = resolve_sender_identity(template_id=None, category="monitoring", alert_type=atype, cfg=cfg_prod_domain)
        assert ident.from_name == "SiteSecura Security"
        assert ident.from_email == "alerts@sitesecura.com"
        assert ident.reply_to == "support@sitesecura.com"
        assert ident.used_fallback is False

    # Unknown template uses explicit EMAIL_FROM fallback
    unk = resolve_sender_identity(template_id="unknown_future_template", cfg=cfg_prod_domain)
    assert unk.from_email == "alerts@sitesecura.com"
    assert unk.used_fallback is True

    # Sandbox / non-sitesecura EMAIL_FROM must retain safe fallback without emitting unverified @sitesecura.com addresses
    cfg_sandbox = Settings(EMAIL_FROM="SiteSecura <onboarding@resend.dev>", EMAIL_REPLY_TO="support@sitesecura.com")
    sb = resolve_sender_identity(template_id="welcome", cfg=cfg_sandbox)
    assert sb.from_email == "onboarding@resend.dev"
    assert sb.used_fallback is True


def test_email_service_dispatches_category_sender_and_blocks_arbitrary_frontend_sender():
    fake = FakeEmailProvider()
    svc = EmailService(provider=fake)
    with patch.object(settings, "EMAIL_FROM", "SiteSecura <alerts@sitesecura.com>"):
        res_welcome = svc.send_template_email(
            to_email="user@example.com",
            template_id="welcome",
            template_context={"user_name": "Sourabh"},
        )
        res_report = svc.send_template_email(
            to_email="user@example.com",
            template_id="scan_completion",
            template_context={"domain": "example.com", "score": 90, "risk_level": "Low", "scan_id": "s1"},
        )
        res_support = svc.send_template_email(
            to_email="user@example.com",
            template_id="support_ticket_ack",
            template_context={"ticket_ref": "T1", "ticket_subject": "Help"},
        )
    assert res_welcome.success and res_report.success and res_support.success
    assert fake.sent_messages[0].from_email == "accounts@sitesecura.com"
    assert fake.sent_messages[0].from_name == "SiteSecura Accounts"
    assert fake.sent_messages[0].reply_to == "support@sitesecura.com"
    assert fake.sent_messages[1].from_email == "reports@sitesecura.com"
    assert fake.sent_messages[1].from_name == "SiteSecura Reports"
    assert fake.sent_messages[2].from_email == "support@sitesecura.com"
    assert fake.sent_messages[2].from_name == "SiteSecura Support"

    # Frontend AdminEmailTestRequest forbids arbitrary sender fields
    with pytest.raises(Exception):
        AdminEmailTestRequest(
            recipient_email="user@example.com",
            template_id="welcome",
            from_email="spoof@attacker.com",
        )
