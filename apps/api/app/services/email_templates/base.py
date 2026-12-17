"""
SiteSecura - Base Email Template & HTML Escaping Engine
Renders accessible, responsive, brand-aligned HTML envelopes with auto-generated plain-text fallbacks.
"""
from enum import Enum
import html
import re
from typing import Any, Dict, Literal, Optional, Tuple
from urllib.parse import urlparse

from app.core.config import get_email_app_base_url, settings

_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
_CONTROL_OR_SPACE_RE = re.compile(r"[\x00-\x1f\x7f]")

FooterMode = Literal["configurable", "account", "support", "partner", "billing", "internal"]

# Outlook-compatible solid light badge colors keyed by canonical semantic hex color.
_BADGE_COLOR_TOKENS: Dict[str, Tuple[str, str, str]] = {
    "#16A34A": ("#DCFCE7", "#86EFAC", "#166534"),  # Success / Recovered
    "#2563EB": ("#DBEAFE", "#93C5FD", "#1D4ED8"),  # Primary / Digest / Support
    "#0284C7": ("#E0F2FE", "#7DD3FC", "#0369A1"),  # Info / Invitation / Ops
    "#D97706": ("#FEF3C7", "#FCD34D", "#B45309"),  # Warning / Moderate
    "#EA580C": ("#FFEDD5", "#FDBA74", "#C2410C"),  # High severity / Soon expiry
    "#DC2626": ("#FEE2E2", "#FCA5A5", "#B91C1C"),  # Critical / Down / Expired
}


def resolve_badge_colors(color: Optional[str]) -> Tuple[str, str, str]:
    """Returns Outlook-safe solid `(bg_hex, border_hex, text_hex)` for a semantic badge color."""
    clean = validate_badge_color(color, fallback="#2563EB").upper()
    return _BADGE_COLOR_TOKENS.get(clean, ("#F1F5F9", "#CBD5E1", clean))


def escape(val: Any) -> str:
    """Safely escapes dynamic strings for insertion into HTML email templates."""
    if val is None:
        return ""
    return html.escape(str(val), quote=True)


def validate_badge_color(color: Optional[str], fallback: Optional[str] = None) -> str:
    """
    Validates a strict 6-digit hex color code (e.g. '#2563EB') to prevent CSS/HTML injection.
    When `fallback` is provided, invalid colors return the fallback; otherwise raises ValueError.
    """
    clean = (color or "").strip()
    if _HEX_COLOR_RE.match(clean):
        return clean
    if fallback is not None and _HEX_COLOR_RE.match(fallback.strip()):
        return fallback.strip()
    raise ValueError(f"Invalid badge color format: expected '#RRGGBB', got {color!r}.")


def validate_cta_url(url: Optional[str], *, require_https: bool = False) -> str:
    """
    Validates CTA and navigation URLs to prevent javascript:/data:/file:/protocol-relative/open redirects.
    - `https://` is permitted for SiteSecura hosts or approved configured origin.
    - When `require_https=False`, `http://localhost` / `http://127.0.0.1` is permitted ONLY
      in local development/test contexts for direct helper compatibility.
    """
    if not url or not isinstance(url, str):
        raise ValueError("CTA URL cannot be empty.")
    clean = url.strip()
    if not clean:
        raise ValueError("CTA URL cannot be empty.")
    if _CONTROL_OR_SPACE_RE.search(clean) or "\\" in clean:
        raise ValueError("CTA URL contains prohibited control characters or backslashes.")
    if clean.startswith("//"):
        raise ValueError("Protocol-relative CTA URLs are prohibited.")

    parsed = urlparse(clean)
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").lower()

    if scheme in ("javascript", "data", "file", "vbscript"):
        raise ValueError(f"Unsafe CTA URL scheme '{scheme}:' is prohibited.")
    if scheme not in ("https", "http") or not host:
        raise ValueError(f"Unsupported or malformed CTA URL: '{clean[:80]}'")

    is_dev_env = settings.ENVIRONMENT.lower() in ("development", "dev", "local", "test")
    local_hosts = {"localhost", "127.0.0.1", "::1"}

    if scheme == "http":
        if require_https:
            raise ValueError(f"HTTPS is required for production-facing email CTA URLs (got host={host!r}).")
        if not is_dev_env or host not in local_hosts:
            raise ValueError(
                f"HTTP CTA URLs are prohibited outside local development environments (host={host!r})."
            )
        return clean

    if require_https and host in local_hosts:
        raise ValueError(f"Local host '{host}' is prohibited in customer-facing email CTA URLs.")

    # Determine trusted HTTPS host set from canonical SiteSecura hosts + EMAIL_APP_URL (+ optional dev NEXT_PUBLIC_APP_URL)
    allowed_hosts = {"sitesecura.com", "www.sitesecura.com", "app.sitesecura.com"}
    try:
        email_host = urlparse(get_email_app_base_url()).hostname
        if email_host:
            allowed_hosts.add(email_host.lower())
    except ValueError:
        pass
    if not require_https:
        configured_app = urlparse((settings.NEXT_PUBLIC_APP_URL or "").strip())
        if configured_app.hostname:
            allowed_hosts.add(configured_app.hostname.lower())

    is_trusted_host = (
        host in allowed_hosts
        or host.endswith(".sitesecura.com")
    )
    if not is_trusted_host:
        raise ValueError(f"Untrusted external redirect CTA URL host '{host}' rejected.")

    return clean


