"""
Scanly Scanner Engine - DNS & Email Security Check Module
Queries DNS records (A, AAAA, MX, TXT, NS, DNSKEY) and evaluates email security postures
(SPF, DMARC, DKIM info, DNSSEC) with bounded resolver failover and zero silent misattribution.
"""
from dataclasses import dataclass
import ipaddress
import os
import re
import time
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple
import dns.exception
import dns.resolver
from .models import Finding, CheckStatus, Severity
from .recommendations import get_recommendation
from .domain import normalize_domain


DEFAULT_PUBLIC_FALLBACK_NAMESERVERS: Tuple[str, ...] = ("1.1.1.1", "8.8.8.8")
_SPF_PREFIX_RE = re.compile(r"^v=spf1(?:\s|$)", re.IGNORECASE)
_DMARC_PREFIX_RE = re.compile(r"^v=dmarc1(?:\s*;|\s|$)", re.IGNORECASE)


@dataclass
class _DnsQueryOutcome:
    status: str  # "ok", "nxdomain", "no_answer", "timeout", "servfail", "transport_error"
    answers: Any = None
    resolver_source: str = "system"
    error_reason: Optional[str] = None


def _parse_bool_env(raw: Optional[str], default: bool) -> bool:
    if raw is None or raw == "":
        return default
    norm = raw.strip().lower()
    if norm in ("1", "true", "yes", "on"):
        return True
    if norm in ("0", "false", "no", "off"):
        return False
    return default


def _parse_ip_nameservers(raw: Optional[Sequence[str] | str]) -> List[str]:
    if not raw:
        return []
    items = raw.split(",") if isinstance(raw, str) else list(raw)
    cleaned: List[str] = []
    seen = set()
    for item in items:
        candidate = str(item).strip()
        if not candidate:
            continue
        try:
            ipaddress.ip_address(candidate)
        except ValueError:
            continue
        if candidate not in seen:
            seen.add(candidate)
            cleaned.append(candidate)
    return cleaned


def _extract_txt_value(rdata: Any) -> str:
    strings = getattr(rdata, "strings", None)
    if strings is not None:
        return "".join(
            s.decode("utf-8", errors="ignore") if isinstance(s, (bytes, bytearray)) else str(s)
            for s in strings
        )
    txt = rdata.to_text() if hasattr(rdata, "to_text") else str(rdata)
    if len(txt) >= 2 and txt.startswith('"') and txt.endswith('"'):
        return txt[1:-1]
    return txt


