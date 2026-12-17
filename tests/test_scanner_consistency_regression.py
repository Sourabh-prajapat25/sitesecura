"""
Regression Test Suite — SiteSecura Scanner Consistency Audit & Stage 2 Fixes

Covers:
1. Unreachable system DNS server -> bounded failover to healthy fallback (and healthy resolver reuse).
2. Private / split-horizon system DNS respected first; public fallback disabled when configured.
3. DNS Timeout & SERVFAIL -> CheckStatus.UNKNOWN (zero deduction) and zero internal DNS IP leakage.
4. Genuine NXDOMAIN / NoAnswer -> CheckStatus.WARNING for missing SPF (-7) / DMARC (-8).
5. Valid SPF, case-insensitive SPF, multiple SPF detection (RFC 7208), valid DMARC.
6. Resolver recovery when an active healthy resolver later fails mid-scan.
7. Referrer-Policy WARNING (-2), SSL UNKNOWN (0), INFO/UNKNOWN/NOT_APPLICABLE zero-deduction invariant.
8. CSP Report-Only distinction & CSP frame-ancestors clickjacking protection.
9. Domain bare-fragment/query normalization + SSRF guard preservation.
10. Scoring determinism, PDF category grouping (http_redirect, dkim_status, referrer_policy), and DB persistence + scan_metadata versioning.
"""
import base64
import os
import re
import sys
import uuid
import zlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Tuple
from unittest.mock import patch

import dns.exception
import dns.resolver
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from scanner.dns_check import check_dns_email_security
from scanner.domain import normalize_domain, SSRFValidationError
from scanner.headers_check import check_security_headers
from scanner.http_check import check_http_https
from scanner.models import (
    CheckStatus,
    Finding,
    RiskLevel,
    ScanResult,
    Severity,
    SCANNER_VERSION,
    SCORING_VERSION,
)
from scanner.network.models import SafeNetworkConfig
from scanner.network.resolver import MockResolver
from scanner.scoring import calculate_score
from scanner.ssl_check import check_ssl_certificate

from app.db.base import Base
from app.models.scan import Scan, ScanCheck, Report
from app.services.pdf_service import build_report_snapshot, generate_pdf_report
from app.services.scan_service import execute_scan_job


@dataclass
class _FakeTxtRdata:
    strings: List[bytes]

    def to_text(self) -> str:
        return '"' + "".join(s.decode("utf-8") for s in self.strings) + '"'


@dataclass
class _FakeARdata:
    val: str

    def to_text(self) -> str:
        return self.val


def _make_resolver_factory(
    system_ns: List[str],
    handlers: Dict[str, object],
    call_log: List[Tuple[str, str, str]],
):
    """Builds a deterministic fake dnspython Resolver factory keyed by nameserver."""

    class _FakeResolver:
        def __init__(self):
            self.nameservers = list(system_ns)
            self.timeout = 1.0
            self.lifetime = 2.5

        def resolve(self, qname: str, rdtype: str):
            ns = self.nameservers[0] if self.nameservers else "none"
            call_log.append((ns, qname, rdtype))
            handler = handlers[ns]
            return handler(qname, rdtype)

    return _FakeResolver


# ---------------------------------------------------------------------------
# 1-6: DNS RESOLVER FAILOVER, RECOVERY, PRIVATE DNS & SPF/DMARC PARSING
# ---------------------------------------------------------------------------