def _render_footer_html(
    footer_mode: FooterMode,
    *,
    settings_url: str,
    support_url: str,
    docs_url: str,
) -> str:
    if footer_mode == "account":
        return f"""
        <tr>
          <td style="padding-bottom: 10px;">
            <strong>SiteSecura</strong> &mdash; Automated Website Security &amp; Perimeter Monitoring
          </td>
        </tr>
        <tr>
          <td style="font-size: 11px; color: #64748B;">
            This account notification was sent by SiteSecura for workspace registration or membership activity.
            Need help? Visit <a href="{escape(docs_url)}" style="color: #2563EB; text-decoration: underline;">Documentation</a>
            or contact <a href="mailto:support@sitesecura.com" style="color: #2563EB; text-decoration: underline;">support@sitesecura.com</a>.
          </td>
        </tr>
        """
    if footer_mode == "support":
        return f"""
        <tr>
          <td style="padding-bottom: 10px;">
            <strong>SiteSecura Support</strong> &mdash; Security &amp; Technical Assistance
          </td>
        </tr>
        <tr>
          <td style="font-size: 11px; color: #64748B;">
            This message relates to your active SiteSecura Support ticket. View or reply anytime in your
            <a href="{escape(support_url)}" style="color: #2563EB; text-decoration: underline;">Support Dashboard</a>
            or email <a href="mailto:support@sitesecura.com" style="color: #2563EB; text-decoration: underline;">support@sitesecura.com</a>.
          </td>
        </tr>
        """
    if footer_mode == "partner":
        return """
        <tr>
          <td style="padding-bottom: 10px;">
            <strong>SiteSecura Agency Partner Program</strong> &mdash; Partner &amp; Referral Notifications
          </td>
        </tr>
        <tr>
          <td style="font-size: 11px; color: #64748B;">
            This message relates to your SiteSecura Agency Partner Program application, referral confirmation, commission ledger, or payout activity.
            Questions? Contact <a href="mailto:support@sitesecura.com" style="color: #2563EB; text-decoration: underline;">support@sitesecura.com</a>.
          </td>
        </tr>
        """
    if footer_mode == "billing":
        safe_app_url = get_email_app_base_url()
        billing_url = f"{safe_app_url}/dashboard/billing"
        contact_url = f"{safe_app_url}/contact"
        return f"""
        <tr>
          <td style="padding-bottom: 10px;">
            <strong>SiteSecura Billing</strong> &mdash; Subscription &amp; Payment Notifications
          </td>
        </tr>
        <tr>
          <td style="font-size: 11px; color: #64748B;">
            This required transactional billing notice relates to your SiteSecura subscription or payment activity.
            Manage billing in your
            <a href="{escape(billing_url)}" style="color: #2563EB; text-decoration: underline;">Billing Dashboard</a>,
            contact <a href="{escape(contact_url)}" style="color: #2563EB; text-decoration: underline;">SiteSecura Support</a>,
            or email <a href="mailto:support@sitesecura.com" style="color: #2563EB; text-decoration: underline;">support@sitesecura.com</a>.
          </td>
        </tr>
        """
    if footer_mode == "internal":
        return """
        <tr>
          <td style="padding-bottom: 8px;">
            <strong>SiteSecura Operations</strong> &mdash; Internal Staff Alert
          </td>
        </tr>
        <tr>
          <td style="font-size: 11px; color: #64748B;">
            Internal operations notification. Restrict handling to authorized SiteSecura support and security staff.
          </td>
        </tr>
        """
    return f"""
    <tr>
      <td style="padding-bottom: 10px;">
        <strong>SiteSecura</strong> &mdash; Automated Website Security &amp; Perimeter Monitoring
      </td>
    </tr>
    <tr>
      <td style="font-size: 11px; color: #64748B;">
        This automated security notification was sent to your authorized account.
        Manage your alert settings in
        <a href="{escape(settings_url)}" style="color: #2563EB; text-decoration: underline;">Notification Preferences</a>.
      </td>
    </tr>
    """


