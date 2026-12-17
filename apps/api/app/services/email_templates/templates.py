"""
SiteSecura - Specialized Email Templates
Generates HTML and plain-text contents for all core transactional and security notifications.
"""
from decimal import Decimal
import re
from typing import Dict, Any, Tuple, Optional, List
from urllib.parse import quote, urlparse
from app.services.email_templates.base import (
    render_email_envelope,
    html_to_plain_text,
    escape,
    validate_cta_url,
)
from app.core.config import get_email_app_base_url, settings

_KNOWN_SEVERITIES = frozenset({"CRITICAL", "HIGH", "MEDIUM", "LOW", "INFO", "WARNING"})


def _safe_app_base_url() -> str:
    return get_email_app_base_url()


def render_welcome_email(user_name: Optional[str] = None) -> Tuple[str, str, str]:
    """
    Renders welcome email for newly registered accounts.
    Returns: (subject, html_body, text_body)
    """
    app_url = _safe_app_base_url()
    greeting = f"Hello {escape(user_name)}," if user_name else "Hello,"
    headline = "Welcome to SiteSecura"
    subject = "Welcome to SiteSecura — Your Automated Website Security Suite"

    content_html = f"""
    <p style="margin-top: 0;">{greeting}</p>
    <p>
      Thank you for joining <strong>SiteSecura</strong>. Your account gives you access to enterprise-grade,
      deterministic website cybersecurity inspections, continuous perimeter monitoring, and executive PDF reporting.
    </p>
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 20px 0;">
      <h3 style="margin: 0 0 8px 0; font-size: 13px; font-weight: 700; color: #0F172A; text-transform: uppercase; letter-spacing: 0.5px;">
        Quick Start Checklist
      </h3>
      <ul style="margin: 0; padding-left: 20px; font-size: 13px; color: #475569; line-height: 1.6;">
        <li><strong>Run your first perimeter scan:</strong> Audit SSL, HTTP security headers, and DNS records.</li>
        <li><strong>Add your production domain:</strong> Enable automated weekly or daily monitoring.</li>
        <li><strong>Generate executive PDF reports:</strong> Export branded compliance reports for clients or stakeholders.</li>
      </ul>
    </div>
    <p style="color: #64748B; font-size: 13px;">
      Need help getting started? Visit our <a href="{app_url}/docs" style="color: #2563EB; text-decoration: underline;">Technical Documentation</a> or reply to this email.
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader="Get started with your automated website security scanner.",
        cta_text="Go to Dashboard",
        cta_url=f"{app_url}/dashboard",
        badge_label="Account Activated",
        badge_color="#16A34A",
        footer_mode="account",
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_ssl_expiry_alert(domain: str, days_remaining: int) -> Tuple[str, str, str]:
    """
    Renders SSL/TLS certificate expiration alert.
    Returns: (subject, html_body, text_body)
    """
    app_url = _safe_app_base_url()
    clean_domain = escape(domain)
    days_int = int(days_remaining)

    if days_int <= 0:
        headline = f"SSL Certificate Expired for {clean_domain}"
        subject = f"URGENT: SSL certificate expired for {domain}"
        badge_color = "#DC2626"
        badge_label = "Expired"
        status_text = f"The SSL/TLS certificate for <strong>{clean_domain}</strong> has expired. Visitors may encounter security warnings preventing access to your website."
    else:
        headline = f"SSL Certificate Warning: {clean_domain}"
        subject = f"Alert: SSL certificate for {domain} expires in {days_int} days"
        badge_color = "#EA580C" if days_int <= 7 else "#D97706"
        badge_label = f"Expires in {days_int} Days"
        status_text = f"SiteSecura automated monitoring detected that the SSL/TLS certificate for <strong>{clean_domain}</strong> will expire in <strong>{days_int} days</strong>."

    content_html = f"""
    <p style="margin-top: 0;">{status_text}</p>
    <div style="background-color: #FEF2F2; border: 1px solid #FEE2E2; border-radius: 8px; padding: 16px; margin: 20px 0;">
      <h3 style="margin: 0 0 8px 0; font-size: 13px; font-weight: 700; color: #991B1B;">
        Recommended Immediate Actions
      </h3>
      <ol style="margin: 0; padding-left: 20px; font-size: 13px; color: #7F1D1D; line-height: 1.6;">
        <li>Log into your SSL certificate authority or hosting provider (e.g. Let's Encrypt, Cloudflare, AWS ACM).</li>
        <li>Trigger certificate renewal or ensure ACME automated renewal agents (certbot) are operating without errors.</li>
        <li>Run a fresh perimeter scan on SiteSecura to verify the renewed certificate is properly installed.</li>
      </ol>
    </div>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"SSL certificate for {domain} expires in {days_remaining} days.",
        cta_text="View SSL Status in Dashboard",
        cta_url=f"{app_url}/dashboard",
        badge_label=badge_label,
        badge_color=badge_color,
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_score_drop_alert(
    domain: str,
    previous_score: int,
    current_score: int,
    website_id: Optional[str] = None,
) -> Tuple[str, str, str]:
    """
    Renders security score drop alert.
    Returns: (subject, html_body, text_body)
    """
    app_url = _safe_app_base_url()
    clean_domain = escape(domain)
    prev_int = int(previous_score)
    curr_int = int(current_score)
    drop = abs(prev_int - curr_int)
    headline = f"Security Score Dropped: {clean_domain}"
    subject = f"Alert: Security score for {domain} dropped by {drop} pts ({prev_int} -> {curr_int})"
    target_url = (
        f"{app_url}/dashboard/websites/{quote(str(website_id), safe='')}"
        if website_id
        else f"{app_url}/dashboard"
    )

    content_html = f"""
    <p style="margin-top: 0;">
      SiteSecura monitoring detected a security score drop for <strong>{clean_domain}</strong>.
    </p>
    <table role="presentation" border="0" cellpadding="0" cellspacing="0" style="width: 100%; margin: 20px 0; background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px;">
      <tr>
        <td align="center" style="padding: 16px; border-right: 1px solid #E2E8F0;">
          <div style="font-size: 11px; font-weight: 700; color: #64748B; text-transform: uppercase;">Previous Score</div>
          <div style="font-size: 24px; font-weight: 800; color: #0F172A; margin-top: 4px;">{prev_int} / 100</div>
        </td>
        <td align="center" style="padding: 16px;">
          <div style="font-size: 11px; font-weight: 700; color: #DC2626; text-transform: uppercase;">Current Score</div>
          <div style="font-size: 24px; font-weight: 800; color: #DC2626; margin-top: 4px;">{curr_int} / 100</div>
        </td>
      </tr>
    </table>
    <p>
      A drop of <strong>{drop} points</strong> typically indicates that a critical HTTP security header was dropped during a recent deployment,
      an SSL certificate was modified, or DNS email authentication records (SPF/DMARC) were altered.
    </p>
    <p style="font-size: 13px; color: #64748B;">
      Review the diff comparison in your dashboard to view the exact changes and copy ready-to-paste remediation snippets.
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Score dropped by {drop} points for {domain}.",
        cta_text="Review Score Diff & Fixes",
        cta_url=target_url,
        badge_label=f"-{drop} Points Drop",
        badge_color="#DC2626",
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_critical_finding_alert(
    domain: str,
    finding_title: str,
    severity: str,
    summary: str,
    scan_id: Optional[str] = None,
) -> Tuple[str, str, str]:
    """
    Renders alert for newly discovered critical or high-severity vulnerabilities.
    Returns: (subject, html_body, text_body)
    """
    app_url = _safe_app_base_url()
    clean_domain = escape(domain)
    clean_title = escape(finding_title)
    clean_summary = escape(summary)
    raw_sev = (severity or "INFO").strip().upper()
    sev_label = raw_sev if raw_sev in _KNOWN_SEVERITIES else escape(raw_sev)
    badge_color = "#DC2626" if raw_sev == "CRITICAL" else "#EA580C" if raw_sev == "HIGH" else "#D97706"
    headline = f"New {sev_label} Vulnerability: {clean_domain}"
    subject_sev = raw_sev if raw_sev in _KNOWN_SEVERITIES else "SECURITY"
    subject = f"{subject_sev} Security Issue Found on {domain}: {finding_title}"
    target_url = f"{app_url}/scan/{quote(str(scan_id), safe='')}" if scan_id else f"{app_url}/dashboard"

    content_html = f"""
    <p style="margin-top: 0;">
      A scheduled perimeter inspection detected a new <strong>{sev_label}</strong> security finding on <strong>{clean_domain}</strong>.
    </p>
    <div style="background-color: #FEF2F2; border-left: 4px solid {badge_color}; padding: 16px; margin: 20px 0; border-radius: 0 8px 8px 0;">
      <h3 style="margin: 0 0 6px 0; font-size: 15px; font-weight: 700; color: #0F172A;">
        {clean_title}
      </h3>
      <p style="margin: 0; font-size: 13px; color: #475569; line-height: 1.5;">
        {clean_summary}
      </p>
    </div>
    <p style="font-size: 13px; color: #475569;">
      Prompt remediation is recommended to prevent protocol downgrade, session hijacking, or cross-site scripting vulnerabilities.
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"{subject_sev} issue found on {domain}: {finding_title}.",
        cta_text="View Finding Details & Remediation",
        cta_url=target_url,
        badge_label=f"{sev_label} Severity",
        badge_color=badge_color,
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_downtime_alert(
    domain: str,
    error_details: str,
    status_code: Optional[int] = None,
) -> Tuple[str, str, str]:
    """
    Renders website availability and downtime notification.
    Returns: (subject, html_body, text_body)
    """
    app_url = _safe_app_base_url()
    clean_domain = escape(domain)
    clean_error = escape(error_details)
    headline = f"Website Unreachable: {clean_domain}"
    subject = f"Down Alert: {domain} failed availability inspection"

    status_extra = f" (HTTP {int(status_code)})" if status_code is not None else ""
    content_html = f"""
    <p style="margin-top: 0;">
      SiteSecura automated monitoring was unable to reach <strong>{clean_domain}</strong>{status_extra}.
    </p>
    <div style="background-color: #FEF2F2; border: 1px solid #FEE2E2; border-radius: 8px; padding: 16px; margin: 20px 0;">
      <div style="font-size: 11px; font-weight: 700; color: #991B1B; text-transform: uppercase;">Observed Error</div>
      <div style="font-family: monospace; font-size: 13px; color: #B91C1C; margin-top: 4px;">{clean_error}</div>
    </div>
    <p style="font-size: 13px; color: #475569;">
      Our probe received a connection timeout, DNS failure, or server error. Please verify your origin web server and DNS routing.
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Website {domain} failed availability inspection.",
        cta_text="Check Diagnostics in Dashboard",
        cta_url=f"{app_url}/dashboard",
        badge_label="Availability Incident",
        badge_color="#DC2626",
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_scan_completed_notification(
    domain: str,
    score: int,
    risk_level: str,
    scan_id: str,
    passed_checks: int = 0,
    total_checks: int = 0,
) -> Tuple[str, str, str]:
    """
    Renders notification when a security scan or deep scan is finished.
    Returns: (subject, html_body, text_body)
    """
    app_url = _safe_app_base_url()
    clean_domain = escape(domain)
    clean_risk = escape(risk_level)
    score_int = int(score)
    passed_int = int(passed_checks)
    total_int = int(total_checks)
    headline = f"Security Scan Finished: {clean_domain}"
    subject = f"Security Scan Completed for {domain} — Score: {score_int}/100 ({risk_level})"

    badge_color = "#16A34A" if score_int >= 85 else "#D97706" if score_int >= 60 else "#DC2626"

    checks_info = f"<p style='font-size: 13px; color: #64748B;'>Passed checks: <strong>{passed_int}</strong> of {total_int} evaluated.</p>" if total_int else ""

    content_html = f"""
    <p style="margin-top: 0;">
      Your security posture audit for <strong>{clean_domain}</strong> is complete and ready for review.
    </p>
    <table role="presentation" border="0" cellpadding="0" cellspacing="0" style="width: 100%; margin: 20px 0; background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px;">
      <tr>
        <td align="center" style="padding: 16px; border-right: 1px solid #E2E8F0;">
          <div style="font-size: 11px; font-weight: 700; color: #64748B; text-transform: uppercase;">Security Score</div>
          <div style="font-size: 28px; font-weight: 800; color: {badge_color}; margin-top: 4px;">{score_int} / 100</div>
        </td>
        <td align="center" style="padding: 16px;">
          <div style="font-size: 11px; font-weight: 700; color: #64748B; text-transform: uppercase;">Risk Level</div>
          <div style="font-size: 18px; font-weight: 700; color: #0F172A; margin-top: 8px;">{clean_risk}</div>
        </td>
      </tr>
    </table>
    {checks_info}
    <p style="font-size: 13px; color: #475569;">
      Access your full executive PDF report, detailed findings catalog, and server configuration remediation snippets in your dashboard.
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Audit completed for {domain}. Final score: {score_int}/100.",
        cta_text="View Interactive Scan Report",
        cta_url=f"{app_url}/scan/{quote(str(scan_id), safe='')}",
        badge_label=f"Score: {score_int}/100",
        badge_color=badge_color,
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_weekly_digest(
    organization_name: str,
    website_summaries: List[Dict[str, Any]],
    period_label: str = "Last 7 Days",
) -> Tuple[str, str, str]:
    """
    Renders weekly security report aggregating stored scan history without triggering new scans.
    Returns: (subject, html_body, text_body)
    """
    app_url = _safe_app_base_url()
    clean_org = escape(organization_name)
    headline = f"Weekly Security Digest: {clean_org}"
    subject = f"SiteSecura Weekly Security Digest — {organization_name} ({period_label})"

    rows_html = ""
    for site in website_summaries:
        domain = escape(site.get("domain", "Unknown"))
        raw_score = site.get("score")
        try:
            score_num = int(raw_score) if raw_score is not None else None
        except (TypeError, ValueError):
            score_num = None
        score_str = f"{score_num}/100" if score_num is not None else "N/A"
        badge_color = "#16A34A" if (score_num or 0) >= 80 else "#D97706" if (score_num or 0) >= 60 else "#DC2626"
        ssl_days = site.get("ssl_days_remaining")
        ssl_str = f"{escape(ssl_days)} days" if ssl_days is not None else "Valid"

        rows_html += f"""
        <tr style="border-bottom: 1px solid #E2E8F0;">
          <td style="padding: 12px 8px; font-size: 13px; font-weight: 600; color: #0F172A;">{domain}</td>
          <td align="center" style="padding: 12px 8px; font-size: 13px; font-weight: 700; color: {badge_color};">{score_str}</td>
          <td align="right" style="padding: 12px 8px; font-size: 12px; color: #64748B;">{ssl_str}</td>
        </tr>
        """

    content_html = f"""
    <p style="margin-top: 0;">
      Here is your weekly cybersecurity posture summary for <strong>{clean_org}</strong> covering <strong>{escape(period_label)}</strong>.
    </p>
    <table role="presentation" border="0" cellpadding="0" cellspacing="0" width="100%" style="margin: 20px 0; border: 1px solid #E2E8F0; border-radius: 8px; overflow: hidden; border-collapse: collapse;">
      <tr style="background-color: #F8FAFC; border-bottom: 1px solid #E2E8F0;">
        <th align="left" style="padding: 10px 8px; font-size: 11px; font-weight: 700; color: #64748B; text-transform: uppercase;">Domain</th>
        <th align="center" style="padding: 10px 8px; font-size: 11px; font-weight: 700; color: #64748B; text-transform: uppercase;">Security Score</th>
        <th align="right" style="padding: 10px 8px; font-size: 11px; font-weight: 700; color: #64748B; text-transform: uppercase;">SSL Expiry</th>
      </tr>
      {rows_html if rows_html else '<tr><td colspan="3" style="padding: 16px; text-align: center; color: #94A3B8;">No active websites monitored.</td></tr>'}
    </table>
    <p style="font-size: 13px; color: #64748B;">
      Keep your defenses up to date by reviewing open vulnerabilities in your central management dashboard.
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Weekly security posture summary for {organization_name}.",
        cta_text="Open Security Dashboard",
        cta_url=f"{app_url}/dashboard",
        badge_label="Weekly Digest",
        badge_color="#2563EB",
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_contact_internal_alert(
    sender_name: str,
    sender_email: str,
    inquiry_subject: str,
    message_text: str,
    contact_id: Optional[str] = None,
) -> Tuple[str, str, str]:
    """
    Renders an internal notification for SiteSecura staff when a contact inquiry is persisted.
    Escapes and truncates all untrusted form fields strictly before HTML rendering.
    """
    app_url = _safe_app_base_url()
    clean_name = escape((sender_name or "Visitor").strip()[:120])
    clean_email = escape((sender_email or "").strip()[:255])
    safe_subj_raw = (inquiry_subject or "Contact Inquiry").replace("\r", " ").replace("\n", " ").strip()[:120]
    clean_subject = escape(safe_subj_raw)
    excerpt_raw = (message_text or "").strip()[:1000]
    clean_excerpt = escape(excerpt_raw)
    clean_ref = escape((contact_id or "")[:36])

    headline = "New Contact Form Inquiry"
    subject = f"[SiteSecura Contact] {safe_subj_raw}"

    ref_line = (
        f"<p style='font-size: 12px; color: #64748B; margin: 0 0 12px 0;'>Reference ID: <code>{clean_ref}</code></p>"
        if clean_ref
        else ""
    )
    content_html = f"""
    <p style="margin-top: 0;">A new public contact inquiry has been persisted and is ready for review.</p>
    {ref_line}
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>From:</strong> {clean_name} (&lt;{clean_email}&gt;)</p>
      <p style="margin: 0 0 10px 0; font-size: 13px; color: #0F172A;"><strong>Subject:</strong> {clean_subject}</p>
      <div style="border-top: 1px solid #E2E8F0; padding-top: 10px; font-size: 13px; color: #334155; white-space: pre-wrap; line-height: 1.5;">{clean_excerpt}</div>
    </div>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"New contact inquiry: {safe_subj_raw}",
        cta_text="Review in Admin Console",
        cta_url=f"{app_url}/admin",
        badge_label="Contact Inquiry",
        badge_color="#0284C7",
        footer_mode="internal",
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_support_ticket_acknowledgement(
    user_name: Optional[str],
    ticket_ref: str,
    ticket_subject: str,
    priority: str = "normal",
) -> Tuple[str, str, str]:
    """
    Renders a transactional acknowledgement after a customer's support ticket commits.
    Does not fabricate resolution claims or expose internal staff fields.
    """
    app_url = _safe_app_base_url()
    greeting = f"Hello {escape(user_name.strip()[:120])}," if user_name and user_name.strip() else "Hello,"
    safe_subj_raw = (ticket_subject or "Support Request").replace("\r", " ").replace("\n", " ").strip()[:120]
    clean_subj = escape(safe_subj_raw)
    clean_ref = escape((ticket_ref or "")[:16].upper())
    clean_priority = escape((priority or "normal").strip().upper()[:20])

    headline = "Support Request Received"
    subject = f"We received your SiteSecura support request (#{ticket_ref[:8].upper()})"

    content_html = f"""
    <p style="margin-top: 0;">{greeting}</p>
    <p>Thank you for contacting <strong>SiteSecura Support</strong>. Your ticket has been recorded and queued for review by our team.</p>
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Ticket Reference:</strong> #{clean_ref}</p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Subject:</strong> {clean_subj}</p>
      <p style="margin: 0; font-size: 13px; color: #0F172A;"><strong>Priority:</strong> {clean_priority} &bull; <strong>Status:</strong> OPEN</p>
    </div>
    <p style="font-size: 13px; color: #64748B;">
      You can check ticket status updates directly from your authenticated SiteSecura support dashboard.
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Support ticket #{ticket_ref[:8].upper()} received.",
        cta_text="View Support Dashboard",
        cta_url=f"{app_url}/dashboard/support",
        badge_label="Ticket Received",
        badge_color="#2563EB",
        footer_mode="support",
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_support_ticket_internal_alert(
    organization_name: str,
    ticket_ref: str,
    ticket_subject: str,
    message_text: str,
    priority: str = "normal",
) -> Tuple[str, str, str]:
    """
    Renders an internal staff notification after a customer support ticket commits.
    Escapes and bounds user-entered subject and message strictly.
    """
    app_url = _safe_app_base_url()
    clean_org = escape((organization_name or "Workspace").strip()[:120])
    clean_ref = escape((ticket_ref or "")[:16].upper())
    raw_prio = (priority or "normal").strip().upper()[:20]
    clean_prio = escape(raw_prio)
    safe_subj_raw = (ticket_subject or "Support Ticket").replace("\r", " ").replace("\n", " ").strip()[:120]
    clean_subj = escape(safe_subj_raw)
    clean_excerpt = escape((message_text or "").strip()[:1000])
    badge_color = "#DC2626" if raw_prio in ("URGENT", "HIGH") else "#2563EB"

    headline = f"New Support Ticket (#{clean_ref})"
    subject = f"[SiteSecura Support - {raw_prio}] #{ticket_ref[:8].upper()}: {safe_subj_raw}"

    content_html = f"""
    <p style="margin-top: 0;">A customer support ticket requires staff triage.</p>
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Workspace:</strong> {clean_org}</p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Reference:</strong> #{clean_ref} &bull; <strong>Priority:</strong> {clean_prio}</p>
      <p style="margin: 0 0 10px 0; font-size: 13px; color: #0F172A;"><strong>Subject:</strong> {clean_subj}</p>
      <div style="border-top: 1px solid #E2E8F0; padding-top: 10px; font-size: 13px; color: #334155; white-space: pre-wrap; line-height: 1.5;">{clean_excerpt}</div>
    </div>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"New {raw_prio} support ticket #{ticket_ref[:8].upper()}.",
        cta_text="Open Admin Support Queue",
        cta_url=f"{app_url}/admin/support",
        badge_label=f"{clean_prio} Priority",
        badge_color=badge_color,
        footer_mode="internal",
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_monitoring_recovery_alert(
    domain: str,
    incident_duration_label: str = "a brief period",
    recovery_summary: str = "HTTP and TLS probes succeeded cleanly.",
    website_id: Optional[str] = None,
) -> Tuple[str, str, str]:
    """
    Renders a recovery alert once an OPEN monitoring downtime incident transitions to RECOVERED.
    Escapes all domain and incident metadata cleanly.
    """
    app_url = _safe_app_base_url()
    clean_domain = escape((domain or "your website").strip()[:255])
    clean_duration = escape((incident_duration_label or "a brief period").strip()[:120])
    clean_summary = escape((recovery_summary or "Service checks succeeded.").strip()[:600])
    target_url = (
        f"{app_url}/dashboard/websites/{quote(str(website_id), safe='')}"
        if website_id
        else f"{app_url}/dashboard/websites"
    )

    headline = f"Recovered: {clean_domain}"
    subject = f"[SiteSecura] Service Recovered: {(domain or 'Website').strip()[:120]} is back online"

    content_html = f"""
    <p style="margin-top: 0;">
      Continuous monitoring confirms that <strong>{clean_domain}</strong> is responding normally again.
    </p>
    <div style="background-color: #F0FDF4; border: 1px solid #BBF7D0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #166534;"><strong>Incident Status:</strong> RECOVERED</p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #166534;"><strong>Outage Duration:</strong> {clean_duration}</p>
      <p style="margin: 0; font-size: 13px; color: #166534;"><strong>Verification:</strong> {clean_summary}</p>
    </div>
    <p style="font-size: 13px; color: #64748B;">
      Review the full incident timeline and recent availability checks in your SiteSecura dashboard.
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"{domain} has recovered after {incident_duration_label}.",
        cta_text="View Website Incidents",
        cta_url=target_url,
        badge_label="Service Recovered",
        badge_color="#16A34A",
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_team_invitation_email(
    organization_name: str,
    inviter_name: str,
    role: str,
    accept_url: str,
    expires_hours: int = 72,
) -> Tuple[str, str, str]:
    """
    Renders a workspace team invitation email containing the validated single-use accept URL.
    Escapes untrusted names/roles and validates accept_url against safe HTTP(S) protocols.
    """
    app_url = _safe_app_base_url()
    safe_org_raw = (organization_name or "SiteSecura Workspace").replace("\r", " ").replace("\n", " ").strip()[:120]
    clean_org = escape(safe_org_raw)
    clean_inviter = escape((inviter_name or "A team administrator").strip()[:120])
    clean_role = escape((role or "member").strip().upper()[:32])
    safe_cta_url = validate_cta_url(accept_url, require_https=True) or f"{app_url}/accept-invite"
    safe_hours = max(1, int(expires_hours or 72))

    headline = f"Join {clean_org} on SiteSecura"
    subject = f"You're invited to join {safe_org_raw} on SiteSecura"

    content_html = f"""
    <p style="margin-top: 0;">
      <strong>{clean_inviter}</strong> invited you to collaborate in <strong>{clean_org}</strong> on SiteSecura.
    </p>
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Workspace:</strong> {clean_org}</p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Assigned Role:</strong> {clean_role}</p>
      <p style="margin: 0; font-size: 13px; color: #64748B;">This invitation expires in {safe_hours} hours and requires signing in with the invited email address.</p>
    </div>
    <p style="font-size: 13px; color: #64748B;">
      If you were not expecting this invitation, you can safely ignore this email.
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"{inviter_name} invited you to {safe_org_raw} on SiteSecura.",
        cta_text="Accept Team Invitation",
        cta_url=safe_cta_url,
        badge_label="Team Invitation",
        badge_color="#0284C7",
        footer_mode="account",
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_support_ticket_public_reply_email(
    user_name: Optional[str],
    ticket_ref: str,
    ticket_subject: str,
    reply_body: str,
    responder_name: Optional[str] = None,
) -> Tuple[str, str, str]:
    """
    Renders a customer notification email ONLY for public support replies.
    Never exposes internal staff notes.
    """
    app_url = _safe_app_base_url()
    greeting = f"Hello {escape(user_name.strip()[:120])}," if user_name and user_name.strip() else "Hello,"
    clean_ref = escape((ticket_ref or "")[:16].upper())
    safe_subj_raw = (ticket_subject or "Support Ticket").replace("\r", " ").replace("\n", " ").strip()[:120]
    clean_subj = escape(safe_subj_raw)
    clean_responder = escape((responder_name or "SiteSecura Support").strip()[:120])
    clean_reply = escape((reply_body or "").strip()[:2000])

    headline = f"Reply to Support Ticket (#{clean_ref})"
    subject = f"Re: [SiteSecura Support #{ticket_ref[:8].upper()}] {safe_subj_raw}"

    content_html = f"""
    <p style="margin-top: 0;">{greeting}</p>
    <p>Our support team posted a reply on your ticket <strong>#{clean_ref}</strong> ({clean_subj}).</p>
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 8px 0; font-size: 12px; color: #64748B;"><strong>From:</strong> {clean_responder}</p>
      <div style="font-size: 14px; color: #0F172A; white-space: pre-wrap; line-height: 1.55;">{clean_reply}</div>
    </div>
    <p style="font-size: 13px; color: #64748B;">
      Sign in to your SiteSecura dashboard to reply directly to this conversation.
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"New reply on support ticket #{ticket_ref[:8].upper()}.",
        cta_text="View Ticket Conversation",
        cta_url=f"{app_url}/dashboard/support",
        badge_label="Support Update",
        badge_color="#2563EB",
        footer_mode="support",
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_support_ticket_customer_reply_internal_alert(
    organization_name: str,
    ticket_ref: str,
    ticket_subject: str,
    reply_body: str,
    customer_name: Optional[str] = None,
) -> Tuple[str, str, str]:
    """
    Renders an internal staff alert when a customer posts a new reply on an existing support ticket.
    """
    app_url = _safe_app_base_url()
    clean_org = escape((organization_name or "Workspace").strip()[:120])
    clean_ref = escape((ticket_ref or "")[:16].upper())
    clean_customer = escape((customer_name or "Customer").strip()[:120])
    safe_subj_raw = (ticket_subject or "Support Ticket").replace("\r", " ").replace("\n", " ").strip()[:120]
    clean_subj = escape(safe_subj_raw)
    clean_reply = escape((reply_body or "").strip()[:1500])

    headline = f"Customer Reply on Ticket (#{clean_ref})"
    subject = f"[SiteSecura Support Reply] #{ticket_ref[:8].upper()}: {safe_subj_raw}"

    content_html = f"""
    <p style="margin-top: 0;">A customer added a public reply to support ticket <strong>#{clean_ref}</strong>.</p>
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Workspace:</strong> {clean_org}</p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Customer:</strong> {clean_customer}</p>
      <p style="margin: 0 0 10px 0; font-size: 13px; color: #0F172A;"><strong>Subject:</strong> {clean_subj}</p>
      <div style="border-top: 1px solid #E2E8F0; padding-top: 10px; font-size: 13px; color: #334155; white-space: pre-wrap; line-height: 1.5;">{clean_reply}</div>
    </div>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Customer replied to ticket #{ticket_ref[:8].upper()}.",
        cta_text="Respond in Admin Queue",
        cta_url=f"{app_url}/admin/support",
        badge_label="Customer Reply",
        badge_color="#0284C7",
        footer_mode="internal",
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_partner_application_acknowledgement(
    full_name: str,
    application_reference: str,
) -> Tuple[str, str, str]:
    """
    Renders applicant confirmation email strictly after partner application commit.
    Avoids echoing unnecessary sensitive application inputs in outbound email.
    """
    app_url = _safe_app_base_url()
    raw_name = (full_name or "Applicant").replace("\r", " ").replace("\n", " ").strip()[:120]
    clean_name = escape(raw_name)
    raw_ref = (application_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    clean_ref = escape(raw_ref)

    subject = "Your SiteSecura Partner Application Has Been Received"
    headline = "Partner Application Received"

    content_html = f"""
    <p style="margin-top: 0;">Hello {clean_name},</p>
    <p>Thank you for applying to the <strong>SiteSecura Agency Partner Program</strong>.</p>
    <p>We have successfully received your application.</p>
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0; font-size: 13px; color: #0F172A;">
        <strong>Application Reference:</strong> <code>{clean_ref}</code>
      </p>
    </div>
    <p>Our team will review your business details and contact you regarding the next steps.</p>
    <p style="font-size: 13px; color: #64748B;">
      Please note that submitting an application does not automatically approve your participation in the program.
    </p>
    <p style="margin-bottom: 0;">
      Thank you,<br />
      <strong>SiteSecura Team</strong>
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Application {raw_ref} received by SiteSecura.",
        cta_text="Explore Partner Program",
        cta_url=f"{app_url}/partners",
        badge_label="Application Received",
        badge_color="#0284C7",
        footer_mode="partner",
        include_partner_terms=True,
    )

    text_body = (
        f"Hello {raw_name},\n\n"
        "Thank you for applying to the SiteSecura Agency Partner Program.\n\n"
        "We have successfully received your application.\n\n"
        f"Application Reference: {raw_ref}\n\n"
        "Our team will review your business details and contact you regarding the next steps.\n\n"
        "Please note that submitting an application does not automatically approve your participation in the program.\n\n"
        "Thank you,\n\n"
        "SiteSecura Team"
    )
    return subject, html_body, text_body


def render_partner_application_internal_alert(
    *,
    full_name: str,
    business_name: str,
    business_email: str,
    country: str,
    business_type: str,
    client_website_count: str,
    application_reference: str,
    submitted_at: str,
    website_url: Optional[str] = None,
    business_description: Optional[str] = None,
    partnership_interests: Optional[List[str]] = None,
) -> Tuple[str, str, str]:
    """
    Renders internal notification email for SiteSecura staff upon partner application submission.
    Escapes and truncates all untrusted fields before HTML rendering.
    """
    app_url = _safe_app_base_url()
    safe_business_raw = (business_name or "Partner Applicant").replace("\r", " ").replace("\n", " ").strip()[:120]
    subject = f"New Agency Partner Application — {safe_business_raw}"

    clean_name = escape((full_name or "").strip()[:120])
    clean_business = escape(safe_business_raw)
    clean_email = escape((business_email or "").strip()[:255])
    clean_country = escape((country or "").strip()[:100])
    clean_type = escape((business_type or "").strip()[:80])
    clean_count = escape((client_website_count or "").strip()[:32])
    clean_ref = escape((application_reference or "").strip()[:32])
    clean_date = escape((submitted_at or "").strip()[:64])
    clean_website = escape((website_url or "Not supplied").strip()[:300])
    clean_desc = escape((business_description or "").strip()[:1500])

    interests_list = [escape(str(item).strip()[:160]) for item in (partnership_interests or []) if str(item).strip()]
    if interests_list:
        interests_html = (
            "<ul style='margin: 6px 0 0 0; padding-left: 18px; font-size: 13px; color: #334155;'>"
            + "".join(f"<li>{item}</li>" for item in interests_list)
            + "</ul>"
        )
    else:
        interests_html = "<p style='margin: 6px 0 0 0; font-size: 13px; color: #64748B;'>None specified</p>"

    description_section_html = ""
    if clean_desc:
        description_section_html = (
            "<p style=\"margin: 14px 0 6px 0; font-size: 13px; color: #0F172A;\">"
            "<strong>Business Overview &amp; Rollout Plan:</strong></p>"
            f"<div style=\"font-size: 13px; color: #334155; white-space: pre-wrap; line-height: 1.5;\">{clean_desc}</div>"
        )

    content_html = f"""
    <p style="margin-top: 0;">A new Agency Partner Program application has been submitted and is pending manual review.</p>
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Application Reference:</strong> <code>{clean_ref}</code></p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Submitted At:</strong> {clean_date}</p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Applicant Name:</strong> {clean_name}</p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Business Name:</strong> {clean_business}</p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Business Email:</strong> {clean_email}</p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Country:</strong> {clean_country}</p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Business Type:</strong> {clean_type}</p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;"><strong>Website URL:</strong> {clean_website}</p>
      <p style="margin: 0; font-size: 13px; color: #0F172A;"><strong>Active Client Websites:</strong> {clean_count}</p>
    </div>
    <div style="background-color: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0; font-size: 13px; color: #0F172A;"><strong>Partnership Interests:</strong></p>
      {interests_html}
      {description_section_html}
    </div>
    """

    html_body = render_email_envelope(
        headline=f"New Partner Application: {clean_business}",
        content_html=content_html,
        preheader=f"{safe_business_raw} applied to the SiteSecura Agency Partner Program ({clean_ref}).",
        cta_text="Open Admin Console",
        cta_url=f"{app_url}/admin",
        badge_label="Partner Application",
        badge_color="#0284C7",
        footer_mode="internal",
    )
    return subject, html_body, html_to_plain_text(html_body)


def render_partner_application_approved_email(
    full_name: str,
    application_reference: str,
) -> Tuple[str, str, str]:
    """
    Renders applicant approval notification email strictly after status commit.
    Distinguishes application approval from future partner account provisioning.
    """
    app_url = _safe_app_base_url()
    raw_name = (full_name or "Applicant").replace("\r", " ").replace("\n", " ").strip()[:120]
    clean_name = escape(raw_name)
    raw_ref = (application_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    clean_ref = escape(raw_ref)

    subject = "Your SiteSecura Agency Partner Application Has Been Approved"
    headline = "Partner Application Approved"

    content_html = f"""
    <p style="margin-top: 0;">Hello {clean_name},</p>
    <p><strong>Good news!</strong></p>
    <p>Your application to join the <strong>SiteSecura Agency Partner Program</strong> has been approved.</p>
    <div style="background-color: #F0FDF4; border: 1px solid #BBF7D0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0; font-size: 13px; color: #166534;">
        <strong>Application Reference:</strong> <code>{clean_ref}</code>
      </p>
    </div>
    <p>Thank you for your interest in working with SiteSecura.</p>
    <p>
      Our partner onboarding process will provide the next steps for setting up your partner access
      and introducing eligible clients.
    </p>
    <p style="font-size: 13px; color: #475569;">
      Please note that approval of your application and activation of your partner account are
      separate steps. We will share further instructions when your partner account is ready.
    </p>
    <p style="margin-bottom: 0;">
      Regards,<br />
      <strong>SiteSecura Team</strong>
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Application {raw_ref} has been approved.",
        cta_text="Explore Partner Program",
        cta_url=f"{app_url}/partners",
        badge_label="Application Approved",
        badge_color="#16A34A",
        footer_mode="partner",
        include_partner_terms=True,
    )

    text_body = (
        f"Hello {raw_name},\n\n"
        "Good news!\n\n"
        "Your application to join the SiteSecura Agency Partner Program has been approved.\n\n"
        f"Application Reference: {raw_ref}\n\n"
        "Thank you for your interest in working with SiteSecura.\n\n"
        "Our partner onboarding process will provide the next steps for setting up your partner "
        "access and introducing eligible clients.\n\n"
        "Please note that approval of your application and activation of your partner account are "
        "separate steps.\n\n"
        "We will share further instructions when your partner account is ready.\n\n"
        "Regards,\n\n"
        "SiteSecura Team"
    )
    return subject, html_body, text_body


def render_partner_application_rejected_email(
    full_name: str,
    application_reference: str,
) -> Tuple[str, str, str]:
    """
    Renders a respectful, concise partner rejection email strictly after status commit.
    Never accepts or exposes internal admin notes or private rejection reasons.
    """
    app_url = _safe_app_base_url()
    raw_name = (full_name or "Applicant").replace("\r", " ").replace("\n", " ").strip()[:120]
    clean_name = escape(raw_name)
    raw_ref = (application_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    clean_ref = escape(raw_ref)

    subject = "Update on Your SiteSecura Partner Application"
    headline = "Partner Application Update"

    content_html = f"""
    <p style="margin-top: 0;">Hello {clean_name},</p>
    <p>Thank you for applying to the <strong>SiteSecura Agency Partner Program</strong>.</p>
    <p>After reviewing your application, we are unable to approve it at this time.</p>
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0; font-size: 13px; color: #0F172A;">
        <strong>Application Reference:</strong> <code>{clean_ref}</code>
      </p>
    </div>
    <p>
      We appreciate your interest in SiteSecura and the time you took to submit your application.
    </p>
    <p style="margin-bottom: 0;">
      Regards,<br />
      <strong>SiteSecura Team</strong>
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Update on your SiteSecura partner application ({raw_ref}).",
        cta_text="Visit SiteSecura",
        cta_url=f"{app_url}/",
        badge_label="Application Update",
        badge_color="#475569",
        footer_mode="partner",
        include_partner_terms=True,
    )

    text_body = (
        f"Hello {raw_name},\n\n"
        "Thank you for applying to the SiteSecura Agency Partner Program.\n\n"
        "After reviewing your application, we are unable to approve it at this time.\n\n"
        f"Application Reference: {raw_ref}\n\n"
        "We appreciate your interest in SiteSecura and the time you took to submit your application.\n\n"
        "Regards,\n\n"
        "SiteSecura Team"
    )
    return subject, html_body, text_body


def render_partner_invitation_email(
    full_name: str,
    application_reference: str,
    expires_at: str,
    accept_url: str,
    *,
    business_name: Optional[str] = None,
    applicant_email: Optional[str] = None,
    support_email: Optional[str] = None,
    is_test_preview: bool = False,
) -> Tuple[str, str, str]:
    """
    Renders the time-limited partner invitation email containing a single-use cryptographic link.
    Preserves light theme readability without requiring remote image loads and links only
    verified public SiteSecura routes.
    """
    app_url = _safe_app_base_url()
    raw_name = (full_name or "Partner Applicant").replace("\r", " ").replace("\n", " ").strip()[:120]
    clean_name = escape(raw_name)
    raw_business = (business_name or "").replace("\r", " ").replace("\n", " ").strip()[:200]
    clean_business = escape(raw_business) if raw_business else ""
    raw_email = (applicant_email or "").replace("\r", "").replace("\n", "").strip()[:255]
    clean_email = escape(raw_email) if raw_email else ""
    raw_ref = (application_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    clean_ref = escape(raw_ref)
    raw_exp = (expires_at or "").replace("\r", "").replace("\n", "").strip()[:64]
    clean_exp = escape(raw_exp)
    raw_support = (support_email or "support@sitesecura.com").replace("\r", "").replace("\n", "").strip()[:255]
    clean_support = escape(raw_support)

    safe_cta_url = validate_cta_url(accept_url, require_https=True) or f"{app_url}/partner/accept-invitation"
    clean_cta_url = escape(safe_cta_url)

    base_subject = "You're Invited to Join the SiteSecura Agency Partner Program"
    subject = f"[TEST PREVIEW] {base_subject}" if is_test_preview else base_subject
    headline = "Activate Your SiteSecura Partner Account"

    test_banner_html = ""
    test_banner_text = ""
    if is_test_preview:
        test_banner_html = """
        <div style="background-color: #FFFBEB; border: 1px solid #FDE68A; border-radius: 8px; padding: 12px 16px; margin: 0 0 18px 0;">
          <p style="margin: 0; font-size: 12px; color: #92400E; line-height: 1.5;">
            <strong>Admin Test Preview:</strong> This email is a non-activating template preview generated from SiteSecura Admin. No live invitation token was minted or modified.
          </p>
        </div>
        """
        test_banner_text = (
            "[ADMIN TEST PREVIEW - NON-ACTIVATING]\n"
            "No live invitation token was minted or modified.\n\n"
        )

    optional_rows_html = ""
    optional_rows_text = ""
    if clean_business:
        optional_rows_html += f"""
        <tr>
          <td style="padding: 6px 0; font-size: 13px; color: #64748B; width: 170px; vertical-align: top;">Agency / Business</td>
          <td style="padding: 6px 0; font-size: 13px; color: #142238; font-weight: 600;">{clean_business}</td>
        </tr>
        """
        optional_rows_text += f"Agency / Business: {raw_business}\n"
    if clean_email:
        optional_rows_html += f"""
        <tr>
          <td style="padding: 6px 0; font-size: 13px; color: #64748B; width: 170px; vertical-align: top;">Registered Email</td>
          <td style="padding: 6px 0; font-size: 13px; color: #142238;">{clean_email}</td>
        </tr>
        """
        optional_rows_text += f"Registered Email: {raw_email}\n"

    content_html = f"""
    {test_banner_html}
    <p style="margin-top: 0; color: #142238;">Hello {clean_name},</p>
    <p style="color: #334155;">
      Your application to the <strong>SiteSecura Agency Partner Program</strong> has been reviewed and approved.
      You can now activate your dedicated Agency Partner workspace using the single-use invitation link in this email.
    </p>

    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 10px; padding: 16px 18px; margin: 18px 0;">
      <p style="margin: 0 0 10px 0; font-size: 12px; font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; color: #0369A1;">
        Invitation Summary
      </p>
      <table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="border-collapse: collapse;">
        {optional_rows_html}
        <tr>
          <td style="padding: 6px 0; font-size: 13px; color: #64748B; width: 170px; vertical-align: top;">Application Reference</td>
          <td style="padding: 6px 0; font-size: 13px; color: #142238;"><code style="background-color: #E2E8F0; padding: 2px 6px; border-radius: 4px; color: #0F172A;">{clean_ref}</code></td>
        </tr>
        <tr>
          <td style="padding: 6px 0; font-size: 13px; color: #64748B; width: 170px; vertical-align: top;">Invitation Expires</td>
          <td style="padding: 6px 0; font-size: 13px; color: #142238; font-weight: 600;">{clean_exp}</td>
        </tr>
      </table>
    </div>

    <div style="background-color: #EFF7FF; border: 1px solid #BAE6FD; border-radius: 10px; padding: 16px 18px; margin: 18px 0;">
      <p style="margin: 0 0 8px 0; font-size: 13px; color: #0C4A6E;"><strong>Partner Commission Structure</strong></p>
      <ul style="margin: 0 0 10px 0; padding-left: 18px; font-size: 13px; color: #142238; line-height: 1.65;">
        <li><strong>50% on the first eligible subscription payment</strong> for each active referred client.</li>
        <li><strong>20% on subsequent eligible recurring subscription payments</strong> for the lifetime of the active attributed subscription.</li>
      </ul>
      <p style="margin: 0; font-size: 12px; color: #475569; line-height: 1.55;">
        Commission eligibility applies to eligible subscription revenue (excluding applicable taxes and refunds) after verified client attribution and partner program terms.
      </p>
    </div>

    <div style="margin: 20px 0 18px 0;">
      <p style="margin: 0 0 10px 0; font-size: 14px; font-weight: 700; color: #142238;">How to Activate Your Partner Workspace</p>
      <ol style="margin: 0; padding-left: 20px; font-size: 13px; color: #334155; line-height: 1.7;">
        <li>Select the <strong>Activate Your Partner Account</strong> button below before the invitation expires.</li>
        <li>Sign in with your existing verified SiteSecura account or create one using your approved partner email address.</li>
        <li>Confirm the invitation to provision your isolated Agency Partner Portal.</li>
        <li>Add your payout profile (Bank Transfer or UPI) for manual SiteSecura finance verification.</li>
        <li>Submit client referrals directly from your Partner Dashboard and track attribution and payouts.</li>
      </ol>
    </div>

    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 12px 14px; margin: 16px 0;">
      <p style="margin: 0 0 4px 0; font-size: 12px; color: #142238;"><strong>Security Notice</strong></p>
      <p style="margin: 0; font-size: 12px; color: #475569; line-height: 1.55;">
        This invitation link is single-use, time-limited, and intended solely for the approved applicant. Do not forward this message. If you did not apply to the SiteSecura Agency Partner Program, contact <a href="mailto:{clean_support}" style="color: #0284C7; text-decoration: none;">{clean_support}</a>.
      </p>
    </div>

    <p style="font-size: 12px; color: #64748B; margin: 14px 0;">
      If the activation button does not open automatically, copy and paste this URL into your browser:<br />
      <span style="word-break: break-all; color: #0369A1;">{clean_cta_url}</span>
    </p>

    <p style="font-size: 12px; color: #64748B; border-top: 1px solid #E2E8F0; padding-top: 12px; margin-top: 16px;">
      Need assistance? Reach us at <a href="mailto:{clean_support}" style="color: #0284C7; text-decoration: none;">{clean_support}</a>.
      <span style="margin-left: 8px;">
        <a href="{app_url}/" style="color: #475569; text-decoration: none;">Home</a> &middot;
        <a href="{app_url}/partners" style="color: #475569; text-decoration: none;">Partner Program</a> &middot;
        <a href="{app_url}/partners/terms" style="color: #475569; text-decoration: none;">Partner Terms</a> &middot;
        <a href="{app_url}/privacy" style="color: #475569; text-decoration: none;">Privacy</a> &middot;
        <a href="{app_url}/terms" style="color: #475569; text-decoration: none;">Site Terms</a>
      </span>
    </p>

    <p style="margin-bottom: 0; color: #142238;">
      Regards,<br />
      <strong>SiteSecura Partner Team</strong>
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Activate your SiteSecura Partner workspace ({raw_ref}).",
        cta_text="Activate Your Partner Account",
        cta_url=safe_cta_url,
        badge_label="Test Preview" if is_test_preview else "Partner Invitation",
        badge_color="#D97706" if is_test_preview else "#0284C7",
        footer_mode="partner",
        include_partner_terms=True,
    )

    text_body = (
        f"{test_banner_text}"
        f"Hello {raw_name},\n\n"
        "Your application to the SiteSecura Agency Partner Program has been reviewed and approved.\n"
        "You can now activate your dedicated Agency Partner workspace using the single-use invitation link below.\n\n"
        "Invitation Summary:\n"
        f"{optional_rows_text}"
        f"Application Reference: {raw_ref}\n"
        f"Invitation Expires: {raw_exp}\n\n"
        "Activate Your Partner Account:\n"
        f"{safe_cta_url}\n\n"
        "Partner Commission Structure:\n"
        "- 50% on the first eligible subscription payment for each active referred client.\n"
        "- 20% on subsequent eligible recurring subscription payments for the lifetime of the active attributed subscription.\n"
        "Commission eligibility applies to eligible subscription revenue (excluding applicable taxes and refunds) after verified client attribution and partner program terms.\n\n"
        "Next Steps:\n"
        "1. Open the activation link before the invitation expires.\n"
        "2. Sign in with your verified SiteSecura account or create one using your approved partner email address.\n"
        "3. Confirm the invitation to provision your isolated Agency Partner Portal.\n"
        "4. Add your payout profile (Bank Transfer or UPI) for manual SiteSecura verification.\n"
        "5. Submit client referrals directly from your Partner Dashboard and track attribution and payouts.\n\n"
        "Security Notice: This link is single-use and time-limited. Do not forward this email.\n"
        f"Questions or support: {raw_support}\n"
        f"Resources: {app_url}/ | {app_url}/partners | {app_url}/partners/terms | {app_url}/privacy | {app_url}/terms\n\n"
        "Regards,\n\n"
        "SiteSecura Partner Team"
    )
    return subject, html_body, text_body


def render_partner_activation_confirmation_email(
    full_name: str,
    business_name: str,
    partner_reference: str,
) -> Tuple[str, str, str]:
    """
    Renders confirmation email after partner account activation completes cleanly.
    Never exposes invitation or authentication tokens.
    """
    app_url = _safe_app_base_url()
    raw_name = (full_name or "Partner").replace("\r", " ").replace("\n", " ").strip()[:120]
    clean_name = escape(raw_name)
    raw_business = (business_name or "Partner Business").replace("\r", " ").replace("\n", " ").strip()[:160]
    clean_business = escape(raw_business)
    raw_ref = (partner_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    clean_ref = escape(raw_ref)

    subject = "Your SiteSecura Partner Account Is Active"
    headline = "Welcome to Your SiteSecura Partner Workspace"
    dashboard_url = f"{app_url}/partner/dashboard"

    content_html = f"""
    <p style="margin-top: 0;">Hello {clean_name},</p>
    <p>
      Your SiteSecura Agency Partner account for <strong>{clean_business}</strong> is now active.
    </p>
    <div style="background-color: #F0FDF4; border: 1px solid #BBF7D0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #166534;">
        <strong>Partner Reference:</strong> <code>{clean_ref}</code>
      </p>
      <p style="margin: 0; font-size: 13px; color: #166534;">
        <strong>Account Status:</strong> Active
      </p>
    </div>
    <p>Here is how to get started in your Partner Dashboard:</p>
    <ol style="margin: 8px 0 16px 0; padding-left: 20px; font-size: 13px; color: #334155; line-height: 1.6;">
      <li>Sign in with your verified business account and review your Partner Profile.</li>
      <li>Review the 50% first-payment and 20% recurring commission structure and program terms.</li>
      <li>Submit verified client referrals and track attribution and commissions live in your Partner Workspace.</li>
    </ol>
    <p style="margin-bottom: 0;">
      Regards,<br />
      <strong>SiteSecura Team</strong>
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Partner account {raw_ref} is now active.",
        cta_text="Open Partner Dashboard",
        cta_url=dashboard_url,
        badge_label="Partner Active",
        badge_color="#16A34A",
        footer_mode="partner",
        include_partner_terms=True,
    )

    text_body = (
        f"Hello {raw_name},\n\n"
        f"Your SiteSecura Agency Partner account for {raw_business} is now active.\n\n"
        f"Partner Reference: {raw_ref}\n"
        "Account Status: Active\n\n"
        f"Access your Partner Dashboard: {dashboard_url}\n"
        f"Agency Partner Program Terms: {app_url}/partners/terms\n\n"
        "Next steps:\n"
        "1. Review your approved Partner Profile in the workspace.\n"
        "2. Review the 50% first-payment and 20% recurring commission structure.\n"
        "3. Submit client referrals and add your verified payout profile.\n\n"
        "Regards,\n\n"
        "SiteSecura Team"
    )
    return subject, html_body, text_body


def render_partner_referral_customer_confirmation_email(
    partner_business_name: str,
    customer_business_name: str,
    submitted_website_domain: str,
    referral_reference: str,
    expires_at: str,
    confirm_url: str,
    *,
    customer_contact_name: Optional[str] = None,
) -> Tuple[str, str, str]:
    """
    Renders the customer confirmation request sent when an active partner submits a client referral.
    """
    app_url = _safe_app_base_url()
    raw_partner = (partner_business_name or "SiteSecura Partner").replace("\r", " ").replace("\n", " ").strip()[:160]
    clean_partner = escape(raw_partner)
    raw_customer = (customer_business_name or "Your Business").replace("\r", " ").replace("\n", " ").strip()[:160]
    clean_customer = escape(raw_customer)
    raw_contact = (customer_contact_name or "").replace("\r", " ").replace("\n", " ").strip()[:120]
    greeting_html = f"Hello {escape(raw_contact)}," if raw_contact else "Hello,"
    greeting_text = f"Hello {raw_contact}," if raw_contact else "Hello,"
    raw_domain = (submitted_website_domain or "").replace("\r", " ").replace("\n", " ").strip()[:160]
    clean_domain = escape(raw_domain)
    raw_ref = (referral_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    clean_ref = escape(raw_ref)
    raw_exp = (expires_at or "").replace("\r", "").replace("\n", "").strip()[:64]
    clean_exp = escape(raw_exp)
    raw_cta_candidate = (confirm_url or "").strip() or f"{app_url}/partner/confirm-referral"
    safe_cta_url = validate_cta_url(raw_cta_candidate, require_https=True)
    clean_cta_url = escape(safe_cta_url)

    subject = f"Confirm Your SiteSecura Introduction from {raw_partner}"
    headline = "Confirm Your Partner Introduction"

    content_html = f"""
    <p style="margin-top: 0;">{greeting_html}</p>
    <p>
      <strong>{clean_partner}</strong> has introduced your business (<strong>{clean_customer}</strong>,
      website <code>{clean_domain}</code>) to <strong>SiteSecura</strong> under our Agency Partner Program.
    </p>
    <p>
      Customer confirmation is required before SiteSecura reviews or associates your organization with an
      agency partner. Confirming simply verifies that you recognize this introduction and wish to connect your
      SiteSecura organization for attribution review &mdash; it does not purchase a subscription, bill your
      account, or grant the partner administrative access to your workspace.
    </p>
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 8px 0; font-size: 13px; color: #0F172A;">
        <strong>Referring Agency:</strong> {clean_partner}
      </p>
      <p style="margin: 0 0 8px 0; font-size: 13px; color: #0F172A;">
        <strong>Referred Business:</strong> {clean_customer}
      </p>
      <p style="margin: 0 0 8px 0; font-size: 13px; color: #0F172A;">
        <strong>Submitted Website:</strong> <code>{clean_domain}</code>
      </p>
      <p style="margin: 0 0 8px 0; font-size: 13px; color: #0F172A;">
        <strong>Referral Reference:</strong> <code>{clean_ref}</code>
      </p>
      <p style="margin: 0; font-size: 13px; color: #0F172A;">
        <strong>Confirmation Link Expires:</strong> {clean_exp}
      </p>
    </div>
    <p style="font-size: 13px; color: #475569;">
      This single-use link expires on <strong>{clean_exp}</strong>. If you do not recognize this introduction,
      open the link and select <strong>Decline Introduction</strong>, or contact
      <a href="mailto:support@sitesecura.com" style="color: #2563EB; text-decoration: underline;">support@sitesecura.com</a>.
    </p>
    <p style="font-size: 12px; color: #64748B; margin: 14px 0;">
      If the confirmation button does not open automatically, copy and paste this URL into your browser:<br />
      <span style="word-break: break-all; color: #0369A1;">{clean_cta_url}</span>
    </p>
    <p style="margin-bottom: 0;">
      Regards,<br />
      <strong>SiteSecura Partner Team</strong>
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"{raw_partner} introduced {raw_customer} to SiteSecura (Ref: {raw_ref}).",
        cta_text="Review & Confirm Referral",
        cta_url=safe_cta_url,
        badge_label="Referral Confirmation",
        badge_color="#0284C7",
        footer_mode="partner",
        include_partner_terms=True,
    )

    text_body = (
        f"{greeting_text}\n\n"
        f"{raw_partner} has introduced your business ({raw_customer}, website {raw_domain}) to SiteSecura under our Agency Partner Program.\n\n"
        "Why confirmation is required: SiteSecura requires verified customer confirmation before reviewing or linking any organization with a referring partner.\n"
        "Confirming does not purchase a subscription, bill your account, or grant partner administrative access.\n\n"
        f"Referring Agency: {raw_partner}\n"
        f"Referred Business: {raw_customer}\n"
        f"Submitted Website: {raw_domain}\n"
        f"Referral Reference: {raw_ref}\n"
        f"Confirmation Link Expires: {raw_exp}\n\n"
        "Review and confirm (or decline) this referral using the secure single-use link below:\n"
        f"{safe_cta_url}\n\n"
        f"Need help or do not recognize this introduction? Email support@sitesecura.com\n"
        f"Agency Partner Program Terms: {app_url}/partners/terms\n"
        f"Privacy Policy: {app_url}/privacy\n\n"
        "Regards,\n\n"
        "SiteSecura Partner Team"
    )
    return subject, html_body, text_body


def render_partner_referral_customer_confirmed_email(
    referral_reference: str,
    customer_business_name: str,
    partner_business_name: str,
) -> Tuple[str, str, str]:
    """Renders acknowledgement email after customer confirms a partner referral."""
    app_url = _safe_app_base_url()
    raw_ref = (referral_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    clean_ref = escape(raw_ref)
    raw_customer = (customer_business_name or "Your Business").replace("\r", " ").replace("\n", " ").strip()[:160]
    clean_customer = escape(raw_customer)
    raw_partner = (partner_business_name or "SiteSecura Partner").replace("\r", " ").replace("\n", " ").strip()[:160]
    clean_partner = escape(raw_partner)
    dashboard_url = f"{app_url}/dashboard"

    subject = f"Referral Confirmation Received ({raw_ref})"
    headline = "Your Referral Confirmation Is Under Review"

    content_html = f"""
    <p style="margin-top: 0;">Hello,</p>
    <p>
      Thank you for confirming the partner introduction from <strong>{clean_partner}</strong>
      for <strong>{clean_customer}</strong>.
    </p>
    <div style="background-color: #F0F9FF; border: 1px solid #BAE6FD; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0C4A6E;">
        <strong>Referral Reference:</strong> <code>{clean_ref}</code>
      </p>
      <p style="margin: 0; font-size: 13px; color: #0C4A6E;">
        <strong>Status:</strong> Pending SiteSecura Review
      </p>
    </div>
    <p>
      Our team will complete standard attribution checks and notify you once review is finalized.
    </p>
    <p style="margin-bottom: 0;">
      Regards,<br />
      <strong>SiteSecura Team</strong>
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Referral {raw_ref} confirmation received.",
        cta_text="Open SiteSecura Dashboard",
        cta_url=dashboard_url,
        badge_label="Confirmation Received",
        badge_color="#0284C7",
        footer_mode="partner",
        include_partner_terms=True,
    )

    text_body = (
        "Hello,\n\n"
        f"Thank you for confirming the partner introduction from {raw_partner} for {raw_customer}.\n\n"
        f"Referral Reference: {raw_ref}\n"
        "Status: Pending SiteSecura Review\n\n"
        f"Open your dashboard: {dashboard_url}\n\n"
        "Regards,\n\n"
        "SiteSecura Team"
    )
    return subject, html_body, text_body


def render_partner_referral_attribution_approved_email(
    referral_reference: str,
    customer_business_name: str,
    partner_business_name: str,
    organization_name: str,
) -> Tuple[str, str, str]:
    """Renders customer notification when partner attribution is approved by an administrator."""
    app_url = _safe_app_base_url()
    raw_ref = (referral_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    clean_ref = escape(raw_ref)
    raw_partner = (partner_business_name or "SiteSecura Partner").replace("\r", " ").replace("\n", " ").strip()[:160]
    clean_partner = escape(raw_partner)
    raw_org = (organization_name or customer_business_name or "Your Organization").replace("\r", " ").replace("\n", " ").strip()[:160]
    clean_org = escape(raw_org)
    dashboard_url = f"{app_url}/dashboard"

    subject = f"Partner Attribution Confirmed ({raw_ref})"
    headline = "Organization Linked With Agency Partner"

    content_html = f"""
    <p style="margin-top: 0;">Hello,</p>
    <p>
      SiteSecura has completed review for referral <code>{clean_ref}</code> and confirmed attribution
      between <strong>{clean_org}</strong> and agency partner <strong>{clean_partner}</strong>.
    </p>
    <div style="background-color: #F0FDF4; border: 1px solid #BBF7D0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #166534;">
        <strong>Referral Reference:</strong> <code>{clean_ref}</code>
      </p>
      <p style="margin: 0; font-size: 13px; color: #166534;">
        <strong>Status:</strong> Approved
      </p>
    </div>
    <p style="margin-bottom: 0;">
      Regards,<br />
      <strong>SiteSecura Team</strong>
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Referral {raw_ref} attribution is approved.",
        cta_text="Open Organization Dashboard",
        cta_url=dashboard_url,
        badge_label="Attribution Approved",
        badge_color="#16A34A",
        footer_mode="partner",
        include_partner_terms=True,
    )

    text_body = (
        "Hello,\n\n"
        f"SiteSecura has approved referral {raw_ref} linking {raw_org} with agency partner {raw_partner}.\n\n"
        f"Open your dashboard: {dashboard_url}\n\n"
        "Regards,\n\n"
        "SiteSecura Team"
    )
    return subject, html_body, text_body


def render_partner_referral_outcome_update_email(
    referral_reference: str,
    customer_business_name: str,
    outcome: str,
) -> Tuple[str, str, str]:
    """Renders safe customer-facing update when a referral is declined or closed without attribution."""
    app_url = _safe_app_base_url()
    raw_ref = (referral_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    clean_ref = escape(raw_ref)
    raw_customer = (customer_business_name or "Your Business").replace("\r", " ").replace("\n", " ").strip()[:160]
    clean_customer = escape(raw_customer)
    raw_outcome = (outcome or "closed").replace("\r", " ").replace("\n", " ").strip()[:240]
    dashboard_url = f"{app_url}/dashboard"

    if raw_outcome.lower() == "declined":
        summary_msg = "Your preference to decline the partner referral introduction has been recorded."
        badge_label = "Referral Declined"
    elif raw_outcome.lower() in {"rejected", "not_approved", "closed"}:
        summary_msg = "This partner referral introduction could not be approved for partner attribution."
        badge_label = "Referral Closed"
    else:
        summary_msg = raw_outcome
        badge_label = "Referral Update"

    clean_summary = escape(summary_msg)
    subject = f"Update on Your SiteSecura Referral ({raw_ref})"
    headline = "Partner Referral Status Update"

    content_html = f"""
    <p style="margin-top: 0;">Hello,</p>
    <p>
      We are writing to share an update regarding referral <code>{clean_ref}</code> for
      <strong>{clean_customer}</strong>.
    </p>
    <p>{clean_summary}</p>
    <p style="font-size: 13px; color: #475569;">
      Your SiteSecura account and website monitoring access remain unchanged.
    </p>
    <p style="margin-bottom: 0;">
      Regards,<br />
      <strong>SiteSecura Team</strong>
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Update on SiteSecura referral {raw_ref}.",
        cta_text="Open SiteSecura Dashboard",
        cta_url=dashboard_url,
        badge_label=badge_label,
        badge_color="#64748B",
        footer_mode="partner",
        include_partner_terms=True,
    )

    text_body = (
        "Hello,\n\n"
        f"Update regarding SiteSecura referral {raw_ref} for {raw_customer}:\n"
        f"{summary_msg}\n\n"
        f"Open your dashboard: {dashboard_url}\n\n"
        "Regards,\n\n"
        "SiteSecura Team"
    )
    return subject, html_body, text_body


def render_partner_referral_partner_status_email(
    partner_name: str,
    referral_reference: str,
    customer_business_name: str,
    new_status: str,
    safe_reason: Optional[str] = None,
) -> Tuple[str, str, str]:
    """Renders partner-facing referral milestone notification without leaking internal review notes."""
    app_url = _safe_app_base_url()
    raw_partner = (partner_name or "Partner").replace("\r", " ").replace("\n", " ").strip()[:120]
    clean_partner = escape(raw_partner)
    raw_ref = (referral_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    clean_ref = escape(raw_ref)
    raw_customer = (customer_business_name or "Client").replace("\r", " ").replace("\n", " ").strip()[:160]
    clean_customer = escape(raw_customer)
    raw_status = (new_status or "").replace("\r", "").replace("\n", "").strip().lower()
    raw_reason = (safe_reason or "").replace("\r", " ").replace("\n", " ").strip()[:240]
    clean_reason = escape(raw_reason)
    referrals_url = f"{app_url}/partner/referrals"

    status_labels = {
        "customer_confirmed": ("Customer Confirmed", "#0284C7", "The customer confirmed the referral introduction and selected an eligible organization."),
        "customer_declined": ("Customer Declined", "#DC2626", "The customer declined the referral introduction."),
        "declined": ("Customer Declined", "#DC2626", "The customer declined the referral introduction."),
        "approved": ("Attribution Approved", "#16A34A", "SiteSecura approved attribution for this referral."),
        "rejected": ("Referral Rejected", "#DC2626", "This referral was not approved for attribution."),
    }
    label, badge_color, desc = status_labels.get(
        raw_status,
        ("Status Updated", "#0284C7", f"The referral status changed to {raw_status or 'updated'}."),
    )
    clean_label = escape(label)
    clean_desc = escape(desc)

    reason_block_html = ""
    reason_text = ""
    if raw_reason:
        reason_block_html = f'<p style="margin: 8px 0 0 0; font-size: 13px; color: #334155;"><strong>Note:</strong> {clean_reason}</p>'
        reason_text = f"\nNote: {raw_reason}\n"

    subject = f"Partner Referral {raw_ref}: {label}"
    headline = f"Referral Update — {label}"

    content_html = f"""
    <p style="margin-top: 0;">Hello {clean_partner},</p>
    <p>{clean_desc}</p>
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;">
        <strong>Referral Reference:</strong> <code>{clean_ref}</code>
      </p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;">
        <strong>Client Business:</strong> {clean_customer}
      </p>
      <p style="margin: 0; font-size: 13px; color: #0F172A;">
        <strong>Status:</strong> {clean_label}
      </p>
      {reason_block_html}
    </div>
    <p style="margin-bottom: 0;">
      Regards,<br />
      <strong>SiteSecura Partner Team</strong>
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Referral {raw_ref} status: {label}.",
        cta_text="View Partner Referrals",
        cta_url=referrals_url,
        badge_label=label,
        badge_color=badge_color,
        footer_mode="partner",
        include_partner_terms=True,
    )

    text_body = (
        f"Hello {raw_partner},\n\n"
        f"{desc}\n\n"
        f"Referral Reference: {raw_ref}\n"
        f"Client Business: {raw_customer}\n"
        f"Status: {label}\n"
        f"{reason_text}\n"
        f"View your referrals: {referrals_url}\n\n"
        "Regards,\n\n"
        "SiteSecura Partner Team"
    )
    return subject, html_body, text_body


def _render_partner_commission_earned_email(
    *,
    is_first_payment: bool,
    partner_name: str,
    entry_reference: str,
    customer_organization_name: str,
    eligible_amount_display: str,
    commission_amount_display: str,
    commission_rate_percent: str,
    currency: str,
    status_label: str,
) -> Tuple[str, str, str]:
    app_url = _safe_app_base_url()
    raw_partner = (partner_name or "Partner").replace("\r", " ").replace("\n", " ").strip()[:120]
    raw_ref = (entry_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    raw_org = (customer_organization_name or "Customer Organization").replace("\r", " ").replace("\n", " ").strip()[:160]
    raw_elig = (eligible_amount_display or "").replace("\r", " ").replace("\n", " ").strip()[:40]
    raw_comm = (commission_amount_display or "").replace("\r", " ").replace("\n", " ").strip()[:40]
    raw_rate = (commission_rate_percent or ("50%" if is_first_payment else "20%")).replace("\r", "").replace("\n", "").strip()[:16]
    raw_curr = (currency or "USD").replace("\r", "").replace("\n", "").strip()[:10]
    raw_status = (status_label or "pending").replace("\r", " ").replace("\n", " ").strip()[:40]

    clean_partner = escape(raw_partner)
    clean_ref = escape(raw_ref)
    clean_org = escape(raw_org)
    clean_elig = escape(raw_elig)
    clean_comm = escape(raw_comm)
    clean_rate = escape(raw_rate)
    clean_curr = escape(raw_curr)
    clean_status = escape(raw_status)
    commissions_url = f"{app_url}/partner/commissions"

    if is_first_payment:
        subject = f"First-Payment Commission Recorded ({raw_ref}): {raw_comm}"
        headline = "First-Payment Partner Commission Recorded"
        intro = (
            f"A referred customer organization (<strong>{clean_org}</strong>) completed its first eligible "
            f"subscription payment, earning your {clean_rate} first-payment partner commission."
        )
        intro_text = (
            f"A referred customer organization ({raw_org}) completed its first eligible subscription payment, "
            f"earning your {raw_rate} first-payment partner commission."
        )
        badge_label = "First Payment (50%)"
        badge_color = "#16A34A"
    else:
        subject = f"Recurring Commission Recorded ({raw_ref}): {raw_comm}"
        headline = "Recurring Partner Commission Recorded"
        intro = (
            f"Referred customer organization <strong>{clean_org}</strong> completed an eligible recurring "
            f"subscription payment, earning your {clean_rate} recurring partner commission."
        )
        intro_text = (
            f"Referred customer organization {raw_org} completed an eligible recurring subscription payment, "
            f"earning your {raw_rate} recurring partner commission."
        )
        badge_label = "Recurring (20%)"
        badge_color = "#2563EB"

    content_html = f"""
    <p style="margin-top: 0;">Hello {clean_partner},</p>
    <p>{intro}</p>
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;">
        <strong>Ledger Reference:</strong> <code>{clean_ref}</code>
      </p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;">
        <strong>Customer Organization:</strong> {clean_org}
      </p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;">
        <strong>Eligible Revenue ({clean_curr}):</strong> {clean_elig}
      </p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;">
        <strong>Commission Rate:</strong> {clean_rate}
      </p>
      <p style="margin: 0 0 6px 0; font-size: 14px; color: #0F172A;">
        <strong>Recorded Commission:</strong> {clean_comm}
      </p>
      <p style="margin: 0; font-size: 13px; color: #475569;">
        <strong>Ledger Status:</strong> {clean_status}
      </p>
    </div>
    <p style="margin-bottom: 0;">
      Regards,<br />
      <strong>SiteSecura Partner Team</strong>
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Commission {raw_ref}: {raw_comm} recorded.",
        cta_text="View Partner Commissions",
        cta_url=commissions_url,
        badge_label=badge_label,
        badge_color=badge_color,
        footer_mode="partner",
        include_partner_terms=True,
    )

    text_body = (
        f"Hello {raw_partner},\n\n"
        f"{intro_text}\n\n"
        f"Ledger Reference: {raw_ref}\n"
        f"Customer Organization: {raw_org}\n"
        f"Eligible Revenue ({raw_curr}): {raw_elig}\n"
        f"Commission Rate: {raw_rate}\n"
        f"Recorded Commission: {raw_comm}\n"
        f"Ledger Status: {raw_status}\n\n"
        f"View your commissions: {commissions_url}\n\n"
        "Regards,\n\n"
        "SiteSecura Partner Team"
    )
    return subject, html_body, text_body


def render_partner_commission_first_email(
    *,
    partner_name: str,
    entry_reference: str,
    customer_organization_name: str,
    eligible_amount_display: str,
    commission_amount_display: str,
    commission_rate_percent: str = "50%",
    currency: str = "USD",
    status_label: str = "pending",
) -> Tuple[str, str, str]:
    return _render_partner_commission_earned_email(
        is_first_payment=True,
        partner_name=partner_name,
        entry_reference=entry_reference,
        customer_organization_name=customer_organization_name,
        eligible_amount_display=eligible_amount_display,
        commission_amount_display=commission_amount_display,
        commission_rate_percent=commission_rate_percent,
        currency=currency,
        status_label=status_label,
    )


def render_partner_commission_recurring_email(
    *,
    partner_name: str,
    entry_reference: str,
    customer_organization_name: str,
    eligible_amount_display: str,
    commission_amount_display: str,
    commission_rate_percent: str = "20%",
    currency: str = "USD",
    status_label: str = "pending",
) -> Tuple[str, str, str]:
    return _render_partner_commission_earned_email(
        is_first_payment=False,
        partner_name=partner_name,
        entry_reference=entry_reference,
        customer_organization_name=customer_organization_name,
        eligible_amount_display=eligible_amount_display,
        commission_amount_display=commission_amount_display,
        commission_rate_percent=commission_rate_percent,
        currency=currency,
        status_label=status_label,
    )


def render_partner_commission_reversed_email(
    *,
    partner_name: str,
    entry_reference: str,
    original_entry_reference: str,
    customer_organization_name: str,
    reversal_type_label: str,
    commission_amount_display: str,
    currency: str,
    reason_summary: str,
) -> Tuple[str, str, str]:
    app_url = _safe_app_base_url()
    raw_partner = (partner_name or "Partner").replace("\r", " ").replace("\n", " ").strip()[:120]
    raw_ref = (entry_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    raw_orig = (original_entry_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    raw_org = (customer_organization_name or "Customer Organization").replace("\r", " ").replace("\n", " ").strip()[:160]
    raw_type = (reversal_type_label or "Commission Reversal").replace("\r", " ").replace("\n", " ").strip()[:60]
    raw_comm = (commission_amount_display or "").replace("\r", " ").replace("\n", " ").strip()[:40]
    raw_curr = (currency or "USD").replace("\r", "").replace("\n", "").strip()[:10]
    raw_reason = (reason_summary or "Eligible revenue was reversed.").replace("\r", " ").replace("\n", " ").strip()[:300]

    clean_partner = escape(raw_partner)
    clean_ref = escape(raw_ref)
    clean_orig = escape(raw_orig)
    clean_org = escape(raw_org)
    clean_type = escape(raw_type)
    clean_comm = escape(raw_comm)
    clean_curr = escape(raw_curr)
    clean_reason = escape(raw_reason)
    commissions_url = f"{app_url}/partner/commissions"

    subject = f"Partner Commission Reversal Recorded ({raw_ref})"
    headline = f"Partner Commission Ledger Update — {raw_type}"

    content_html = f"""
    <p style="margin-top: 0;">Hello {clean_partner},</p>
    <p>{clean_reason}</p>
    <div style="background-color: #FEF2F2; border: 1px solid #FECACA; border-radius: 8px; padding: 16px; margin: 16px 0;">
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #7F1D1D;">
        <strong>Reversal Reference:</strong> <code>{clean_ref}</code>
      </p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #7F1D1D;">
        <strong>Original Entry:</strong> <code>{clean_orig}</code>
      </p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #7F1D1D;">
        <strong>Customer Organization:</strong> {clean_org}
      </p>
      <p style="margin: 0 0 6px 0; font-size: 13px; color: #7F1D1D;">
        <strong>Reversal Type:</strong> {clean_type} ({clean_curr})
      </p>
      <p style="margin: 0; font-size: 14px; color: #7F1D1D;">
        <strong>Ledger Adjustment:</strong> {clean_comm}
      </p>
    </div>
    <p style="margin-bottom: 0;">
      Regards,<br />
      <strong>SiteSecura Partner Team</strong>
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=f"Commission reversal {raw_ref}: {raw_comm}.",
        cta_text="View Partner Commissions",
        cta_url=commissions_url,
        badge_label=raw_type,
        badge_color="#DC2626",
        footer_mode="partner",
        include_partner_terms=True,
    )

    text_body = (
        f"Hello {raw_partner},\n\n"
        f"{raw_reason}\n\n"
        f"Reversal Reference: {raw_ref}\n"
        f"Original Entry: {raw_orig}\n"
        f"Customer Organization: {raw_org}\n"
        f"Reversal Type: {raw_type} ({raw_curr})\n"
        f"Ledger Adjustment: {raw_comm}\n\n"
        f"View your commissions: {commissions_url}\n\n"
        "Regards,\n\n"
        "SiteSecura Partner Team"
    )
    return subject, html_body, text_body


def _render_partner_payout_email(
    *,
    subject: str,
    headline: str,
    badge_label: str,
    badge_color: str,
    partner_name: str,
    intro: str,
    details: List[Tuple[str, str]],
    cta_text: str,
    cta_url: str,
    extra_note: Optional[str] = None,
) -> Tuple[str, str, str]:
    raw_partner = (partner_name or "Partner").replace("\r", " ").replace("\n", " ").strip()[:120]
    clean_partner = escape(raw_partner)
    detail_rows_html = "".join(
        f'<p style="margin: 0 0 6px 0; font-size: 13px; color: #0F172A;">'
        f"<strong>{escape(k)}:</strong> {escape(v)}</p>"
        for k, v in details
        if v
    )
    note_html = (
        f'<p style="font-size: 13px; color: #475569; margin-top: 12px;">{escape(extra_note)}</p>'
        if extra_note
        else ""
    )
    content_html = f"""
    <p style="margin-top: 0;">Hello {clean_partner},</p>
    <p>{escape(intro)}</p>
    <div style="background-color: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin: 16px 0;">
      {detail_rows_html}
    </div>
    {note_html}
    <p style="margin-bottom: 0;">
      Regards,<br />
      <strong>SiteSecura Partner Team</strong>
    </p>
    """
    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=headline,
        cta_text=cta_text,
        cta_url=cta_url,
        badge_label=badge_label,
        badge_color=badge_color,
        footer_mode="partner",
        include_partner_terms=True,
    )
    details_txt = "\n".join(f"{k}: {v}" for k, v in details if v)
    note_txt = f"\n{extra_note}\n" if extra_note else "\n"
    text_body = (
        f"Hello {raw_partner},\n\n"
        f"{intro}\n\n"
        f"{details_txt}\n"
        f"{note_txt}"
        f"View details: {cta_url}\n\n"
        "Regards,\n\n"
        "SiteSecura Partner Team"
    )
    return subject, html_body, text_body