def test_dns_unreachable_system_servers_failover_and_reuse_healthy_fallback():
    """Dead 10.x system resolvers fail once, fail over to 1.1.1.1, and 1.1.1.1 is reused for all subsequent queries."""
    call_log: List[Tuple[str, str, str]] = []
    dead_ns = ["10.66.8.1", "10.8.60.1", "192.168.1.1"]

    def dead_handler(qname, rdtype):
        raise dns.resolver.LifetimeTimeout()

    def healthy_handler(qname, rdtype):
        if rdtype == "A":
            return [_FakeARdata("142.250.190.46")]
        if rdtype == "TXT" and qname == "example.com":
            return [_FakeTxtRdata([b"v=spf1 include:_spf.example.com ~all"])]
        if rdtype == "TXT" and qname == "_dmarc.example.com":
            return [_FakeTxtRdata([b"v=DMARC1; p=reject; rua=mailto:sec@example.com"])]
        raise dns.resolver.NoAnswer()

    handlers = {ns: dead_handler for ns in dead_ns}
    handlers["1.1.1.1"] = healthy_handler
    handlers["8.8.8.8"] = healthy_handler

    dns_meta: Dict[str, object] = {}
    res = check_dns_email_security(
        "example.com",
        timeout_seconds=2.0,
        per_server_timeout=0.2,
        allow_public_fallback=True,
        fallback_nameservers=("1.1.1.1", "8.8.8.8"),
        resolver_factory=_make_resolver_factory(dead_ns, handlers, call_log),
        dns_metadata=dns_meta,
    )

    # Every dead system server was attempted only ONCE (on the first query 'A'), never 7 times!
    dead_calls = [c for c in call_log if c[0] in dead_ns]
    assert len(dead_calls) == len(dead_ns)
    assert all(qname == "example.com" and rdtype == "A" for _, qname, rdtype in dead_calls)

    # All subsequent queries went directly to healthy 1.1.1.1
    assert any(ns == "1.1.1.1" and qname == "_dmarc.example.com" for ns, qname, _ in call_log)
    assert dns_meta["fallback_used"] is True
    assert dns_meta["mode"] == "public_fallback"

    findings = {f.check_type: f for f in res["findings"]}
    assert findings["spf_record"].status == CheckStatus.PASS
    assert findings["spf_record"].score_impact == 0
    assert findings["dmarc_record"].status == CheckStatus.PASS
    assert findings["dmarc_record"].score_impact == 0


def test_dns_respects_healthy_private_split_horizon_resolver_without_bypass():
    """When system/configured private DNS answers cleanly, public fallback 1.1.1.1 is NEVER contacted."""
    call_log: List[Tuple[str, str, str]] = []
    private_ns = ["192.168.50.53"]

    def internal_handler(qname, rdtype):
        if rdtype == "TXT" and qname == "corp.example":
            return [_FakeTxtRdata([b"V=SPF1 -all"])]
        if rdtype == "TXT" and qname == "_dmarc.corp.example":
            return [_FakeTxtRdata([b"v=DMARC1; P=Quarantine"])]
        raise dns.resolver.NoAnswer()

    def public_should_not_be_called(qname, rdtype):
        raise AssertionError("Public fallback bypassed healthy primary/private resolver!")

    dns_meta: Dict[str, object] = {}
    res = check_dns_email_security(
        "corp.example",
        nameservers=private_ns,
        allow_public_fallback=True,
        fallback_nameservers=("1.1.1.1",),
        resolver_factory=_make_resolver_factory(
            private_ns,
            {"192.168.50.53": internal_handler, "1.1.1.1": public_should_not_be_called},
            call_log,
        ),
        dns_metadata=dns_meta,
    )

    assert all(ns == "192.168.50.53" for ns, _, _ in call_log)
    assert dns_meta["fallback_used"] is False
    assert dns_meta["mode"] == "configured"

    findings = {f.check_type: f for f in res["findings"]}
    assert findings["spf_record"].status == CheckStatus.PASS
    assert findings["dmarc_record"].status == CheckStatus.PASS
    assert "p=quarantine" in findings["dmarc_record"].title.lower()


def test_dns_timeout_with_fallback_disabled_reports_unknown_and_zero_deduction():
    """Timeout when no healthy resolver is permitted emits UNKNOWN (0 impact) and never leaks internal resolver IPs."""
    call_log: List[Tuple[str, str, str]] = []
    secret_internal_dns = ["10.99.88.77"]

    def timeout_handler(qname, rdtype):
        raise dns.resolver.LifetimeTimeout()

    def public_should_not_run(qname, rdtype):
        raise AssertionError("Public fallback must not run when allow_public_fallback=False")

    dns_meta: Dict[str, object] = {}
    res = check_dns_email_security(
        "example.com",
        timeout_seconds=1.0,
        per_server_timeout=0.1,
        nameservers=secret_internal_dns,
        allow_public_fallback=False,
        fallback_nameservers=("1.1.1.1",),
        resolver_factory=_make_resolver_factory(
            secret_internal_dns,
            {"10.99.88.77": timeout_handler, "1.1.1.1": public_should_not_run},
            call_log,
        ),
        dns_metadata=dns_meta,
    )

    assert dns_meta["fallback_permitted"] is False
    assert dns_meta["fallback_used"] is False
    assert dns_meta["inconclusive_queries"] >= 2

    findings = {f.check_type: f for f in res["findings"]}
    for key in ("spf_record", "dmarc_record"):
        assert findings[key].status == CheckStatus.UNKNOWN
        assert findings[key].score_impact == 0
        assert findings[key].severity == Severity.INFO
        assert "10.99.88.77" not in (findings[key].evidence or "")
        assert "10.99.88.77" not in findings[key].summary