class _SafeDnsQuerySession:
    """
    Per-scan bounded DNS query session:
    - Respects explicit/configured or OS system resolvers first (preserves private/split-horizon DNS).
    - Permits optional public DNS fallback only when primary resolvers suffer transport/timeout/SERVFAIL.
    - Remembers unhealthy and healthy resolvers across queries within the scan to prevent
      repeated multi-second stalls on dead interfaces while supporting failover recovery.
    """

    def __init__(
        self,
        *,
        timeout_seconds: float = 2.0,
        nameservers: Optional[Sequence[str]] = None,
        allow_public_fallback: Optional[bool] = None,
        fallback_nameservers: Optional[Sequence[str]] = None,
        per_server_timeout: Optional[float] = None,
        resolver_factory: Optional[Callable[[], Any]] = None,
    ) -> None:
        self.timeout_seconds = max(0.2, float(timeout_seconds))
        self.resolver_factory = resolver_factory

        env_per_server = os.getenv("SCANNER_DNS_PER_SERVER_TIMEOUT")
        raw_per_srv = per_server_timeout if per_server_timeout is not None else (
            float(env_per_server) if env_per_server else 0.7
        )
        self.per_server_timeout = min(max(float(raw_per_srv), 0.1), self.timeout_seconds, 1.0)

        env_fallback_allowed = os.getenv("SCANNER_DNS_ALLOW_PUBLIC_FALLBACK")
        self.fallback_permitted = (
            _parse_bool_env(env_fallback_allowed, True)
            if allow_public_fallback is None
            else bool(allow_public_fallback)
        )

        # Resolve primary server pool: explicit arg -> configured env -> OS system resolver
        configured_raw = nameservers if nameservers is not None else (
            os.getenv("SCANNER_DNS_NAMESERVERS") or os.getenv("DNS_RESOLVER_NAMESERVERS")
        )
        configured_list = _parse_ip_nameservers(configured_raw)

        if configured_list:
            self.primary_servers = configured_list
            self.primary_source = "configured"
        else:
            self.primary_source = "system"
            try:
                sys_probe = resolver_factory() if resolver_factory else dns.resolver.Resolver(configure=True)
                self.primary_servers = _parse_ip_nameservers(getattr(sys_probe, "nameservers", []) or [])
            except Exception:
                self.primary_servers = []

        if self.fallback_permitted:
            raw_fb = fallback_nameservers if fallback_nameservers is not None else (
                os.getenv("SCANNER_DNS_FALLBACK_NAMESERVERS") or DEFAULT_PUBLIC_FALLBACK_NAMESERVERS
            )
            fb_parsed = _parse_ip_nameservers(raw_fb) or list(DEFAULT_PUBLIC_FALLBACK_NAMESERVERS)
            self.fallback_servers = [ns for ns in fb_parsed if ns not in self.primary_servers]
        else:
            self.fallback_servers = []

        self.active_server: Optional[Tuple[str, str]] = None
        self.unhealthy_servers: set[str] = set()
        self.last_healthy_source: Optional[str] = None
        self.fallback_used: bool = False
        self.inconclusive_queries: int = 0

    def _build_single_server_resolver(self, nameserver: str, step_timeout: float) -> Any:
        res = self.resolver_factory() if self.resolver_factory else dns.resolver.Resolver(configure=False)
        res.nameservers = [nameserver]
        res.timeout = step_timeout
        res.lifetime = step_timeout
        return res

    def _query_single_server(self, nameserver: str, source: str, qname: str, rdtype: str, step_timeout: float) -> _DnsQueryOutcome:
        try:
            res = self._build_single_server_resolver(nameserver, step_timeout)
            answers = res.resolve(qname, rdtype)
            self.active_server = (nameserver, source)
            self.last_healthy_source = source
            if source == "public_fallback":
                self.fallback_used = True
            return _DnsQueryOutcome(status="ok", answers=answers, resolver_source=source)
        except dns.resolver.NXDOMAIN:
            self.active_server = (nameserver, source)
            self.last_healthy_source = source
            if source == "public_fallback":
                self.fallback_used = True
            return _DnsQueryOutcome(status="nxdomain", resolver_source=source, error_reason="NXDOMAIN")
        except dns.resolver.NoAnswer:
            self.active_server = (nameserver, source)
            self.last_healthy_source = source
            if source == "public_fallback":
                self.fallback_used = True
            return _DnsQueryOutcome(status="no_answer", resolver_source=source, error_reason="NoAnswer")
        except (dns.resolver.LifetimeTimeout, dns.exception.Timeout):
            return _DnsQueryOutcome(status="timeout", resolver_source=source, error_reason="DNS query timed out")
        except dns.resolver.NoNameservers as exc:
            msg = str(exc).lower()
            if "servfail" in msg:
                return _DnsQueryOutcome(status="servfail", resolver_source=source, error_reason="Upstream SERVFAIL")
            return _DnsQueryOutcome(status="transport_error", resolver_source=source, error_reason="NoNameservers")
        except (OSError, dns.exception.DNSException) as exc:
            return _DnsQueryOutcome(
                status="transport_error",
                resolver_source=source,
                error_reason=type(exc).__name__,
            )
        except Exception as exc:
            return _DnsQueryOutcome(
                status="transport_error",
                resolver_source=source,
                error_reason=type(exc).__name__,
            )

    def resolve(self, qname: str, rdtype: str) -> _DnsQueryOutcome:
        query_deadline = time.monotonic() + max(self.timeout_seconds, 1.5)
        last_failure: Optional[_DnsQueryOutcome] = None

        # 1. Reuse known healthy resolver first if available
        if self.active_server is not None:
            active_ns, active_source = self.active_server
            remaining = query_deadline - time.monotonic()
            if remaining > 0.05:
                step_timeout = min(max(self.per_server_timeout, 0.5), remaining, 1.5)
                outcome = self._query_single_server(active_ns, active_source, qname, rdtype, step_timeout)
                if outcome.status in ("ok", "nxdomain", "no_answer"):
                    return outcome
                last_failure = outcome
                self.unhealthy_servers.add(active_ns)
                self.active_server = None

        # 2. Build ordered candidate failover pool excluding servers already known unhealthy
        primaries = [(ns, self.primary_source) for ns in self.primary_servers if ns not in self.unhealthy_servers]
        fallbacks = [(ns, "public_fallback") for ns in self.fallback_servers if ns not in self.unhealthy_servers]

        # If every candidate was marked unhealthy on earlier queries, permit one fresh cycle over configured/fallback
        if not primaries and not fallbacks:
            self.unhealthy_servers.clear()
            primaries = [(ns, self.primary_source) for ns in self.primary_servers]
            fallbacks = [(ns, "public_fallback") for ns in self.fallback_servers]

        if not primaries and not fallbacks:
            self.inconclusive_queries += 1
            return _DnsQueryOutcome(
                status="transport_error",
                resolver_source="unavailable",
                error_reason="No DNS resolvers available",
            )

        # Reserve time for permitted fallback so dead system resolvers do not exhaust query budget
        primary_deadline = query_deadline
        if primaries and fallbacks:
            reserve = min(max(0.5, self.per_server_timeout), max(0.5, self.timeout_seconds * 0.45))
            primary_deadline = max(time.monotonic() + 0.15, query_deadline - reserve)

        for ns, source in primaries:
            rem_primary = primary_deadline - time.monotonic()
            if rem_primary <= 0.05:
                break
            untried_count = max(1, sum(1 for p_ns, _ in primaries if p_ns not in self.unhealthy_servers))
            fair_slice = rem_primary / untried_count if fallbacks and untried_count > 1 else rem_primary
            step_timeout = min(self.per_server_timeout, max(0.25, fair_slice), rem_primary)
            outcome = self._query_single_server(ns, source, qname, rdtype, step_timeout)
            if outcome.status in ("ok", "nxdomain", "no_answer"):
                return outcome
            last_failure = outcome
            self.unhealthy_servers.add(ns)

        for ns, source in fallbacks:
            rem_total = query_deadline - time.monotonic()
            if rem_total <= 0.05:
                break
            step_timeout = min(max(self.per_server_timeout, 0.5), rem_total)
            outcome = self._query_single_server(ns, source, qname, rdtype, step_timeout)
            if outcome.status in ("ok", "nxdomain", "no_answer"):
                return outcome
            last_failure = outcome
            self.unhealthy_servers.add(ns)

        self.inconclusive_queries += 1
        return last_failure or _DnsQueryOutcome(
            status="timeout",
            resolver_source=self.primary_source,
            error_reason="All DNS resolvers failed or timed out",
        )

    def get_sanitized_metadata(self) -> Dict[str, Any]:
        mode = self.last_healthy_source or (
            self.primary_source if self.primary_servers else ("public_fallback" if self.fallback_servers else "unavailable")
        )
        return {
            "mode": mode,
            "fallback_permitted": self.fallback_permitted,
            "fallback_used": self.fallback_used,
            "inconclusive_queries": self.inconclusive_queries,
        }