def render_partner_payout_profile_status_email(
    *,
    partner_name: str,
    profile_reference: str,
    masked_destination: str,
    new_status: str,
    safe_notes: str = "",
) -> Tuple[str, str, str]:
    app_url = _safe_app_base_url()
    raw_ref = (profile_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    raw_dest = (masked_destination or "Configured destination").replace("\r", " ").replace("\n", " ").strip()[:160]
    norm_status = (new_status or "pending_review").strip().lower()
    raw_notes = (safe_notes or "").replace("\r", " ").replace("\n", " ").strip()[:400]

    if norm_status == "verified":
        subj = f"Your SiteSecura Payout Details Are Verified ({raw_ref})"
        headline = "Payout Details Verified"
        intro = "An administrator verified your masked payout profile for upcoming eligible settlements."
        badge, color = "Verified", "#16A34A"
    elif norm_status == "rejected":
        subj = f"Action Needed: Update Your SiteSecura Payout Details ({raw_ref})"
        headline = "Payout Details Could Not Be Verified"
        intro = "Please review the feedback below and submit updated payout details in your Partner Workspace."
        badge, color = "Rejected", "#DC2626"
    else:
        subj = f"Action Needed: Update Your SiteSecura Payout Details ({raw_ref})"
        headline = "Payout Details Require Update"
        intro = "Please review the requested update in your Partner Workspace before settlement processing."
        badge, color = "Update Needed", "#D97706"

    details = [
        ("Profile Reference", raw_ref),
        ("Masked Destination", raw_dest),
        ("Verification Status", badge),
    ]
    if raw_notes:
        details.append(("Reviewer Feedback", raw_notes))
    return _render_partner_payout_email(
        subject=subj,
        headline=headline,
        badge_label=badge,
        badge_color=color,
        partner_name=partner_name,
        intro=intro,
        details=details,
        cta_text="Manage Payout Details",
        cta_url=f"{app_url}/partner/payout-profile",
    )


def render_partner_payout_under_review_email(
    *,
    partner_name: str,
    payout_reference: str,
    payout_amount_display: str,
    currency: str,
    masked_destination: str,
    period_label: str,
) -> Tuple[str, str, str]:
    app_url = _safe_app_base_url()
    raw_ref = (payout_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    return _render_partner_payout_email(
        subject=f"Your SiteSecura Partner Payout Is Under Review ({raw_ref})",
        headline="Partner Payout Under Review",
        badge_label="Pending Review",
        badge_color="#D97706",
        partner_name=partner_name,
        intro="Eligible commission entries have been grouped into a settlement payout and submitted for administrative review.",
        details=[
            ("Payout Reference", raw_ref),
            ("Settlement Period", period_label),
            ("Settlement Amount", f"{payout_amount_display} ({currency})"),
            ("Masked Destination", masked_destination),
        ],
        cta_text="View Partner Payouts",
        cta_url=f"{app_url}/partner/payouts",
        extra_note="This notice confirms settlement review has started; funds are transferred only after approval and external settlement.",
    )


def render_partner_payout_approved_email(
    *,
    partner_name: str,
    payout_reference: str,
    payout_amount_display: str,
    currency: str,
    masked_destination: str,
) -> Tuple[str, str, str]:
    app_url = _safe_app_base_url()
    raw_ref = (payout_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    return _render_partner_payout_email(
        subject=f"Your SiteSecura Partner Payout Has Been Approved ({raw_ref})",
        headline="Partner Payout Approved for Settlement",
        badge_label="Approved",
        badge_color="#2563EB",
        partner_name=partner_name,
        intro="An administrator has approved your partner payout for upcoming external transfer.",
        details=[
            ("Payout Reference", raw_ref),
            ("Approved Amount", f"{payout_amount_display} ({currency})"),
            ("Masked Destination", masked_destination),
        ],
        cta_text="View Partner Payouts",
        cta_url=f"{app_url}/partner/payouts",
        extra_note="Important: Payout approval is not confirmation that bank or UPI transfer has already occurred. You will receive a separate confirmation notice once external transfer completes.",
    )


def render_partner_payout_rejected_email(
    *,
    partner_name: str,
    payout_reference: str,
    payout_amount_display: str,
    currency: str,
    reason_summary: str,
) -> Tuple[str, str, str]:
    app_url = _safe_app_base_url()
    raw_ref = (payout_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    return _render_partner_payout_email(
        subject=f"Update on Your SiteSecura Partner Payout ({raw_ref})",
        headline="Partner Payout Rejected",
        badge_label="Rejected",
        badge_color="#DC2626",
        partner_name=partner_name,
        intro="Your scheduled payout could not be approved. Any reserved commission entries have been released back to your ledger.",
        details=[
            ("Payout Reference", raw_ref),
            ("Amount", f"{payout_amount_display} ({currency})"),
            ("Reason", reason_summary),
        ],
        cta_text="Review Partner Payouts",
        cta_url=f"{app_url}/partner/payouts",
    )


def render_partner_payout_processing_email(
    *,
    partner_name: str,
    payout_reference: str,
    payout_amount_display: str,
    currency: str,
    masked_destination: str,
) -> Tuple[str, str, str]:
    app_url = _safe_app_base_url()
    raw_ref = (payout_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    return _render_partner_payout_email(
        subject=f"Your SiteSecura Partner Payout Is Processing ({raw_ref})",
        headline="External Payout Transfer In Progress",
        badge_label="Processing",
        badge_color="#0284C7",
        partner_name=partner_name,
        intro="SiteSecura operations has initiated external transfer handling for your approved payout.",
        details=[
            ("Payout Reference", raw_ref),
            ("Amount", f"{payout_amount_display} ({currency})"),
            ("Masked Destination", masked_destination),
        ],
        cta_text="View Partner Payouts",
        cta_url=f"{app_url}/partner/payouts",
        extra_note="Settlement confirmation will follow once the external transfer reference is recorded.",
    )


def render_partner_payout_paid_email(
    *,
    partner_name: str,
    payout_reference: str,
    payout_amount_display: str,
    currency: str,
    masked_destination: str,
    external_payment_reference: str,
    paid_date_label: str,
) -> Tuple[str, str, str]:
    app_url = _safe_app_base_url()
    raw_ref = (payout_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    return _render_partner_payout_email(
        subject=f"Your SiteSecura Partner Payout Has Been Recorded as Paid ({raw_ref})",
        headline="Partner Payout Recorded as Paid",
        badge_label="Paid",
        badge_color="#16A34A",
        partner_name=partner_name,
        intro="SiteSecura has completed external transfer processing and recorded your settlement payment reference.",
        details=[
            ("Payout Reference", raw_ref),
            ("Confirmed Amount", f"{payout_amount_display} ({currency})"),
            ("Payment Date", paid_date_label),
            ("External Reference", external_payment_reference),
            ("Masked Destination", masked_destination),
        ],
        cta_text="View Payout Receipt",
        cta_url=f"{app_url}/partner/payouts",
    )


def render_partner_payout_failed_email(
    *,
    partner_name: str,
    payout_reference: str,
    payout_amount_display: str,
    currency: str,
    reason_summary: str,
) -> Tuple[str, str, str]:
    app_url = _safe_app_base_url()
    raw_ref = (payout_reference or "").replace("\r", "").replace("\n", "").strip()[:32]
    return _render_partner_payout_email(
        subject=f"Action Needed: Your SiteSecura Partner Payout Could Not Be Completed ({raw_ref})",
        headline="Partner Payout Transfer Failed",
        badge_label="Transfer Failed",
        badge_color="#DC2626",
        partner_name=partner_name,
        intro="The external transfer for this payout was unsuccessful. Please verify your payout details while our team reviews the exception.",
        details=[
            ("Payout Reference", raw_ref),
            ("Amount", f"{payout_amount_display} ({currency})"),
            ("Failure Note", reason_summary),
        ],
        cta_text="Check Payout Details",
        cta_url=f"{app_url}/partner/payout-profile",
    )


# =========================================================================
# Customer Billing Transactional Templates (PAY-5)
# =========================================================================

_TRUSTED_RECEIPT_HOST_SUFFIXES: tuple[str, ...] = (
    "dodopayments.com",
    "stripe.com",
    "razorpay.com",
    "sitesecura.com",
)
_EMAIL_IN_REF_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_CONTROL_WS_RE = re.compile(r"[\x00-\x1f\x7f]+")


def _clean_single_line(val: Optional[str], *, fallback: str = "", max_len: int = 160) -> str:
    cleaned = _CONTROL_WS_RE.sub(" ", str(val or "")).strip()
    return cleaned[:max_len] if cleaned else fallback


def _format_indian_integer_grouping(whole: int) -> str:
    s = str(whole)
    if len(s) <= 3:
        return s
    last3 = s[-3:]
    rest = s[:-3]
    groups: List[str] = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    groups.reverse()
    return ",".join(groups) + "," + last3


def format_billing_minor_amount(amount_minor: Optional[int], currency: Optional[str]) -> Optional[str]:
    """
    Formats minor-unit integers (paise for INR, cents for USD) using exact integer math.
    Never uses floating-point arithmetic for monetary display.
    """
    if amount_minor is None or isinstance(amount_minor, bool):
        return None
    minor_int = int(amount_minor)
    curr = (currency or "inr").strip().lower()
    if curr not in ("inr", "usd"):
        raise ValueError(f"Unsupported billing currency '{currency}'.")
    sign = "-" if minor_int < 0 else ""
    abs_minor = abs(minor_int)
    whole, frac = divmod(abs_minor, 100)
    if curr == "inr":
        return f"{sign}\u20b9{_format_indian_integer_grouping(whole)}.{frac:02d} INR"
    return f"{sign}${whole:,}.{frac:02d} USD"


def format_billing_provider_display(provider: Optional[str]) -> str:
    clean = (provider or "").strip().lower()
    if clean == "razorpay":
        return "Razorpay"
    if clean == "dodo":
        return "Dodo Payments"
    if clean == "stripe":
        return "Stripe"
    return "Payment Provider"


def format_billing_plan_display(plan: Optional[str]) -> str:
    clean = (plan or "basic").strip().lower()
    mapping = {
        "free": "Free",
        "basic": "Basic",
        "pro": "Pro",
        "agency": "Agency",
    }
    return mapping.get(clean, clean.title()[:40] or "Paid Plan")


def format_billing_interval_display(interval: Optional[str]) -> str:
    clean = (interval or "month").strip().lower()
    if clean in ("year", "yearly", "annual"):
        return "Annual (Yearly)"
    if clean in ("month", "monthly"):
        return "Monthly"
    return _clean_single_line(clean, fallback="Monthly", max_len=40).title()


def _sanitize_billing_reference(ref: Optional[str]) -> Optional[str]:
    clean = _CONTROL_WS_RE.sub("", str(ref or "")).strip()
    if not clean:
        return None
    if _EMAIL_IN_REF_RE.search(clean):
        return None
    lowered = clean.lower()
    if lowered.startswith(("sk_live_", "sk_test_", "rzp_live_", "rzp_test_", "whsec_", "re_")):
        return None
    return clean[:64]


def _validate_trusted_receipt_url(raw_url: Optional[str]) -> Optional[str]:
    if not raw_url or not isinstance(raw_url, str):
        return None
    clean = raw_url.strip()
    if not clean or _CONTROL_WS_RE.search(clean) or "\\" in clean or clean.startswith("//"):
        return None
    parsed = urlparse(clean)
    if (parsed.scheme or "").lower() != "https":
        return None
    if parsed.username is not None or parsed.password is not None or "@" in (parsed.netloc or ""):
        return None
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return None
    if not any(host == suffix or host.endswith("." + suffix) for suffix in _TRUSTED_RECEIPT_HOST_SUFFIXES):
        return None
    return clean


def _render_billing_transactional_email(
    *,
    subject: str,
    headline: str,
    preheader: str,
    badge_label: str,
    badge_color: str,
    intro: str,
    details: List[Tuple[str, Optional[str]]],
    cta_text: str,
    cta_url: str,
    customer_name: Optional[str] = None,
    organization_name: Optional[str] = None,
    extra_html: str = "",
    extra_text_lines: Optional[List[str]] = None,
) -> Tuple[str, str, str]:
    app_url = _safe_app_base_url()
    billing_url = f"{app_url}/dashboard/billing"
    contact_url = f"{app_url}/contact"

    raw_customer = _clean_single_line(customer_name, max_len=120)
    raw_org = _clean_single_line(organization_name, max_len=120)
    greeting_raw = f"Hello {raw_customer}," if raw_customer else "Hello,"
    greeting_html = escape(greeting_raw)

    filtered_details: List[Tuple[str, str]] = [
        (k, _clean_single_line(v, max_len=200))
        for k, v in details
        if v is not None and _clean_single_line(v, max_len=200)
    ]
    if raw_org:
        filtered_details.insert(0, ("Organization", raw_org))

    rows_html = "".join(
        f"""
        <tr>
          <td style="padding: 8px 12px; border-bottom: 1px solid #E2E8F0; font-size: 13px; color: #475569; font-weight: 600; width: 42%; vertical-align: top;">
            {escape(label)}
          </td>
          <td style="padding: 8px 12px; border-bottom: 1px solid #E2E8F0; font-size: 13px; color: #0F172A; font-weight: 600; text-align: right; vertical-align: top;">
            {escape(value)}
          </td>
        </tr>
        """
        for label, value in filtered_details
    )

    content_html = f"""
    <p style="margin-top: 0; color: #142238;">{greeting_html}</p>
    <p style="color: #334155;">{escape(intro)}</p>
    <table role="presentation" border="0" cellpadding="0" cellspacing="0" width="100%" style="margin: 20px 0; border: 1px solid #CBD5E1; border-radius: 8px; overflow: hidden; background-color: #F8FAFC;">
      <tr>
        <td colspan="2" bgcolor="#142238" style="background-color: #142238; padding: 10px 14px; font-size: 11px; font-weight: 700; color: #38BDF8; text-transform: uppercase; letter-spacing: 0.7px;">
          Billing Summary
        </td>
      </tr>
      {rows_html}
    </table>
    {extra_html}
    <p style="margin-top: 16px; margin-bottom: 0; font-size: 13px; color: #475569;">
      Need billing assistance? Visit <a href="{escape(contact_url)}" style="color: #2563EB; text-decoration: underline;">SiteSecura Support</a>
      or reply to <a href="mailto:support@sitesecura.com" style="color: #2563EB; text-decoration: underline;">support@sitesecura.com</a>.
    </p>
    """

    html_body = render_email_envelope(
        headline=headline,
        content_html=content_html,
        preheader=preheader,
        cta_text=cta_text,
        cta_url=cta_url,
        badge_label=badge_label,
        badge_color=badge_color,
        footer_mode="billing",
    )

    text_lines = [
        f"SiteSecura Billing — {headline}",
        "",
        greeting_raw,
        "",
        intro,
        "",
    ]
    for label, value in filtered_details:
        text_lines.append(f"{label}: {value}")
    if extra_text_lines:
        text_lines.append("")
        text_lines.extend(extra_text_lines)
    text_lines.extend(
        [
            "",
            f"{cta_text}: {cta_url}",
            f"Billing Dashboard: {billing_url}",
            f"Support: {contact_url} (support@sitesecura.com)",
            "",
            "SiteSecura Billing",
        ]
    )
    return subject, html_body, "\n".join(text_lines)


def render_billing_subscription_activated_email(
    *,
    plan_name: str,
    billing_interval: str,
    currency: str,
    activation_date: str,
    provider: str = "razorpay",
    customer_name: Optional[str] = None,
    organization_name: Optional[str] = None,
    next_renewal_date: Optional[str] = None,
) -> Tuple[str, str, str]:
    """Template 1: Confirmed paid subscription activation notice."""
    app_url = _safe_app_base_url()
    plan_display = format_billing_plan_display(plan_name)
    interval_display = format_billing_interval_display(billing_interval)
    curr_display = (currency or "inr").strip().upper()
    if curr_display not in ("INR", "USD"):
        raise ValueError(f"Unsupported currency '{currency}'.")
    act_date = _clean_single_line(activation_date, max_len=64)
    if not act_date:
        raise ValueError("activation_date is required for billing_subscription_activated.")
    provider_display = format_billing_provider_display(provider)

    details: List[Tuple[str, Optional[str]]] = [
        ("Plan", f"SiteSecura {plan_display}"),
        ("Billing Interval", interval_display),
        ("Billing Currency", curr_display),
        ("Activated On", act_date),
        ("Payment Provider", provider_display),
    ]
    if next_renewal_date:
        details.append(("Paid Through / Next Renewal", _clean_single_line(next_renewal_date, max_len=64)))

    docs_url = f"{app_url}/docs"
    extra_html = f"""
    <div style="background-color: #F0F9FF; border: 1px solid #BAE6FD; border-radius: 8px; padding: 14px; margin: 14px 0;">
      <p style="margin: 0; font-size: 13px; color: #0F172A; line-height: 1.5;">
        Your paid workspace limits and monitoring features are now active. Review setup steps anytime in our
        <a href="{escape(docs_url)}" style="color: #2563EB; text-decoration: underline;">Documentation</a>.
      </p>
    </div>
    """

    return _render_billing_transactional_email(
        subject=f"Your SiteSecura {plan_display} Subscription Is Active",
        headline=f"{plan_display} Subscription Activated",
        preheader=f"Your SiteSecura {plan_display} ({interval_display}) subscription is active.",
        badge_label="Subscription Active",
        badge_color="#16A34A",
        intro=f"Thank you for subscribing to SiteSecura. Your {plan_display} plan ({interval_display}, {curr_display}) has been confirmed and activated.",
        details=details,
        cta_text="Open Billing Dashboard",
        cta_url=f"{app_url}/dashboard/billing",
        customer_name=customer_name,
        organization_name=organization_name,
        extra_html=extra_html,
        extra_text_lines=[f"Documentation: {docs_url}"],
    )


def render_billing_payment_success_email(
    *,
    plan_name: str,
    amount_minor: int,
    currency: str,
    transaction_date: str,
    provider: str = "razorpay",
    customer_name: Optional[str] = None,
    organization_name: Optional[str] = None,
    billing_interval: Optional[str] = None,
    payment_reference: Optional[str] = None,
    invoice_url: Optional[str] = None,
) -> Tuple[str, str, str]:
    """Template 2: Verified payment confirmation & receipt."""
    if amount_minor is None or isinstance(amount_minor, bool) or int(amount_minor) < 0:
        raise ValueError("A valid non-negative integer amount_minor is required.")
    app_url = _safe_app_base_url()
    plan_display = format_billing_plan_display(plan_name)
    formatted_amount = format_billing_minor_amount(int(amount_minor), currency)
    curr_display = (currency or "inr").strip().upper()
    tx_date = _clean_single_line(transaction_date, max_len=64)
    if not tx_date:
        raise ValueError("transaction_date is required for billing_payment_success.")
    provider_display = format_billing_provider_display(provider)
    safe_ref = _sanitize_billing_reference(payment_reference)
    trusted_invoice = _validate_trusted_receipt_url(invoice_url)

    details: List[Tuple[str, Optional[str]]] = [
        ("Plan", f"SiteSecura {plan_display}"),
        ("Amount Paid", formatted_amount),
        ("Currency", curr_display),
        ("Transaction Date", tx_date),
        ("Payment Provider", provider_display),
    ]
    if billing_interval:
        details.append(("Billing Interval", format_billing_interval_display(billing_interval)))
    if safe_ref:
        details.append(("Payment Reference", safe_ref))

    extra_html = ""
    extra_text: List[str] = []
    if trusted_invoice:
        extra_html = f"""
        <p style="font-size: 13px; color: #334155; margin: 12px 0;">
          Provider receipt: <a href="{escape(trusted_invoice)}" style="color: #2563EB; text-decoration: underline;">View Official Provider Receipt</a>
        </p>
        """
        extra_text.append(f"Official Provider Receipt: {trusted_invoice}")

    return _render_billing_transactional_email(
        subject=f"Payment Receipt: {formatted_amount} for SiteSecura {plan_display}",
        headline="Payment Confirmed",
        preheader=f"Payment receipt for {formatted_amount} on SiteSecura {plan_display}.",
        badge_label="Payment Succeeded",
        badge_color="#16A34A",
        intro=f"We have confirmed your payment of {formatted_amount} via {provider_display}. Your transaction details are summarized below.",
        details=details,
        cta_text="View Billing History",
        cta_url=f"{app_url}/dashboard/billing",
        customer_name=customer_name,
        organization_name=organization_name,
        extra_html=extra_html,
        extra_text_lines=extra_text,
    )


def render_billing_payment_failed_email(
    *,
    plan_name: str,
    failed_date: str,
    provider: str = "razorpay",
    subscription_status: str = "past_due",
    amount_minor: Optional[int] = None,
    currency: Optional[str] = None,
    customer_name: Optional[str] = None,
    organization_name: Optional[str] = None,
) -> Tuple[str, str, str]:
    """Template 3: Verified payment failure & safe recovery notice."""
    app_url = _safe_app_base_url()
    plan_display = format_billing_plan_display(plan_name)
    fail_date = _clean_single_line(failed_date, max_len=64)
    if not fail_date:
        raise ValueError("failed_date is required for billing_payment_failed.")
    provider_display = format_billing_provider_display(provider)
    formatted_amount = (
        format_billing_minor_amount(int(amount_minor), currency)
        if amount_minor is not None and currency
        else None
    )

    clean_status = (subscription_status or "past_due").strip().lower()
    if clean_status in ("past_due", "on_hold"):
        status_label = "Past Due (Action Required)" if clean_status == "past_due" else "On Hold (Action Required)"
        intro = (
            f"A payment attempt for your SiteSecura {plan_display} subscription was not completed. "
            "Your subscription is currently marked as restricted until billing is updated in your Billing Dashboard."
        )
    elif clean_status in ("incomplete_expired", "canceled", "expired"):
        status_label = "Ended / Inactive"
        intro = (
            f"A payment attempt for your SiteSecura {plan_display} subscription could not be completed, "
            "and the paid subscription is no longer active."
        )
    else:
        status_label = format_billing_plan_display(clean_status) if clean_status == "free" else "Active (Existing Plan Preserved)"
        intro = (
            f"A recent payment attempt for SiteSecura {plan_display} was not completed. "
            "Review your Billing Dashboard for current subscription status and next steps."
        )

    details: List[Tuple[str, Optional[str]]] = [
        ("Plan", f"SiteSecura {plan_display}"),
        ("Subscription Status", status_label),
        ("Failed Payment Date", fail_date),
        ("Payment Provider", provider_display),
    ]
    if formatted_amount:
        details.append(("Attempted Amount", formatted_amount))
    elif currency:
        details.append(("Currency", currency.strip().upper()))

    extra_html = """
    <div style="background-color: #FEF2F2; border: 1px solid #FECACA; border-radius: 8px; padding: 14px; margin: 14px 0;">
      <p style="margin: 0; font-size: 13px; color: #7F1D1D; line-height: 1.5;">
        Please visit your Billing Dashboard to update your payment method or complete a new checkout to restore or maintain service.
      </p>
    </div>
    """

    return _render_billing_transactional_email(
        subject=f"Action Required: SiteSecura {plan_display} Payment Was Not Completed",
        headline="Payment Action Required",
        preheader=f"Payment for your SiteSecura {plan_display} subscription was not completed.",
        badge_label="Payment Failed",
        badge_color="#DC2626",
        intro=intro,
        details=details,
        cta_text="Manage Billing & Recover Access",
        cta_url=f"{app_url}/dashboard/billing",
        customer_name=customer_name,
        organization_name=organization_name,
        extra_html=extra_html,
        extra_text_lines=[
            "Please visit your Billing Dashboard to update your payment method or review your current plan status."
        ],
    )


def render_billing_renewal_reminder_email(
    *,
    plan_name: str,
    billing_interval: str,
    renewal_date: str,
    currency: str,
    provider: str = "razorpay",
    expected_amount_minor: Optional[int] = None,
    customer_name: Optional[str] = None,
    organization_name: Optional[str] = None,
) -> Tuple[str, str, str]:
    """Template 4: Upcoming subscription renewal reminder."""
    app_url = _safe_app_base_url()
    plan_display = format_billing_plan_display(plan_name)
    interval_display = format_billing_interval_display(billing_interval)
    ren_date = _clean_single_line(renewal_date, max_len=64)
    if not ren_date:
        raise ValueError("renewal_date is required for billing_renewal_reminder.")
    curr_display = (currency or "inr").strip().upper()
    if curr_display not in ("INR", "USD"):
        raise ValueError(f"Unsupported currency '{currency}'.")
    provider_display = format_billing_provider_display(provider)
    formatted_expected = (
        format_billing_minor_amount(int(expected_amount_minor), currency)
        if expected_amount_minor is not None and int(expected_amount_minor) > 0
        else None
    )

    details: List[Tuple[str, Optional[str]]] = [
        ("Plan", f"SiteSecura {plan_display}"),
        ("Billing Interval", interval_display),
        ("Scheduled Renewal Date", ren_date),
        ("Billing Currency", curr_display),
        ("Payment Provider", provider_display),
    ]
    if formatted_expected:
        details.append(("Current Plan Rate", formatted_expected))

    extra_html = """
    <div style="background-color: #F0F9FF; border: 1px solid #BAE6FD; border-radius: 8px; padding: 14px; margin: 14px 0;">
      <p style="margin: 0; font-size: 13px; color: #0F172A; line-height: 1.5;">
        No action is needed if you want to continue your subscription. To cancel or change your plan before renewal, open your Billing Dashboard.
      </p>
    </div>
    """

    return _render_billing_transactional_email(
        subject=f"Upcoming Renewal Notice: SiteSecura {plan_display} ({ren_date})",
        headline="Upcoming Subscription Renewal",
        preheader=f"Your SiteSecura {plan_display} subscription is scheduled to renew on {ren_date}.",
        badge_label="Renewal Notice",
        badge_color="#0284C7",
        intro=f"This is a courtesy reminder that your SiteSecura {plan_display} subscription ({interval_display}) has an upcoming billing period renewal on {ren_date}.",
        details=details,
        cta_text="Manage Subscription",
        cta_url=f"{app_url}/dashboard/billing",
        customer_name=customer_name,
        organization_name=organization_name,
        extra_html=extra_html,
        extra_text_lines=[
            "To cancel or adjust your subscription prior to renewal, manage your plan in the Billing Dashboard."
        ],
    )


def render_billing_subscription_canceled_email(
    *,
    plan_name: str,
    confirmation_date: str,
    cancellation_mode: str = "scheduled_period_end",
    provider: str = "razorpay",
    access_end_date: Optional[str] = None,
    customer_name: Optional[str] = None,
    organization_name: Optional[str] = None,
) -> Tuple[str, str, str]:
    """Template 5: Confirmed subscription cancellation / scheduled period-end cancellation."""
    app_url = _safe_app_base_url()
    plan_display = format_billing_plan_display(plan_name)
    conf_date = _clean_single_line(confirmation_date, max_len=64)
    if not conf_date:
        raise ValueError("confirmation_date is required for billing_subscription_canceled.")
    provider_display = format_billing_provider_display(provider)
    clean_mode = (cancellation_mode or "scheduled_period_end").strip().lower()
    clean_end = _clean_single_line(access_end_date, max_len=64)

    if clean_mode == "scheduled_period_end":
        headline = "Subscription Cancellation Scheduled"
        subject = f"Cancellation Scheduled for Your SiteSecura {plan_display} Plan"
        badge_label = "Cancels at Period End"
        badge_color = "#D97706"
        end_phrase = f"on {clean_end}" if clean_end else "at the end of your current paid billing period"
        intro = (
            f"Your SiteSecura {plan_display} subscription is scheduled to cancel {end_phrase}. "
            "Your paid plan features remain active until that date, and no further renewal charges will be scheduled."
        )
        status_label = "Active until period end"
    elif clean_mode == "requested":
        headline = "Cancellation Request Recorded"
        subject = f"Cancellation Request Recorded: SiteSecura {plan_display}"
        badge_label = "Cancellation Requested"
        badge_color = "#D97706"
        intro = (
            f"Your request to cancel your SiteSecura {plan_display} subscription has been recorded with {provider_display}."
        )
        status_label = "Cancellation Requested"
    elif clean_mode == "expired":
        headline = "Subscription Period Ended"
        subject = f"Your SiteSecura {plan_display} Subscription Has Ended"
        badge_label = "Subscription Expired"
        badge_color = "#DC2626"
        intro = (
            f"Your SiteSecura {plan_display} subscription period has ended and your workspace has transitioned to the Free tier."
        )
        status_label = "Ended (Free Plan)"
    else:
        headline = "Subscription Canceled"
        subject = f"Your SiteSecura {plan_display} Subscription Has Been Canceled"
        badge_label = "Canceled"
        badge_color = "#DC2626"
        intro = (
            f"Your SiteSecura {plan_display} subscription cancellation is now effective, and your workspace has transitioned to the Free tier."
        )
        status_label = "Canceled (Free Plan)"

    details: List[Tuple[str, Optional[str]]] = [
        ("Plan", f"SiteSecura {plan_display}"),
        ("Status", status_label),
        ("Confirmed On", conf_date),
        ("Payment Provider", provider_display),
    ]
    if clean_end:
        details.append(("Access End Date", clean_end))

    pricing_url = f"{app_url}/pricing"
    extra_html = f"""
    <p style="font-size: 13px; color: #334155; margin: 12px 0;">
      You can review your workspace billing status anytime or select a new plan later on our
      <a href="{escape(pricing_url)}" style="color: #2563EB; text-decoration: underline;">Pricing Page</a>.
    </p>
    """

    return _render_billing_transactional_email(
        subject=subject,
        headline=headline,
        preheader=intro[:120],
        badge_label=badge_label,
        badge_color=badge_color,
        intro=intro,
        details=details,
        cta_text="View Billing Dashboard",
        cta_url=f"{app_url}/dashboard/billing",
        customer_name=customer_name,
        organization_name=organization_name,
        extra_html=extra_html,
        extra_text_lines=[f"Re-subscribe or compare plans: {pricing_url}"],
    )


def render_billing_refund_processed_email(
    *,
    refund_amount_minor: int,
    currency: str,
    refund_date: str,
    provider: str = "razorpay",
    original_payment_reference: Optional[str] = None,
    refund_reference: Optional[str] = None,
    is_partial: bool = False,
    customer_name: Optional[str] = None,
    organization_name: Optional[str] = None,
) -> Tuple[str, str, str]:
    """Template 6: Confirmed refund processed notification."""
    if refund_amount_minor is None or isinstance(refund_amount_minor, bool) or int(refund_amount_minor) <= 0:
        raise ValueError("A positive integer refund_amount_minor is required.")
    app_url = _safe_app_base_url()
    formatted_refund = format_billing_minor_amount(int(refund_amount_minor), currency)
    curr_display = (currency or "inr").strip().upper()
    ref_date = _clean_single_line(refund_date, max_len=64)
    if not ref_date:
        raise ValueError("refund_date is required for billing_refund_processed.")
    provider_display = format_billing_provider_display(provider)
    safe_pay_ref = _sanitize_billing_reference(original_payment_reference)
    safe_refund_ref = _sanitize_billing_reference(refund_reference)

    refund_type_label = "Partial Refund" if is_partial else "Full Refund"
    details: List[Tuple[str, Optional[str]]] = [
        ("Refunded Amount", formatted_refund),
        ("Refund Type", refund_type_label),
        ("Currency", curr_display),
        ("Refund Date", ref_date),
        ("Payment Provider", provider_display),
    ]
    if safe_refund_ref:
        details.append(("Refund Reference", safe_refund_ref))
    if safe_pay_ref:
        details.append(("Original Payment Reference", safe_pay_ref))

    return _render_billing_transactional_email(
        subject=f"Refund Processed: {formatted_refund} via SiteSecura",
        headline="Refund Processed",
        preheader=f"Your refund of {formatted_refund} has been processed.",
        badge_label=refund_type_label,
        badge_color="#0284C7",
        intro=(
            f"Your {refund_type_label.lower()} of {formatted_refund} has been processed through {provider_display}. "
            "Bank or card statement posting timelines vary by financial institution."
        ),
        details=details,
        cta_text="View Billing History",
        cta_url=f"{app_url}/dashboard/billing",
        customer_name=customer_name,
        organization_name=organization_name,
    )


REGISTERED_EMAIL_TEMPLATES: frozenset[str] = frozenset(
    {
        "welcome",
        "ssl_expiry",
        "score_drop",
        "critical_finding",
        "downtime",
        "monitoring_recovery",
        "scan_completion",
        "weekly_digest",
        "team_invitation",
        "contact_internal_alert",
        "support_ticket_ack",
        "support_ticket_internal",
        "support_ticket_public_reply",
        "support_ticket_customer_reply_internal",
        "partner_application_ack",
        "partner_application_internal",
        "partner_application_approved",
        "partner_application_rejected",
        "partner_invitation",
        "partner_invitation_test",
        "partner_activation_confirmation",
        "partner_referral_customer_confirmation",
        "partner_referral_customer_confirmed",
        "partner_referral_attribution_approved",
        "partner_referral_outcome_update",
        "partner_referral_partner_status",
        "partner_commission_first",
        "partner_commission_recurring",
        "partner_commission_reversed",
        "partner_payout_profile_status",
        "partner_payout_under_review",
        "partner_payout_approved",
        "partner_payout_rejected",
        "partner_payout_processing",
        "partner_payout_paid",
        "partner_payout_failed",
        "billing_subscription_activated",
        "billing_payment_success",
        "billing_payment_failed",
        "billing_renewal_reminder",
        "billing_subscription_canceled",
        "billing_refund_processed",
    }
)