def test_dns_servfail_all_servers_reports_unknown():
    """Upstream SERVFAIL on all resolvers produces UNKNOWN with zero penalty, never Missing SPF/DMARC."""
    call_log: List[Tuple[str, str, str]] = []

    def servfail_handler(qname, rdtype):
        exc = dns.resolver.NoNameservers("All nameservers failed to answer the query: SERVFAIL")
        raise exc

    res = check_dns_email_security(
        "servfail.example",
        timeout_seconds=1.0,
        per_server_timeout=0.1,
        allow_public_fallback=False,
        nameservers=["198.51.100.2"],
        resolver_factory=_make_resolver_factory(["198.51.100.2"], {"198.51.100.2": servfail_handler}, call_log),
    )

    findings = {f.check_type: f for f in res["findings"]}
    assert findings["spf_record"].status == CheckStatus.UNKNOWN
    assert findings["spf_record"].score_impact == 0
    assert "servfail" in findings["spf_record"].summary.lower()
    assert findings["dmarc_record"].status == CheckStatus.UNKNOWN
    assert findings["dmarc_record"].score_impact == 0


def test_dns_nxdomain_and_missing_spf_dmarc_are_genuine_warnings():
    """Authoritative NXDOMAIN and NoAnswer on healthy DNS accurately emit Missing SPF (-7) and Missing DMARC (-8)."""
    call_log: List[Tuple[str, str, str]] = []

    def nxdomain_noanswer_handler(qname, rdtype):
        if qname.startswith("_dmarc."):
            raise dns.resolver.NXDOMAIN()
        if rdtype == "TXT":
            return [_FakeTxtRdata([b"google-site-verification=abc123"])]  # TXT exists, no v=spf1
        raise dns.resolver.NoAnswer()

    res = check_dns_email_security(
        "noemail.example",
        nameservers=["1.1.1.1"],
        allow_public_fallback=False,
        resolver_factory=_make_resolver_factory(["1.1.1.1"], {"1.1.1.1": nxdomain_noanswer_handler}, call_log),
    )

    findings = {f.check_type: f for f in res["findings"]}
    assert findings["spf_record"].status == CheckStatus.WARNING
    assert findings["spf_record"].score_impact == -7
    assert findings["dmarc_record"].status == CheckStatus.WARNING
    assert findings["dmarc_record"].score_impact == -8


def test_dns_multiple_spf_records_detected():
    """Multiple v=spf1 TXT records must be flagged as RFC 7208 violation (WARNING, -7)."""
    call_log: List[Tuple[str, str, str]] = []

    def multi_spf_handler(qname, rdtype):
        if rdtype == "TXT" and qname == "multispf.example":
            return [
                _FakeTxtRdata([b"v=spf1 include:_spf.google.com ~all"]),
                _FakeTxtRdata([b"v=spf1 include:sendgrid.net ~all"]),
            ]
        if rdtype == "TXT" and qname == "_dmarc.multispf.example":
            return [_FakeTxtRdata([b"v=DMARC1; p=none"])]
        raise dns.resolver.NoAnswer()

    res = check_dns_email_security(
        "multispf.example",
        nameservers=["1.1.1.1"],
        allow_public_fallback=False,
        resolver_factory=_make_resolver_factory(["1.1.1.1"], {"1.1.1.1": multi_spf_handler}, call_log),
    )

    assert res["dns_data"]["spf_multiple_records"] is True
    assert len(res["dns_data"]["spf_records"]) == 2
    findings = {f.check_type: f for f in res["findings"]}
    assert findings["spf_record"].status == CheckStatus.WARNING
    assert findings["spf_record"].score_impact == -7
    assert "multiple spf" in findings["spf_record"].name.lower()


