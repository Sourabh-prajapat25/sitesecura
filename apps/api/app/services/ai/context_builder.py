"""
Scanly API - AI Context Builder & Injection Defense Fencing
Converts authoritative scan records into sanitized, structured context with strict untrusted data boundaries.
"""
import html
import re
import json
from typing import Optional, List, Dict, Any
from app.models.website import Website
from app.models.scan import Scan, ScanCheck
from app.core.config import settings
from app.services.ai.grouping import extract_detected_technology_stack, group_duplicate_findings

# Sensitive key/token patterns scrubbed before transmitting evidence to external LLM providers
REDACT_KEY_PATTERNS = [
    re.compile(r"bearer\s+[a-zA-Z0-9_\-\.=]+", re.IGNORECASE),
    re.compile(r"api[-_]?key", re.IGNORECASE),
    re.compile(r"password|passwd|secret|access_token|refresh_token|session_token|client_secret|private_key", re.IGNORECASE),
]

_SAFE_SET_COOKIE_ATTRS = {
    "path",
    "domain",
    "expires",
    "max-age",
    "samesite",
    "secure",
    "httponly",
    "partitioned",
    "priority",
}

_SENSITIVE_ASSIGNMENT_RE = re.compile(
    r'(["\']?(?:api[-_]?key|apikey|secret(?:_key)?|client_secret|private_key|password|passwd|access[-_]?token|refresh[-_]?token|session[-_]?token|auth[-_]?token|sessionid|sid)["\']?\s*[:=]\s*)'
    r'("[^"\r\n]*"|\'[^\'\r\n]*\'|[^\s,;}\]]+)',
    re.IGNORECASE,
)
_SENSITIVE_QUERY_RE = re.compile(
    r'([?&](?:api[-_]?key|apikey|key|access[-_]?token|refresh[-_]?token|token|secret|password|passwd|session(?:id)?|sid|auth|code|sig|signature)=)([^&\s"\'<>]+)',
    re.IGNORECASE,
)
_AUTH_HEADER_RE = re.compile(
    r"((?:authorization|proxy-authorization|x-api-key|x-goog-api-key)\s*:\s*)([^\r\n;]+)",
    re.IGNORECASE,
)
_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9_\-\.=]{8,}", re.IGNORECASE)
_BASIC_RE = re.compile(r"(Basic\s+)[A-Za-z0-9+/=]{8,}", re.IGNORECASE)
_URL_USERINFO_RE = re.compile(r"(https?://)[^:/@\s]+:[^/@\s]+@", re.IGNORECASE)
_TOKEN_PREFIX_RE = re.compile(
    r"\b(?:AIza[0-9A-Za-z\-_]{12,}|gsk_[0-9A-Za-z\-_]{12,}|sk-[0-9A-Za-z\-_]{12,}|sk_live_[0-9A-Za-z]{8,}|rzp_(?:live|test)_[0-9A-Za-z]{8,})\b"
)
_JWT_RE = re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")
_SET_COOKIE_RE = re.compile(r"(Set-Cookie\s*:\s*)([^\r\n]+)", re.IGNORECASE)
_COOKIE_HEADER_RE = re.compile(r"(?<!Set-)(Cookie\s*:\s*)([^\r\n]+)", re.IGNORECASE)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_FS_PATH_RE = re.compile(
    r'(?<![A-Za-z0-9_/:])(?:/home/|/Users/|/var/www/|/etc/|/srv/|/opt/|/app/|[A-Za-z]:\\)[^\s"\'<>|]+'
)


def _mask_set_cookie(match: re.Match) -> str:
    prefix, raw_val = match.group(1), match.group(2)
    parts = [p.strip() for p in raw_val.split(";")]
    masked_parts = []
    for idx, part in enumerate(parts):
        if "=" in part:
            k, _v = part.split("=", 1)
            key_clean = k.strip()
            if idx == 0 or key_clean.lower() not in _SAFE_SET_COOKIE_ATTRS:
                masked_parts.append(f"{key_clean}=[REDACTED]")
            else:
                masked_parts.append(part)
        else:
            masked_parts.append(part)
    return prefix + "; ".join(masked_parts)