def render_email_envelope(
    headline: str,
    content_html: str,
    preheader: Optional[str] = None,
    cta_text: Optional[str] = None,
    cta_url: Optional[str] = None,
    badge_label: Optional[str] = None,
    badge_color: str = "#2563EB",  # default blue
    footer_mode: FooterMode = "configurable",
    include_partner_terms: bool = False,
) -> str:
    """
    Renders the complete SiteSecura HTML email envelope.
    Uses table-based layout, Outlook-safe solid inline CSS colors, text-only wordmark header,
    and canonical HTTPS production URLs.
    """
    safe_app_url = get_email_app_base_url()
    settings_url = f"{safe_app_url}/dashboard/settings#notifications"
    dashboard_url = f"{safe_app_url}/dashboard"
    support_url = f"{safe_app_url}/dashboard/support"
    docs_url = f"{safe_app_url}/docs"
    partner_terms_url = f"{safe_app_url}/partners/terms"
    privacy_url = f"{safe_app_url}/privacy"
    header_link_label = "Admin Console" if footer_mode == "internal" else "Dashboard"
    header_link_url = f"{safe_app_url}/admin" if footer_mode == "internal" else dashboard_url
    header_subtitle = "Operations" if footer_mode == "internal" else "Website Security"

    badge_html = ""
    if badge_label:
        bg_hex, border_hex, text_hex = resolve_badge_colors(badge_color)
        badge_html = f"""
        <tr>
          <td style="padding-bottom: 12px;">
            <span style="display: inline-block; padding: 4px 10px; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; border-radius: 9999px; background-color: {bg_hex}; color: {text_hex}; border: 1px solid {border_hex};">
              {escape(badge_label)}
            </span>
          </td>
        </tr>
        """

    cta_html = ""
    if cta_text and cta_url:
        validated_url = validate_cta_url(cta_url, require_https=True)
        safe_url = escape(validated_url)
        cta_html = f"""
        <table role="presentation" border="0" cellpadding="0" cellspacing="0" style="margin-top: 24px; margin-bottom: 16px;">
          <tr>
            <td align="left" bgcolor="#2563EB" style="border-radius: 8px; background-color: #2563EB;">
              <a href="{safe_url}" style="display: inline-block; padding: 12px 24px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; font-size: 14px; font-weight: 600; color: #FFFFFF; text-decoration: none; background-color: #2563EB; border-radius: 8px;">
                {escape(cta_text)} &rarr;
              </a>
            </td>
          </tr>
        </table>
        """

    preheader_html = ""
    if preheader:
        preheader_html = f"""
        <div data-email-preheader="true" style="display: none; max-height: 0px; overflow: hidden; mso-hide: all; font-size: 1px; line-height: 1px; color: #F8FAFC;">
          {escape(preheader)}
          &nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;
        </div>
        """

    footer_rows = _render_footer_html(
        footer_mode,
        settings_url=settings_url,
        support_url=support_url,
        docs_url=docs_url,
    )
    partner_legal_row = ""
    if include_partner_terms:
        partner_legal_row = f"""
        <tr>
          <td style="padding-top: 10px; font-size: 11px; color: #64748B;">
            <a href="{escape(partner_terms_url)}" style="color: #2563EB; text-decoration: underline;">Agency Partner Program Terms &amp; Conditions</a>
            &middot;
            <a href="{escape(privacy_url)}" style="color: #2563EB; text-decoration: underline;">Privacy Policy</a>
            &middot;
            <a href="mailto:support@sitesecura.com" style="color: #2563EB; text-decoration: underline;">support@sitesecura.com</a>
          </td>
        </tr>
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta http-equiv="X-UA-Compatible" content="IE=edge">
  <title>{escape(headline)}</title>
</head>
<body style="margin: 0; padding: 0; background-color: #F8FAFC; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; -webkit-font-smoothing: antialiased; color: #142238;">
  {preheader_html}
  <table role="presentation" border="0" cellpadding="0" cellspacing="0" width="100%" style="background-color: #F8FAFC; padding: 28px 16px;">
    <tr>
      <td align="center">
        <!-- Main Email Container -->
        <table role="presentation" border="0" cellpadding="0" cellspacing="0" width="100%" style="max-width: 600px; background-color: #FFFFFF; border-radius: 12px; border: 1px solid #E2E8F0; border-top: 3px solid #2563EB; overflow: hidden;">
          <!-- Header Bar (Text-Only Wordmark) -->
          <tr>
            <td bgcolor="#FFFFFF" style="background-color: #FFFFFF; padding: 20px 28px; border-bottom: 1px solid #E2E8F0;">
              <table role="presentation" border="0" cellpadding="0" cellspacing="0" width="100%">
                <tr>
                  <td align="left" valign="middle">
                    <span style="font-size: 21px; font-weight: 800; color: #142238; letter-spacing: -0.4px; line-height: 1.1;">SiteSecura<span style="color: #2563EB;">.</span></span><br>
                    <span style="font-size: 11px; font-weight: 700; color: #64748B; text-transform: uppercase; letter-spacing: 0.9px;">{escape(header_subtitle)}</span>
                  </td>
                  <td align="right" valign="middle">
                    <a href="{escape(header_link_url)}" style="font-size: 12px; font-weight: 600; color: #2563EB; text-decoration: none; white-space: nowrap;">
                      {escape(header_link_label)} &rarr;
                    </a>
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- Main Content Body -->
          <tr>
            <td style="padding: 28px;">
              <table role="presentation" border="0" cellpadding="0" cellspacing="0" width="100%">
                {badge_html}
                <tr>
                  <td style="padding-bottom: 14px;">
                    <h1 style="margin: 0; font-size: 20px; font-weight: 800; color: #0F172A; line-height: 1.3;">
                      {escape(headline)}
                    </h1>
                  </td>
                </tr>
                <tr>
                  <td style="font-size: 14px; line-height: 1.6; color: #334155;">
                    {content_html}
                  </td>
                </tr>
                <tr>
                  <td>
                    {cta_html}
                  </td>
                </tr>
              </table>
            </td>
          </tr>

          <!-- Footer -->
          <tr>
            <td bgcolor="#F8FAFC" style="background-color: #F8FAFC; padding: 20px 28px; border-top: 1px solid #E2E8F0; font-size: 12px; color: #475569; line-height: 1.5;">
              <table role="presentation" border="0" cellpadding="0" cellspacing="0" width="100%">
                {footer_rows}
                {partner_legal_row}
              </table>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>
"""