def test_dns_resolver_recovery_mid_scan():
    """If the active primary resolver fails halfway through a scan, the session fails over cleanly to secondary."""
    call_log: List[Tuple[str, str, str]] = []
    state = {"ns1_queries": 0}

    def flaky_primary(qname, rdtype):
        state["ns1_queries"] += 1
        if rdtype in ("A", "AAAA", "NS", "MX"):
            raise dns.resolver.NoAnswer()
        # Crash starting on TXT SPF query
        raise dns.resolver.LifetimeTimeout()

    def healthy_secondary(qname, rdtype):
        if rdtype == "TXT" and qname == "recover.example":
            return [_FakeTxtRdata([b"v=spf1 -all"])]
        if rdtype == "TXT" and qname == "_dmarc.recover.example":
            return [_FakeTxtRdata([b"v=DMARC1; p=reject"])]
        raise dns.resolver.NoAnswer()

    res = check_dns_email_security(
        "recover.example",
        timeout_seconds=1.5,
        per_server_timeout=0.2,
        nameservers=["198.51.100.1", "198.51.100.2"],
        allow_public_fallback=False,
        resolver_factory=_make_resolver_factory(
            ["198.51.100.1", "198.51.100.2"],
            {"198.51.100.1": flaky_primary, "198.51.100.2": healthy_secondary},
            call_log,
        ),
    )

    findings = {f.check_type: f for f in res["findings"]}
    assert findings["spf_record"].status == CheckStatus.PASS
    assert findings["dmarc_record"].status == CheckStatus.PASS
    assert any(ns == "198.51.100.2" and qname == "_dmarc.recover.example" for ns, qname, _ in call_log)


# ---------------------------------------------------------------------------
# 7-9: SCORING INVARIANTS, HEADERS (CSP REPORT-ONLY, FRAME-ANCESTORS, REFERRER), SSL TIMEOUT, DOMAIN
# ---------------------------------------------------------------------------

def test_referrer_policy_warning_and_zero_deduction_invariant_on_info_unknown():
    """Missing Referrer-Policy is WARNING (-2); INFO/UNKNOWN/NOT_APPLICABLE never deduct score."""
    res = check_security_headers({})
    findings = {f.check_type: f for f in res["findings"]}
    ref = findings["referrer_policy"]
    assert ref.status == CheckStatus.WARNING
    assert ref.severity == Severity.LOW
    assert ref.score_impact == -2

    # Inject accidental negative impacts onto INFO, UNKNOWN, NOT_APPLICABLE and verify scoring engine zeroes them out
    synthetic = [
        Finding("tech", "Tech", CheckStatus.INFO, Severity.INFO, -5, "Tech", "s", "w", "h", 0, "https://owasp.org"),
        Finding("dkim_status", "DKIM", CheckStatus.UNKNOWN, Severity.INFO, -15, "DKIM", "s", "w", "h", 0, "https://owasp.org"),
        Finding("na_check", "NA", CheckStatus.NOT_APPLICABLE, Severity.INFO, -10, "NA", "s", "w", "h", 0, "https://owasp.org"),
        ref,
    ]
    score, risk, _, passed, total = calculate_score(synthetic)
    assert score == 98  # Only Referrer-Policy WARNING (-2) deducts
    assert risk == RiskLevel.EXCELLENT
    assert passed == 0
    assert total == 3  # NOT_APPLICABLE excluded


def test_ssl_timeout_produces_unknown_with_zero_deduction():
    """TLS TimeoutError produces CheckStatus.UNKNOWN with score_impact == 0."""
    resolver = MockResolver({"timeout-tls.example": ["93.184.216.34"]})
    with patch("scanner.ssl_check.socket.create_connection", side_effect=TimeoutError("timed out")):
        res = check_ssl_certificate("timeout-tls.example", timeout_seconds=1.0, resolver=resolver)

    assert len(res["findings"]) == 1
    f = res["findings"][0]
    assert f.check_type == "ssl_connection"
    assert f.status == CheckStatus.UNKNOWN
    assert f.severity == Severity.INFO
    assert f.score_impact == 0