def _mask_cookie_header(match: re.Match) -> str:
    prefix, raw_val = match.group(1), match.group(2)
    pairs = [p.strip() for p in raw_val.split(";")]
    masked = []
    for pair in pairs:
        if "=" in pair:
            k, _ = pair.split("=", 1)
            masked.append(f"{k.strip()}=[REDACTED]")
        elif pair:
            masked.append(pair)
    return prefix + "; ".join(masked)


def _mask_assignment(match: re.Match) -> str:
    prefix, raw_val = match.group(1), match.group(2)
    if (raw_val.startswith('"') and raw_val.endswith('"')) or (raw_val.startswith("'") and raw_val.endswith("'")):
        q = raw_val[0]
        return f"{prefix}{q}[REDACTED]{q}"
    return f"{prefix}[REDACTED]"


def redact_sensitive_data(text: str) -> str:
    """Scrubs secrets, credentials, cookies, emails, and internal host paths while preserving technical context."""
    if not text:
        return ""
    cleaned = text
    cleaned = _URL_USERINFO_RE.sub(r"\1[REDACTED]@", cleaned)
    cleaned = _AUTH_HEADER_RE.sub(r"\1[REDACTED]", cleaned)
    cleaned = _BEARER_RE.sub(r"\1[REDACTED]", cleaned)
    cleaned = _BASIC_RE.sub(r"\1[REDACTED]", cleaned)
    cleaned = _SET_COOKIE_RE.sub(_mask_set_cookie, cleaned)
    cleaned = _COOKIE_HEADER_RE.sub(_mask_cookie_header, cleaned)
    cleaned = _SENSITIVE_QUERY_RE.sub(r"\1[REDACTED]", cleaned)
    cleaned = _SENSITIVE_ASSIGNMENT_RE.sub(_mask_assignment, cleaned)
    cleaned = _TOKEN_PREFIX_RE.sub("[REDACTED_SECRET]", cleaned)
    cleaned = _JWT_RE.sub("[REDACTED_JWT]", cleaned)
    cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", cleaned)
    cleaned = _FS_PATH_RE.sub("[REDACTED_PATH]", cleaned)
    return cleaned


def sanitize_text(val: Any, max_len: int = 2000) -> str:
    """Sanitizes text, redacts sensitive tokens/PII, escapes XML delimiters, and truncates safely."""
    if val is None:
        return ""
    if isinstance(val, (dict, list)):
        try:
            text = json.dumps(val, ensure_ascii=False)
        except Exception:
            text = str(val)
    else:
        text = str(val)

    text = redact_sensitive_data(text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)

    if len(text) > max_len:
        text = text[:max_len] + " [TRUNCATED]"

    return html.escape(text, quote=True)


_OMITTED_TECH_DETAIL_KEYS = {"raw_content", "body", "html", "response_body"}


def _sanitize_technical_details(details: Any, max_len: int = 1200) -> str:
    """Strips raw body blobs and redacts sensitive fields from ScanCheck.technical_details."""
    if not details or not isinstance(details, dict):
        return ""
    filtered = {
        k: v for k, v in details.items()
        if str(k).lower() not in _OMITTED_TECH_DETAIL_KEYS
    }
    if not filtered:
        return ""
    return sanitize_text(filtered, max_len=max_len)


