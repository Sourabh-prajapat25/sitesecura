"""
Scanly Scanner Engine - Security Headers Check Module
Inspects HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy.
"""
from typing import Dict, Any, List, Optional
from .models import Finding, CheckStatus, Severity
from .recommendations import get_recommendation


def _extract_csp_frame_ancestors(csp_header: Optional[str]) -> Optional[str]:
    """Extracts a non-empty 'frame-ancestors' directive from an enforced CSP header."""
    if not csp_header:
        return None
    for raw_directive in csp_header.split(";"):
        directive = raw_directive.strip()
        if not directive:
            continue
        parts = directive.split(None, 1)
        if parts[0].lower() == "frame-ancestors" and len(parts) == 2 and parts[1].strip():
            return directive
    return None


def check_security_headers(headers: Dict[str, str]) -> Dict[str, Any]:
    """
    Evaluates presence and configuration of essential security headers.
    Headers are normalized to lowercase for resilient inspection.
    """
    findings: List[Finding] = []
    norm_headers = {k.lower(): v for k, v in headers.items()}

    headers_data: Dict[str, Any] = {
        "hsts": norm_headers.get("strict-transport-security"),
        "csp": norm_headers.get("content-security-policy"),
        "csp_report_only": norm_headers.get("content-security-policy-report-only"),
        "csp_frame_ancestors": None,
        "x_frame_options": norm_headers.get("x-frame-options"),
        "x_content_type_options": norm_headers.get("x-content-type-options"),
        "referrer_policy": norm_headers.get("referrer-policy"),
        "permissions_policy": norm_headers.get("permissions-policy"),
        "server": norm_headers.get("server"),
        "x_powered_by": norm_headers.get("x-powered-by"),
    }
    headers_data["csp_frame_ancestors"] = _extract_csp_frame_ancestors(headers_data["csp"])

    # 1. HSTS (Strict-Transport-Security)
    if headers_data["hsts"]:
        rec = get_recommendation("hsts_present")
        findings.append(
            Finding(
                check_type="hsts",
                name="Strict-Transport-Security",
                status=CheckStatus.PASS,
                severity=Severity.INFO,
                score_impact=0,
                title="HSTS Header Configured",
                summary="HTTP Strict Transport Security is active.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=0,
                documentation_url=rec["documentation_url"],
                evidence=headers_data["hsts"],
            )
        )
    else:
        rec = get_recommendation("hsts_missing")
        findings.append(
            Finding(
                check_type="hsts",
                name="Strict-Transport-Security",
                status=CheckStatus.WARNING,
                severity=Severity.MEDIUM,
                score_impact=-8,
                title=rec["title"],
                summary="Strict-Transport-Security header is missing from HTTPS responses.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=rec["estimated_fix_minutes"],
                documentation_url=rec["documentation_url"],
                evidence="Header 'Strict-Transport-Security' not returned.",
            )
        )

    # 2. Content-Security-Policy (CSP) — distinguish enforced vs Report-Only
    if headers_data["csp"]:
        rec = get_recommendation("csp_present")
        csp_preview = headers_data["csp"][:200] + "..." if len(headers_data["csp"]) > 200 else headers_data["csp"]
        if headers_data["csp_report_only"]:
            csp_summary = "Enforced Content-Security-Policy header restricts authorized resource origins (a Report-Only policy is also present)."
        else:
            csp_summary = "CSP header restricts authorized resource origins."
        findings.append(
            Finding(
                check_type="csp",
                name="Content-Security-Policy",
                status=CheckStatus.PASS,
                severity=Severity.INFO,
                score_impact=0,
                title="Content Security Policy Active",
                summary=csp_summary,
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=0,
                documentation_url=rec["documentation_url"],
                evidence=csp_preview,
            )
        )
    elif headers_data["csp_report_only"]:
        rec = get_recommendation("csp_report_only")
        ro_val = headers_data["csp_report_only"]
        ro_preview = ro_val[:160] + "..." if len(ro_val) > 160 else ro_val
        findings.append(
            Finding(
                check_type="csp",
                name="Content-Security-Policy",
                status=CheckStatus.WARNING,
                severity=Severity.MEDIUM,
                score_impact=-8,
                title=rec["title"],
                summary="Only Content-Security-Policy-Report-Only is configured; enforced Content-Security-Policy protection is missing.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=rec["estimated_fix_minutes"],
                documentation_url=rec["documentation_url"],
                evidence=f"Enforced 'Content-Security-Policy' not returned. Report-Only header observed: {ro_preview}",
            )
        )
    else:
        rec = get_recommendation("csp_missing")
        findings.append(
            Finding(
                check_type="csp",
                name="Content-Security-Policy",
                status=CheckStatus.WARNING,
                severity=Severity.MEDIUM,
                score_impact=-8,
                title=rec["title"],
                summary="Content-Security-Policy header is missing.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=rec["estimated_fix_minutes"],
                documentation_url=rec["documentation_url"],
                evidence="Header 'Content-Security-Policy' not returned.",
            )
        )

    # 3. Clickjacking Protection (X-Frame-Options or enforced CSP frame-ancestors)
    xfo_val = headers_data["x_frame_options"]
    frame_ancestors = headers_data["csp_frame_ancestors"]
    if xfo_val or frame_ancestors:
        if xfo_val and frame_ancestors:
            cj_summary = f"Clickjacking protection is configured via X-Frame-Options ('{xfo_val}') and CSP ({frame_ancestors})."
            cj_evidence = f"X-Frame-Options: {xfo_val} | Content-Security-Policy: {frame_ancestors}"
            cj_doc = "https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy/frame-ancestors"
        elif xfo_val:
            cj_summary = f"X-Frame-Options is set to '{xfo_val}'."
            cj_evidence = xfo_val
            cj_doc = "https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Frame-Options"
        else:
            cj_summary = f"Clickjacking protection is enforced via CSP directive ({frame_ancestors})."
            cj_evidence = f"Content-Security-Policy: {frame_ancestors}"
            cj_doc = "https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy/frame-ancestors"
        findings.append(
            Finding(
                check_type="x_frame_options",
                name="X-Frame-Options / Clickjacking Protection",
                status=CheckStatus.PASS,
                severity=Severity.INFO,
                score_impact=0,
                title="Clickjacking Protection Configured",
                summary=cj_summary,
                why_it_matters="Prevents site framing and clickjacking attacks.",
                how_to_fix="Maintain current configuration.",
                estimated_fix_minutes=0,
                documentation_url=cj_doc,
                evidence=cj_evidence,
            )
        )
    else:
        rec = get_recommendation("x_frame_options_missing")
        findings.append(
            Finding(
                check_type="x_frame_options",
                name="X-Frame-Options",
                status=CheckStatus.WARNING,
                severity=Severity.LOW,
                score_impact=-4,
                title=rec["title"],
                summary="Neither X-Frame-Options nor enforced CSP frame-ancestors is configured.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=rec["estimated_fix_minutes"],
                documentation_url=rec["documentation_url"],
                evidence="Neither 'X-Frame-Options' nor enforced CSP 'frame-ancestors' returned.",
            )
        )

    # 4. X-Content-Type-Options
    if headers_data["x_content_type_options"]:
        findings.append(
            Finding(
                check_type="x_content_type_options",
                name="X-Content-Type-Options",
                status=CheckStatus.PASS,
                severity=Severity.INFO,
                score_impact=0,
                title="MIME-Sniffing Protection Active",
                summary="X-Content-Type-Options is set to 'nosniff'.",
                why_it_matters="Prevents browsers from MIME-sniffing away from declared content-type.",
                how_to_fix="Maintain current configuration.",
                estimated_fix_minutes=0,
                documentation_url="https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/X-Content-Type-Options",
                evidence=headers_data["x_content_type_options"],
            )
        )
    else:
        rec = get_recommendation("x_content_type_options_missing")
        findings.append(
            Finding(
                check_type="x_content_type_options",
                name="X-Content-Type-Options",
                status=CheckStatus.WARNING,
                severity=Severity.LOW,
                score_impact=-3,
                title=rec["title"],
                summary="X-Content-Type-Options: nosniff is missing.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=rec["estimated_fix_minutes"],
                documentation_url=rec["documentation_url"],
                evidence="Header 'X-Content-Type-Options' not returned.",
            )
        )

    # 5. Referrer-Policy
    if headers_data["referrer_policy"]:
        findings.append(
            Finding(
                check_type="referrer_policy",
                name="Referrer-Policy",
                status=CheckStatus.PASS,
                severity=Severity.INFO,
                score_impact=0,
                title="Referrer Policy Configured",
                summary=f"Referrer-Policy is set to '{headers_data['referrer_policy']}'.",
                why_it_matters="Controls how much referrer information is included with requests.",
                how_to_fix="Maintain current configuration.",
                estimated_fix_minutes=0,
                documentation_url="https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Referrer-Policy",
                evidence=headers_data["referrer_policy"],
            )
        )
    else:
        rec = get_recommendation("referrer_policy_missing")
        findings.append(
            Finding(
                check_type="referrer_policy",
                name="Referrer-Policy",
                status=CheckStatus.WARNING,
                severity=Severity.LOW,
                score_impact=-2,
                title=rec["title"],
                summary="Referrer-Policy header is not explicitly set.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=rec["estimated_fix_minutes"],
                documentation_url=rec["documentation_url"],
                evidence="Header 'Referrer-Policy' not returned.",
            )
        )

    # 6. Check for verbose Server / X-Powered-By leakage
    server_hdr = headers_data.get("server") or ""
    x_powered_hdr = headers_data.get("x_powered_by") or ""
    if any(char.isdigit() for char in server_hdr) or x_powered_hdr:
        rec = get_recommendation("server_version_disclosed")
        findings.append(
            Finding(
                check_type="info_disclosure",
                name="Server Version Disclosure",
                status=CheckStatus.WARNING,
                severity=Severity.LOW,
                score_impact=-3,
                title=rec["title"],
                summary=f"Server exposes version details: Server='{server_hdr}' X-Powered-By='{x_powered_hdr}'",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=rec["estimated_fix_minutes"],
                documentation_url=rec["documentation_url"],
                evidence=f"Server: {server_hdr} | X-Powered-By: {x_powered_hdr}",
            )
        )

    return {"headers_data": headers_data, "findings": findings}