def html_to_plain_text(html_str: str) -> str:
    """Converts rendered HTML into clean, readable plain-text fallback without preheader or indentation artifacts."""
    cleaned = html_str or ""
    # Strip head/title/style, comments, and hidden preheader spacer containers
    cleaned = re.sub(r"<head\b[^>]*>.*?</head>", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<style\b[^>]*>.*?</style>", "", cleaned, flags=re.IGNORECASE | re.DOTALL)
    cleaned = re.sub(r"<!--.*?-->", "", cleaned, flags=re.DOTALL)
    cleaned = re.sub(
        r'<div\b[^>]*data-email-preheader="true"[^>]*>.*?</div>',
        "",
        cleaned,
        flags=re.IGNORECASE | re.DOTALL,
    )
    # Collapse source HTML indentation/newlines before converting semantic blocks
    cleaned = re.sub(r"\s+", " ", cleaned)
    # Preserve list item prefixes clearly
    cleaned = re.sub(r"<li\b[^>]*>", "\n- ", cleaned, flags=re.IGNORECASE)
    # Replace block breaks with newlines
    cleaned = re.sub(r"<(?:p|div|tr|h[1-6]|table|ul|ol)[^>]*>", "\n", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"<br\b[^>]*>", "\n", cleaned, flags=re.IGNORECASE)
    # Extract link text and URL
    cleaned = re.sub(
        r'<a\s+(?:[^>]*?\s+)?href="([^"]*)"[^>]*>(.*?)</a>',
        r"\2 (\1)",
        cleaned,
        flags=re.IGNORECASE | re.DOTALL,
    )
    # Strip remaining tags and decode HTML entities
    cleaned = re.sub(r"<[^>]+>", "", cleaned)
    cleaned = html.unescape(cleaned)
    # Strip per-line leading/trailing whitespace and drop zero-width preheader characters
    lines = []
    for raw_line in cleaned.replace("\u200c", "").replace("\xa0", " ").splitlines():
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if line:
            lines.append(line)
        elif lines and lines[-1] != "":
            lines.append("")
    return "\n".join(lines).strip()