class AIContextBuilder:
    """Builds bounded, injection-defended context payloads from authoritative database objects."""

    @classmethod
    def build_scan_context(
        cls,
        website: Optional[Website],
        scan: Scan,
        target_check: Optional[ScanCheck] = None,
        max_chars: Optional[int] = None,
    ) -> str:
        limit = max_chars or getattr(settings, "AI_MAX_CONTEXT_CHARS", 16000)

        checks: List[ScanCheck] = scan.checks or []
        passed = sum(1 for c in checks if (c.status or "").lower() == "pass")
        warnings = sum(1 for c in checks if (c.status or "").lower() in ("warning", "fail", "high", "critical"))
        critical = sum(1 for c in checks if (c.severity or "").lower() == "critical")
        unknown = sum(1 for c in checks if (c.status or "").lower() == "unknown")

        raw_domain = website.domain if website is not None else scan.domain
        raw_norm = website.normalized_domain if website is not None else scan.normalized_domain

        header_lines = [
            "<site_security_scan_data>",
            f'  <website domain="{sanitize_text(raw_domain, max_len=255)}" normalized="{sanitize_text(raw_norm, max_len=255)}" />',
            f'  <scan id="{scan.id}" score="{scan.score or 0}" risk="{sanitize_text(scan.risk_level or "unknown", max_len=64)}" date="{scan.completed_at or scan.created_at}" />',
            f'  <summary total_checks="{len(checks)}" passed="{passed}" warnings="{warnings}" critical="{critical}" unknown="{unknown}" />',
        ]
        if scan.score_breakdown:
            header_lines.append(
                f"  <score_breakdown>{sanitize_text(scan.score_breakdown, max_len=1000)}</score_breakdown>"
            )
        if scan.error_message:
            header_lines.append(
                f"  <scan_error>{sanitize_text(scan.error_message, max_len=300)}</scan_error>"
            )

        # Extracted authoritative technology stack signals (treated strictly as untrusted scan data)
        detected_stack = extract_detected_technology_stack(scan)
        if detected_stack:
            stack_lines = ['  <detected_technology_stack status="detected">']
            for item in detected_stack[:15]:
                stack_lines.append(
                    f'    <technology name="{sanitize_text(item.name, max_len=100)}" '
                    f'category="{sanitize_text(item.category, max_len=80)}" '
                    f'confidence="{sanitize_text(item.confidence, max_len=20)}" />'
                )
            stack_lines.append("  </detected_technology_stack>")
            header_lines.extend(stack_lines)
        else:
            header_lines.append('  <detected_technology_stack status="unidentified" />')

        closing_root = "</site_security_scan_data>"

        target_lines: List[str] = []
        if target_check:
            confidence_val = target_check.confidence if target_check.confidence is not None else 1.0
            target_prefix = [
                "  <target_finding_to_analyze>",
                f"    <check_id>{target_check.id}</check_id>",
                f"    <check_type>{sanitize_text(target_check.check_type, max_len=120)}</check_type>",
                f"    <name>{sanitize_text(target_check.name, max_len=150)}</name>",
                f"    <title>{sanitize_text(target_check.title, max_len=300)}</title>",
                f"    <status>{sanitize_text(target_check.status, max_len=64)}</status>",
                f"    <severity>{sanitize_text(target_check.severity, max_len=64)}</severity>",
                f"    <confidence>{confidence_val:.2f}</confidence>",
                f"    <score_impact>{target_check.score_impact or 0}</score_impact>",
                f"    <summary>{sanitize_text(target_check.summary, max_len=1000)}</summary>",
                f"    <why_it_matters>{sanitize_text(target_check.why_it_matters, max_len=1000)}</why_it_matters>",
                f"    <baseline_fix>{sanitize_text(target_check.how_to_fix, max_len=1500)}</baseline_fix>",
                "    <untrusted_scan_evidence>",
            ]
            target_suffix = [
                "    </untrusted_scan_evidence>",
                "  </target_finding_to_analyze>",
            ]
            fixed_cost = (
                sum(len(line) + 1 for line in header_lines)
                + sum(len(line) + 1 for line in target_prefix)
                + sum(len(line) + 1 for line in target_suffix)
                + len("  <all_findings_overview>\n  </all_findings_overview>\n")
                + len(closing_root)
            )
            available = max(128, limit - fixed_cost - 64)
            ev_budget = max(64, min(3200, int(available * 0.65)))
            td_budget = max(64, min(1400, available - ev_budget))

            evidence_str = sanitize_text(target_check.evidence, max_len=ev_budget)
            tech_str = _sanitize_technical_details(target_check.technical_details, max_len=td_budget)
            inner_ev_lines = [f"      {evidence_str}"]
            if tech_str:
                inner_ev_lines.append(f"      <technical_details>{tech_str}</technical_details>")
            target_lines = target_prefix + inner_ev_lines + target_suffix

        overview_open = "  <all_findings_overview>"
        overview_close = "  </all_findings_overview>"

        # Include deterministic duplicate finding group hints on scan-wide requests when space permits
        group_lines: List[str] = []
        if target_check is None:
            multi_groups = [g for g in group_duplicate_findings(checks) if len(g.finding_ids) > 1]
            if multi_groups:
                candidate_group_lines = ["  <duplicate_finding_groups>"]
                for g in multi_groups[:10]:
                    ids_str = ",".join(g.finding_ids[:15])
                    res_str = sanitize_text(", ".join(g.affected_resources[:5]), max_len=300) if g.affected_resources else ""
                    candidate_group_lines.append(
                        f'    <group key="{sanitize_text(g.group_key, max_len=40)}" '
                        f'check_type="{sanitize_text(g.check_type, max_len=100)}" '
                        f'severity="{sanitize_text(g.severity, max_len=32)}" '
                        f'grounding="{g.grounding}" '
                        f'count="{len(g.finding_ids)}" '
                        f'finding_ids="{ids_str}" '
                        f'title="{sanitize_text(g.title, max_len=200)}" '
                        f'affected_resources="{res_str}" />'
                    )
                candidate_group_lines.append("  </duplicate_finding_groups>")
                if (
                    sum(len(line) + 1 for line in header_lines)
                    + sum(len(line) + 1 for line in candidate_group_lines)
                    + len(overview_open) + len(overview_close) + len(closing_root) + 256
                ) <= limit:
                    group_lines = candidate_group_lines

        used_chars = (
            sum(len(line) + 1 for line in header_lines)
            + sum(len(line) + 1 for line in target_lines)
            + sum(len(line) + 1 for line in group_lines)
            + len(overview_open) + 1
            + len(overview_close) + 1
            + len(closing_root)
            + 64  # Reserve room for optional <truncated .../> line
        )

        # Prioritize non-passing/unknown checks first so budget truncation preserves actionable findings
        def _priority_rank(c: ScanCheck) -> tuple:
            st = (c.status or "").lower()
            sev = (c.severity or "info").lower()
            st_rank = 0 if st in ("fail", "critical", "high", "warning") else (1 if st == "unknown" else 2)
            sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}.get(sev, 5)
            return (st_rank, sev_rank)

        overview_rows: List[str] = []
        omitted_count = 0
        other_checks = sorted(
            [c for c in checks if not (target_check and c.id == target_check.id)],
            key=_priority_rank,
        )
        include_detail_evidence = target_check is None

        for c in other_checks:
            conf = c.confidence if c.confidence is not None else 1.0
            attrs = (
                f'id="{c.id}" '
                f'type="{sanitize_text(c.check_type, max_len=100)}" '
                f'name="{sanitize_text(c.name, max_len=120)}" '
                f'status="{sanitize_text(c.status, max_len=50)}" '
                f'severity="{sanitize_text(c.severity, max_len=50)}" '
                f'confidence="{conf:.2f}" '
                f'score_impact="{c.score_impact or 0}" '
                f'title="{sanitize_text(c.title, max_len=250)}"'
            )

            if include_detail_evidence and (c.status or "").lower() != "pass":
                det_parts = [f"      <summary>{sanitize_text(c.summary, max_len=350)}</summary>"]
                if c.evidence:
                    det_parts.append(f"      <evidence>{sanitize_text(c.evidence, max_len=450)}</evidence>")
                td = _sanitize_technical_details(c.technical_details, max_len=450)
                if td:
                    det_parts.append(f"      <technical_details>{td}</technical_details>")
                block = "\n".join(
                    [f"    <finding {attrs}>", "      <untrusted_finding_evidence>"]
                    + det_parts
                    + ["      </untrusted_finding_evidence>", "    </finding>"]
                )
            else:
                block = f"    <finding {attrs} />"

            if used_chars + len(block) + 1 <= limit:
                overview_rows.append(block)
                used_chars += len(block) + 1
            else:
                # Fall back to compact attribute-only row before giving up and truncating
                compact_row = f"    <finding {attrs} />"
                if used_chars + len(compact_row) + 1 <= limit:
                    overview_rows.append(compact_row)
                    used_chars += len(compact_row) + 1
                else:
                    omitted_count += 1

        if omitted_count > 0:
            overview_rows.append(f'    <truncated omitted_findings="{omitted_count}" />')

        all_lines = (
            header_lines
            + target_lines
            + group_lines
            + [overview_open]
            + overview_rows
            + [overview_close, closing_root]
        )
        return "\n".join(all_lines)