def test_headers_csp_report_only_and_frame_ancestors():
    """
    - CSP-Report-Only alone warns accurately (still -8 for missing enforced CSP) with Report-Only evidence.
    - Enforced CSP 'frame-ancestors' satisfies Clickjacking Protection even without X-Frame-Options.
    - Report-Only 'frame-ancestors' alone does NOT satisfy enforced Clickjacking Protection.
    """
    ro_only = check_security_headers({
        "Content-Security-Policy-Report-Only": "default-src 'self'; frame-ancestors 'none'",
    })
    ro_map = {f.check_type: f for f in ro_only["findings"]}
    assert ro_map["csp"].status == CheckStatus.WARNING
    assert ro_map["csp"].score_impact == -8
    assert "report-only" in ro_map["csp"].title.lower()
    assert "report-only" in (ro_map["csp"].evidence or "").lower()
    # Report-Only frame-ancestors does NOT enforce framing protection
    assert ro_map["x_frame_options"].status == CheckStatus.WARNING
    assert ro_map["x_frame_options"].score_impact == -4

    enforced_csp = check_security_headers({
        "Content-Security-Policy": "default-src 'self'; frame-ancestors 'self' https://portal.example",
    })
    enforced_map = {f.check_type: f for f in enforced_csp["findings"]}
    assert enforced_map["csp"].status == CheckStatus.PASS
    assert enforced_map["x_frame_options"].status == CheckStatus.PASS
    assert enforced_map["x_frame_options"].score_impact == 0
    assert "frame-ancestors" in (enforced_map["x_frame_options"].evidence or "").lower()


def test_domain_fragment_and_query_normalization_preserves_ssrf():
    """Bare domain#frag and domain?query normalize cleanly while unsafe targets still raise SSRFValidationError."""
    assert normalize_domain("google.com#frag") == "google.com"
    assert normalize_domain("google.com?q=1#top") == "google.com"
    assert normalize_domain("https://google.com:443#frag") == "google.com"
    assert normalize_domain("EXAMPLE.COM:8080/path?a=1#frag") == "example.com"

    for unsafe in ("127.0.0.1#frag", "localhost#frag", "internal.lan?a=1", "file:///etc/passwd"):
        with pytest.raises(SSRFValidationError):
            normalize_domain(unsafe)


# ---------------------------------------------------------------------------
# 10: SCORING DETERMINISM, PDF CATEGORY GROUPING & DB PERSISTENCE
# ---------------------------------------------------------------------------

def test_scoring_determinism_permutation_invariant():
    """Scoring must return identical score, risk_level, and breakdown regardless of finding order."""
    base_findings = [
        Finding("http_redirect", "Redirect", CheckStatus.WARNING, Severity.MEDIUM, -10, "T1", "s", "w", "h", 5, "https://owasp.org"),
        Finding("https_availability", "HTTPS", CheckStatus.PASS, Severity.INFO, 0, "T2", "s", "w", "h", 0, "https://owasp.org"),
        Finding("ssl_validity", "SSL", CheckStatus.PASS, Severity.INFO, 0, "T3", "s", "w", "h", 0, "https://owasp.org"),
        Finding("spf_record", "SPF", CheckStatus.PASS, Severity.INFO, 0, "T4", "s", "w", "h", 0, "https://owasp.org"),
        Finding("dmarc_record", "DMARC", CheckStatus.PASS, Severity.INFO, 0, "T5", "s", "w", "h", 0, "https://owasp.org"),
        Finding("dkim_status", "DKIM", CheckStatus.UNKNOWN, Severity.INFO, 0, "T6", "s", "w", "h", 5, "https://owasp.org"),
        Finding("hsts", "HSTS", CheckStatus.WARNING, Severity.MEDIUM, -8, "T7", "s", "w", "h", 2, "https://owasp.org"),
        Finding("csp", "CSP", CheckStatus.WARNING, Severity.MEDIUM, -8, "T8", "s", "w", "h", 15, "https://owasp.org"),
        Finding("x_frame_options", "XFO", CheckStatus.PASS, Severity.INFO, 0, "T9", "s", "w", "h", 0, "https://owasp.org"),
        Finding("x_content_type_options", "XCTO", CheckStatus.WARNING, Severity.LOW, -3, "T10", "s", "w", "h", 2, "https://owasp.org"),
        Finding("referrer_policy", "RefPol", CheckStatus.WARNING, Severity.LOW, -2, "T11", "s", "w", "h", 2, "https://owasp.org"),
        Finding("cookie_security", "Cookie", CheckStatus.WARNING, Severity.MEDIUM, -7, "T12", "s", "w", "h", 10, "https://owasp.org"),
        Finding("technology_detection", "Tech", CheckStatus.INFO, Severity.INFO, 0, "T13", "s", "w", "h", 0, "https://owasp.org"),
    ]
    score1, risk1, bd1, p1, t1 = calculate_score(base_findings)
    score2, risk2, bd2, p2, t2 = calculate_score(list(reversed(base_findings)))
    assert (score1, risk1, bd1, p1, t1) == (score2, risk2, bd2, p2, t2)
    assert score1 == 62
    assert risk1 == RiskLevel.MEDIUM
    assert p1 == 5
    assert t1 == 13


