"""
Scanly API - Deterministic Deep-Scan Duplicate Finding Grouping & Stack Extraction

Provides conservative, non-destructive grouping of equivalent non-passing ScanCheck
findings sharing the same root cause, check_type, severity, and remediation pattern,
plus safe extraction of detected web technology stack context from Scan and ScanCheck rows.
"""
import hashlib
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from app.models.scan import Scan, ScanCheck


@dataclass
class DetectedTechItem:
    name: str
    category: str = "Detected Technology"
    confidence: str = "high"
    source: str = "scan"


@dataclass
class FindingGroup:
    group_key: str
    title: str
    check_type: str
    severity: str
    finding_ids: List[str]
    affected_resources: List[str] = field(default_factory=list)
    shared_root_cause: str = ""
    shared_remediation: str = ""
    grounding: str = "heuristic"  # "evidence_confirmed" | "heuristic"


_URL_IN_TEXT_RE = re.compile(r"https?://[^\s,;\"'<>)\]]+", re.IGNORECASE)
_UUID_STRIP_RE = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.IGNORECASE)


def _normalize_for_root_key(text: Optional[str]) -> str:
    """Normalizes URLs, paths, and whitespace out of text to identify shared root-cause patterns."""
    if not text:
        return ""
    cleaned = _URL_IN_TEXT_RE.sub("<url>", str(text))
    cleaned = _UUID_STRIP_RE.sub("<id>", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    return cleaned[:300]


def _extract_resource_targets(check: ScanCheck) -> List[str]:
    targets: List[str] = []
    details = check.technical_details if isinstance(check.technical_details, dict) else {}
    for key in ("url", "page_url", "affected_url", "endpoint", "resource", "cookie_name", "header_name", "host"):
        val = details.get(key)
        if isinstance(val, str) and val.strip():
            targets.append(val.strip()[:200])
    for list_key in ("urls", "affected_urls", "pages", "samples"):
        vals = details.get(list_key)
        if isinstance(vals, list):
            for item in vals[:10]:
                if isinstance(item, str) and item.strip():
                    targets.append(item.strip()[:200])
                elif isinstance(item, dict) and isinstance(item.get("url"), str):
                    targets.append(item["url"].strip()[:200])
    if check.evidence:
        for m in _URL_IN_TEXT_RE.findall(str(check.evidence))[:5]:
            targets.append(m[:200])
    # Deduplicate preserving order
    seen = set()
    unique: List[str] = []
    for t in targets:
        if t not in seen:
            seen.add(t)
            unique.append(t)
    return unique


def _distinct_asset_qualifier(check: ScanCheck) -> str:
    """
    Prevents unrelated assets (e.g. different subdomains/cookies/services with distinct fixes)
    from being collapsed together purely by check_type.
    """
    details = check.technical_details if isinstance(check.technical_details, dict) else {}
    for key in ("cookie_name", "service_name", "subdomain"):
        val = details.get(key)
        if isinstance(val, str) and val.strip():
            return f"{key}:{val.strip().lower()[:80]}"
    return ""


def group_duplicate_findings(checks: List[ScanCheck]) -> List[FindingGroup]:
    """
    Conservatively groups non-passing ScanCheck findings that share the exact same
    check_type, severity, asset qualifier, and normalized remediation/root-cause signature.
    Never modifies, merges, or deletes the original ScanCheck objects or IDs.
    """
    actionable = [
        c for c in checks
        if (c.status or "").lower() not in ("pass", "not_applicable")
    ]
    buckets: Dict[Tuple[str, str, str, str], List[ScanCheck]] = {}
    for c in actionable:
        ct = (c.check_type or "").strip().lower()
        sev = (c.severity or "info").strip().lower()
        remediation_sig = _normalize_for_root_key(c.how_to_fix) or _normalize_for_root_key(c.title)
        asset_q = _distinct_asset_qualifier(c)
        bucket_key = (ct, sev, remediation_sig, asset_q)
        buckets.setdefault(bucket_key, []).append(c)

    groups: List[FindingGroup] = []
    for (ct, sev, rem_sig, asset_q), items in buckets.items():
        raw_hash = hashlib.sha256(f"{ct}|{sev}|{rem_sig}|{asset_q}".encode("utf-8")).hexdigest()[:12]
        group_key = f"grp_{raw_hash}"
        finding_ids = [str(item.id) for item in items]
        resources: List[str] = []
        seen_res = set()
        for item in items:
            for r in _extract_resource_targets(item):
                if r not in seen_res:
                    seen_res.add(r)
                    resources.append(r)

        representative = items[0]
        is_confirmed = len(items) > 1 and (bool(resources) or bool(representative.evidence))
        groups.append(
            FindingGroup(
                group_key=group_key,
                title=representative.title or ct,
                check_type=representative.check_type,
                severity=representative.severity or sev,
                finding_ids=finding_ids,
                affected_resources=resources[:15],
                shared_root_cause=representative.why_it_matters or representative.summary or "",
                shared_remediation=representative.how_to_fix or "",
                grounding="evidence_confirmed" if is_confirmed else "heuristic",
            )
        )

    return groups


def extract_detected_technology_stack(scan: Scan) -> List[DetectedTechItem]:
    """
    Extracts authoritatively detected technology stack signals from Scan.scan_metadata
    and ScanChecks without fabricating undetected platforms.
    """
    detected: Dict[str, DetectedTechItem] = {}

    def _add(name: str, category: str = "Detected Technology", confidence: str = "high", source: str = "scan") -> None:
        clean_name = str(name).strip()
        if not clean_name:
            return
        key = clean_name.lower()
        if key not in detected:
            detected[key] = DetectedTechItem(
                name=clean_name[:120],
                category=str(category).strip()[:80] or "Detected Technology",
                confidence=str(confidence).strip().lower() if confidence in ("high", "medium", "low") else "medium",
                source=source,
            )

    meta = scan.scan_metadata if isinstance(scan.scan_metadata, dict) else {}
    raw_techs = meta.get("technologies")
    if isinstance(raw_techs, list):
        for entry in raw_techs:
            if isinstance(entry, dict) and entry.get("name"):
                _add(entry["name"], entry.get("category", "Detected Technology"), entry.get("confidence", "high"), "scan_metadata")
            elif isinstance(entry, str):
                _add(entry, "Detected Technology", "medium", "scan_metadata")

    app_sec = meta.get("application_security")
    if isinstance(app_sec, dict):
        sd = app_sec.get("server_disclosure")
        if isinstance(sd, dict):
            srv = sd.get("server") or sd.get("server_header")
            if isinstance(srv, str) and srv.strip():
                _add(srv, "Web Server / Header", "high", "server_header")

    for c in (scan.checks or []):
        details = c.technical_details if isinstance(c.technical_details, dict) else {}
        for k in ("technologies", "disclosed_technologies", "detected_technologies"):
            val = details.get(k)
            if isinstance(val, list):
                for item in val:
                    if isinstance(item, dict) and item.get("name"):
                        _add(item["name"], item.get("category", "Detected Technology"), item.get("confidence", "medium"), c.check_type)
                    elif isinstance(item, str):
                        _add(item, "Detected Technology", "medium", c.check_type)

        if (c.check_type or "").lower() == "technology_detection":
            ev = str(c.evidence or "")
            summary = str(c.summary or "")
            for src_text in (ev, summary):
                for prefix in ("Identified components:", "Passive fingerprinting identified:"):
                    if prefix in src_text:
                        tail = src_text.split(prefix, 1)[1]
                        for part in tail.split(","):
                            _add(part.strip().rstrip("."), "Detected Technology", "high", "technology_detection")

    return list(detected.values())