def check_dns_email_security(
    domain: str,
    timeout_seconds: float = 2.0,
    *,
    nameservers: Optional[Sequence[str]] = None,
    allow_public_fallback: Optional[bool] = None,
    fallback_nameservers: Optional[Sequence[str]] = None,
    per_server_timeout: Optional[float] = None,
    resolver_factory: Optional[Callable[[], Any]] = None,
    dns_metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Executes DNS lookups for domain:
    - A and AAAA records
    - MX (Mail Exchanger) records
    - TXT records (SPF verification, including multiple-SPF detection)
    - NS records
    - DMARC (_dmarc.<domain>) policy verification
    - DNSSEC existence
    - DKIM informational guidance (marked UNKNOWN without selector)
    """
    findings: List[Finding] = []
    norm_domain = normalize_domain(domain)

    dns_data: Dict[str, Any] = {
        "a_records": [],
        "aaaa_records": [],
        "mx_records": [],
        "txt_records": [],
        "ns_records": [],
        "spf_record": None,
        "spf_records": [],
        "spf_multiple_records": False,
        "dmarc_record": None,
        "dmarc_records": [],
        "dmarc_policy": None,
        "dnssec_enabled": False,
    }

    session = _SafeDnsQuerySession(
        timeout_seconds=timeout_seconds,
        nameservers=nameservers,
        allow_public_fallback=allow_public_fallback,
        fallback_nameservers=fallback_nameservers,
        per_server_timeout=per_server_timeout,
        resolver_factory=resolver_factory,
    )

    # 1. Query A Records
    a_res = session.resolve(norm_domain, "A")
    if a_res.status == "ok" and a_res.answers:
        dns_data["a_records"] = [r.to_text() for r in a_res.answers]

    # 2. Query AAAA Records
    aaaa_res = session.resolve(norm_domain, "AAAA")
    if aaaa_res.status == "ok" and aaaa_res.answers:
        dns_data["aaaa_records"] = [r.to_text() for r in aaaa_res.answers]

    # 3. Query NS Records
    ns_res = session.resolve(norm_domain, "NS")
    if ns_res.status == "ok" and ns_res.answers:
        dns_data["ns_records"] = [r.to_text().rstrip(".") for r in ns_res.answers]

    # 4. Query MX Records
    mx_res = session.resolve(norm_domain, "MX")
    if mx_res.status == "ok" and mx_res.answers:
        dns_data["mx_records"] = [r.exchange.to_text().rstrip(".") for r in mx_res.answers]

    # 5. Query TXT Records & Detect SPF
    txt_res = session.resolve(norm_domain, "TXT")
    if txt_res.status == "ok" and txt_res.answers is not None:
        for r in txt_res.answers:
            txt_val = _extract_txt_value(r)
            dns_data["txt_records"].append(txt_val)
            if _SPF_PREFIX_RE.match(txt_val.strip()):
                dns_data["spf_records"].append(txt_val.strip())
        if dns_data["spf_records"]:
            dns_data["spf_record"] = dns_data["spf_records"][0]
            if len(dns_data["spf_records"]) > 1:
                dns_data["spf_multiple_records"] = True

    # Evaluate SPF (never misclassify timeout/SERVFAIL/transport failure as missing!)
    if txt_res.status in ("timeout", "servfail", "transport_error"):
        rec = get_recommendation("dns_inconclusive")
        reason_label = txt_res.error_reason or txt_res.status
        findings.append(
            Finding(
                check_type="spf_record",
                name="SPF Lookup Inconclusive",
                status=CheckStatus.UNKNOWN,
                severity=Severity.INFO,
                score_impact=0,
                title="SPF Lookup Inconclusive",
                summary=f"Could not verify SPF TXT records for {norm_domain} because DNS resolution did not complete ({reason_label}).",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=0,
                documentation_url=rec["documentation_url"],
                evidence=f"DNS TXT lookup for {norm_domain} was inconclusive ({reason_label}).",
            )
        )
    elif len(dns_data["spf_records"]) > 1:
        rec = get_recommendation("spf_multiple")
        findings.append(
            Finding(
                check_type="spf_record",
                name="Multiple SPF Records Detected",
                status=CheckStatus.WARNING,
                severity=Severity.MEDIUM,
                score_impact=-7,
                title=rec["title"],
                summary=f"Published {len(dns_data['spf_records'])} separate v=spf1 TXT records. RFC 7208 prohibits multiple SPF records and causes validation PermError.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=rec["estimated_fix_minutes"],
                documentation_url=rec["documentation_url"],
                evidence=" | ".join(dns_data["spf_records"])[:500],
            )
        )
    elif dns_data["spf_record"]:
        rec = get_recommendation("spf_present")
        findings.append(
            Finding(
                check_type="spf_record",
                name="SPF Record Configured",
                status=CheckStatus.PASS,
                severity=Severity.INFO,
                score_impact=0,
                title="Sender Policy Framework (SPF) Configured",
                summary="A valid SPF record is published in DNS.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=0,
                documentation_url=rec["documentation_url"],
                evidence=dns_data["spf_record"],
            )
        )
    else:
        rec = get_recommendation("spf_missing")
        absence_evidence = (
            f"DNS returned {txt_res.error_reason} for TXT query on {norm_domain}."
            if txt_res.status in ("nxdomain", "no_answer") and txt_res.error_reason
            else "No 'v=spf1' record found in DNS TXT responses."
        )
        findings.append(
            Finding(
                check_type="spf_record",
                name="Missing SPF Record",
                status=CheckStatus.WARNING,
                severity=Severity.MEDIUM,
                score_impact=-7,
                title=rec["title"],
                summary="No SPF record (v=spf1) was detected for this domain.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=rec["estimated_fix_minutes"],
                documentation_url=rec["documentation_url"],
                evidence=absence_evidence,
            )
        )

    # 6. Query DMARC Policy (_dmarc.<domain>)
    dmarc_domain = f"_dmarc.{norm_domain}"
    dmarc_res = session.resolve(dmarc_domain, "TXT")
    if dmarc_res.status == "ok" and dmarc_res.answers is not None:
        for r in dmarc_res.answers:
            dmarc_txt = _extract_txt_value(r).strip()
            if _DMARC_PREFIX_RE.match(dmarc_txt):
                dns_data["dmarc_records"].append(dmarc_txt)
        if len(dns_data["dmarc_records"]) == 1:
            dns_data["dmarc_record"] = dns_data["dmarc_records"][0]
            for part in dns_data["dmarc_record"].split(";"):
                part_clean = part.strip()
                if "=" in part_clean:
                    key, val = part_clean.split("=", 1)
                    if key.strip().lower() == "p":
                        dns_data["dmarc_policy"] = val.strip().lower()
                        break

    # Evaluate DMARC (never misclassify timeout/SERVFAIL/transport failure as missing!)
    if dmarc_res.status in ("timeout", "servfail", "transport_error"):
        rec = get_recommendation("dns_inconclusive")
        reason_label = dmarc_res.error_reason or dmarc_res.status
        findings.append(
            Finding(
                check_type="dmarc_record",
                name="DMARC Lookup Inconclusive",
                status=CheckStatus.UNKNOWN,
                severity=Severity.INFO,
                score_impact=0,
                title="DMARC Lookup Inconclusive",
                summary=f"Could not verify DMARC policy at {dmarc_domain} because DNS resolution did not complete ({reason_label}).",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=0,
                documentation_url=rec["documentation_url"],
                evidence=f"DNS TXT lookup for {dmarc_domain} was inconclusive ({reason_label}).",
            )
        )
    elif len(dns_data["dmarc_records"]) > 1:
        rec = get_recommendation("dmarc_missing")
        findings.append(
            Finding(
                check_type="dmarc_record",
                name="Multiple DMARC Records Detected",
                status=CheckStatus.WARNING,
                severity=Severity.MEDIUM,
                score_impact=-8,
                title="Multiple DMARC Policies Published (RFC 7489 Conflict)",
                summary=f"Found {len(dns_data['dmarc_records'])} v=DMARC1 TXT records at {dmarc_domain}. Per RFC 7489, multiple DMARC records invalidate policy enforcement.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix="Ensure only one 'v=DMARC1; ...' TXT record exists at _dmarc.yourdomain.com.",
                estimated_fix_minutes=rec["estimated_fix_minutes"],
                documentation_url=rec["documentation_url"],
                evidence=" | ".join(dns_data["dmarc_records"])[:500],
            )
        )
    elif dns_data["dmarc_record"]:
        policy = dns_data.get("dmarc_policy") or "configured"
        rec = get_recommendation("dmarc_present")
        findings.append(
            Finding(
                check_type="dmarc_record",
                name="DMARC Policy Configured",
                status=CheckStatus.PASS,
                severity=Severity.INFO,
                score_impact=0,
                title=f"DMARC Policy Active (p={policy})",
                summary=f"DMARC is published with policy p={policy}.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=0,
                documentation_url=rec["documentation_url"],
                evidence=dns_data["dmarc_record"],
            )
        )
    else:
        rec = get_recommendation("dmarc_missing")
        dmarc_absence = (
            f"DNS returned {dmarc_res.error_reason} for TXT query at {dmarc_domain}."
            if dmarc_res.status in ("nxdomain", "no_answer") and dmarc_res.error_reason
            else f"No TXT record found at {dmarc_domain}"
        )
        findings.append(
            Finding(
                check_type="dmarc_record",
                name="Missing DMARC Policy",
                status=CheckStatus.WARNING,
                severity=Severity.MEDIUM,
                score_impact=-8,
                title=rec["title"],
                summary=f"No DMARC record found at {dmarc_domain}.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=rec["estimated_fix_minutes"],
                documentation_url=rec["documentation_url"],
                evidence=dmarc_absence,
            )
        )

    # 7. Check DKIM (Responsible note: selector cannot be guessed reliably)
    rec = get_recommendation("dkim_info")
    findings.append(
        Finding(
            check_type="dkim_status",
            name="DKIM Email Authentication",
            status=CheckStatus.UNKNOWN,
            severity=Severity.INFO,
            score_impact=0,
            title="DKIM Selector Requires Specific Domain Key",
            summary="DKIM discovery requires knowing your email provider's specific selector (e.g. google._domainkey).",
            why_it_matters=rec["why_it_matters"],
            how_to_fix=rec["how_to_fix"],
            estimated_fix_minutes=rec["estimated_fix_minutes"],
            documentation_url=rec["documentation_url"],
            evidence="Passive scans cannot guess private provider selectors without false positives.",
        )
    )

    # 8. Check DNSSEC
    dnskey_res = session.resolve(norm_domain, "DNSKEY")
    if dnskey_res.status == "ok" and dnskey_res.answers:
        dns_data["dnssec_enabled"] = True
        rec = get_recommendation("dnssec_present")
        findings.append(
            Finding(
                check_type="dnssec",
                name="DNSSEC Validation",
                status=CheckStatus.PASS,
                severity=Severity.INFO,
                score_impact=0,
                title="DNSSEC is Enabled",
                summary="Cryptographic DNSSEC keys are active for domain.",
                why_it_matters=rec["why_it_matters"],
                how_to_fix=rec["how_to_fix"],
                estimated_fix_minutes=0,
                documentation_url=rec["documentation_url"],
                evidence="DNSKEY records detected in zone.",
            )
        )
    else:
        dns_data["dnssec_enabled"] = False

    if dns_metadata is not None:
        dns_metadata.update(session.get_sanitized_metadata())

    return {"dns_data": dns_data, "findings": findings}