def _decompress_pdf_streams(raw: bytes) -> str:
    text_chunks: List[str] = []
    pos = 0
    while True:
        idx = raw.find(b"stream", pos)
        if idx == -1:
            break
        end_idx = raw.find(b"endstream", idx)
        if end_idx == -1:
            break
        start_body = idx + 6
        while raw[start_body : start_body + 1] in (b"\r", b"\n"):
            start_body += 1
        header_start = raw.rfind(b"<<", 0, idx)
        header = raw[header_start:idx].decode("latin1", errors="ignore")
        length_m = re.search(r"/Length\s+(\d+)", header)
        body = raw[start_body : start_body + int(length_m.group(1))] if length_m else raw[start_body:end_idx].rstrip(b"\r\n")
        try:
            text_chunks.append(zlib.decompress(body).decode("latin1", errors="ignore"))
        except Exception:
            try:
                raw_a85 = body.strip()
                if not raw_a85.endswith(b"~>"):
                    raw_a85 += b"~>"
                text_chunks.append(zlib.decompress(base64.a85decode(raw_a85, adobe=True)).decode("latin1", errors="ignore"))
            except Exception:
                pass
        pos = end_idx + 9
    joined = "\n".join(text_chunks)
    return joined.replace(r"\(", "(").replace(r"\)", ")")


def test_pdf_category_grouping_includes_redirect_dkim_and_referrer(tmp_path):
    """PDF category breakdown & snapshot include http_redirect, dkim_status, referrer_policy and match UI counts."""
    scan_id = uuid.uuid4()
    scan = Scan(
        id=scan_id,
        domain="consistency-pdf.example",
        normalized_domain="consistency-pdf.example",
        status="completed",
        score=88,
        risk_level="Good",
        passed_checks_count=3,
        total_checks_count=7,
        scan_duration_ms=2100,
        created_at=datetime.now(timezone.utc),
    )
    checks = [
        ScanCheck(id=uuid.uuid4(), scan_id=scan_id, check_type="http_redirect", name="Redirect", title="HTTP Redirect Missing", status="warning", severity="medium", summary="No HTTP redirect", score_impact=-10, estimated_fix_minutes=5, confidence=1.0),
        ScanCheck(id=uuid.uuid4(), scan_id=scan_id, check_type="https_availability", name="HTTPS", title="HTTPS Active", status="pass", severity="info", summary="OK", score_impact=0, estimated_fix_minutes=0, confidence=1.0),
        ScanCheck(id=uuid.uuid4(), scan_id=scan_id, check_type="spf_record", name="SPF", title="SPF Active", status="pass", severity="info", summary="OK", score_impact=0, estimated_fix_minutes=0, confidence=1.0),
        ScanCheck(id=uuid.uuid4(), scan_id=scan_id, check_type="dmarc_record", name="DMARC", title="DMARC Active", status="pass", severity="info", summary="OK", score_impact=0, estimated_fix_minutes=0, confidence=1.0),
        ScanCheck(id=uuid.uuid4(), scan_id=scan_id, check_type="dkim_status", name="DKIM", title="DKIM Selector Note", status="unknown", severity="info", summary="Note", score_impact=0, estimated_fix_minutes=5, confidence=1.0),
        ScanCheck(id=uuid.uuid4(), scan_id=scan_id, check_type="referrer_policy", name="Referrer-Policy", title="Missing Referrer-Policy", status="warning", severity="low", summary="Missing", score_impact=-2, estimated_fix_minutes=2, confidence=1.0),
        ScanCheck(id=uuid.uuid4(), scan_id=scan_id, check_type="technology_detection", name="Tech", title="Tech Fingerprint", status="info", severity="info", summary="Info", score_impact=0, estimated_fix_minutes=0, confidence=1.0),
    ]

    snapshot = build_report_snapshot(scan, checks, plan="pro")
    assert snapshot.passed_count == 3
    assert snapshot.failed_count == 2  # Only http_redirect (-10) and referrer_policy (-2); not dkim_status or tech

    pdf_path = generate_pdf_report(scan, checks, plan="pro", output_directory=str(tmp_path))
    assert os.path.exists(pdf_path)

    with open(pdf_path, "rb") as f:
        raw = f.read()
    full_text = _decompress_pdf_streams(raw)
    assert "Transport & SSL/TLS" in full_text
    assert "DNS & Email Security" in full_text
    assert "HTTP Security Headers" in full_text
    assert "OPTIMAL (PASS)" in full_text  # DNS & Email Security: SPF PASS + DMARC PASS + DKIM UNKNOWN(0)
    assert "IMPROVEMENT NEEDED" in full_text  # Transport (http_redirect -10) & Headers (referrer_policy -2)
    assert "INFORMATIONAL" in full_text  # Technology & Server Exposure with info-only technology_detection


def test_execute_scan_job_persists_findings_report_and_version_metadata(tmp_path):
    """execute_scan_job persists Scan, ScanChecks, PDF Report, and non-sensitive scanner/scoring version metadata."""
    db_file = tmp_path / "scan_persistence.sqlite3"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    scan_id = uuid.uuid4()
    with SessionLocal() as db:
        db.add(Scan(id=scan_id, domain="persist-test.example", normalized_domain="persist-test.example", status="queued", scan_type="public"))
        db.commit()

    fake_result = ScanResult(
        domain="persist-test.example",
        normalized_domain="persist-test.example",
        target_ip="93.184.216.34",
        score=90,
        risk_level=RiskLevel.EXCELLENT,
        score_breakdown={"https_ssl": {"score": 30, "max_score": 30, "deductions": 0, "passed_checks": 2, "total_checks": 2}},
        findings=[
            Finding("https_availability", "HTTPS", CheckStatus.PASS, Severity.INFO, 0, "HTTPS Active", "OK", "w", "h", 0, "https://owasp.org"),
            Finding("http_redirect", "Redirect", CheckStatus.WARNING, Severity.MEDIUM, -10, "Missing Redirect", "Warn", "w", "h", 5, "https://owasp.org"),
        ],
        passed_checks_count=1,
        total_checks_count=2,
        scan_duration_ms=420,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
        availability_probe={"ssrf_rejected": False, "http_available": True, "https_available": True, "http_status": 200, "https_status": 200, "error_code": None},
        scanner_version=SCANNER_VERSION,
        scoring_version=SCORING_VERSION,
        scan_metadata={
            "scanner_version": SCANNER_VERSION,
            "scoring_version": SCORING_VERSION,
            "dns_resolution": {"mode": "system", "fallback_permitted": True, "fallback_used": False, "inconclusive_queries": 0},
        },
    )

    with patch("app.services.scan_service.run_security_scan", return_value=fake_result):
        with patch("app.core.config.settings.STORAGE_PATH", str(tmp_path / "reports")):
            with SessionLocal() as db:
                updated = execute_scan_job(scan_id, db)
                assert updated is not None
                assert updated.status == "completed"
                assert updated.score == 90
                assert updated.scan_metadata["scanner_version"] == SCANNER_VERSION
                assert updated.scan_metadata["scoring_version"] == SCORING_VERSION
                assert updated.scan_metadata["dns_resolution"]["mode"] == "system"
                assert "environment" in updated.scan_metadata
                checks = db.query(ScanCheck).filter(ScanCheck.scan_id == scan_id).all()
                assert len(checks) == 2
                report = db.query(Report).filter(Report.scan_id == scan_id).one()
                assert os.path.exists(report.pdf_path)
