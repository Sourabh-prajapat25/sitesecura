import { Scan, ScanCheck } from "@/types";

export function isActionableCheck(c: ScanCheck): boolean {
  const st = (c.status || "").toLowerCase();
  const sev = (c.severity || "").toLowerCase();
  const impact = c.score_impact ?? 0;
  if (st === "pass" || st === "not_applicable") return false;
  if ((st === "info" || st === "unknown") && impact >= 0) return false;
  return (
    st === "critical" ||
    st === "high" ||
    st === "warning" ||
    st === "fail" ||
    impact < 0 ||
    sev === "critical" ||
    sev === "high" ||
    sev === "medium" ||
    sev === "warning"
  );
}

/**
 * Derives a factual, human-readable executive security assessment summary from actual scan data.
 * Adheres strictly to non-negotiable rules: never claims 100% security or immunity.
 */
export function generateSecuritySummary(scan: Scan): string {
  const checks = scan.checks || [];
  const httpsCheck = checks.find((c) => c.check_type === "https_availability");
  const redirectCheck = checks.find((c) => c.check_type === "http_redirect");
  const sslCheck = checks.find(
    (c) =>
      c.check_type === "ssl_validity" ||
      c.check_type === "ssl_expiration" ||
      c.check_type === "ssl_verification" ||
      c.check_type === "ssl_connection"
  );
  const headerIssues = checks.filter(
    (c) =>
      (c.check_type === "hsts" ||
        c.check_type === "csp" ||
        c.check_type === "x_content_type_options" ||
        c.check_type === "referrer_policy" ||
        c.check_type.includes("header") ||
        c.check_type.includes("frame")) &&
      isActionableCheck(c)
  );
  const emailIssues = checks.filter(
    (c) =>
      (c.check_type === "spf_record" ||
        c.check_type === "dmarc_record" ||
        c.check_type.includes("dns")) &&
      isActionableCheck(c)
  );
  const emailInconclusive = checks.some(
    (c) =>
      (c.check_type === "spf_record" || c.check_type === "dmarc_record") &&
      (c.status || "").toLowerCase() === "unknown"
  );

  const parts: string[] = [];

  if (httpsCheck?.status === "pass" && sslCheck?.status === "pass") {
    if (redirectCheck && redirectCheck.status !== "pass") {
      parts.push(
        "Your website is reachable over HTTPS and has a valid SSL certificate, though automatic HTTP-to-HTTPS redirection is not enforced on port 80."
      );
    } else if (redirectCheck?.status === "pass") {
      parts.push(
        "Your website enforces HTTPS with automatic HTTP-to-HTTPS redirection and has a valid SSL certificate."
      );
    } else {
      parts.push("Your website is using HTTPS and has a valid SSL certificate.");
    }
  } else if (httpsCheck?.status === "pass") {
    if (sslCheck?.status === "unknown") {
      parts.push(
        "Your website is reachable over HTTPS, though SSL/TLS certificate verification was inconclusive during this scan."
      );
    } else {
      parts.push("Your website is reachable over HTTPS, but SSL certificate configurations require review.");
    }
  } else if (httpsCheck?.status === "unknown") {
    parts.push("HTTPS availability could not be verified conclusively during this scan.");
  } else {
    parts.push("HTTPS encryption is not active or reachable on this domain, leaving connections exposed.");
  }

  if (headerIssues.length > 0 && emailIssues.length > 0) {
    parts.push(
      "A few security configuration settings need attention, including HTTP security headers and email authentication records (SPF/DMARC)."
    );
  } else if (headerIssues.length > 0) {
    parts.push("Several defensive HTTP response headers (such as HSTS or CSP) are missing or need adjustment.");
  } else if (emailIssues.length > 0) {
    parts.push("Domain email protection records need attention to prevent unauthorized spoofing.");
  } else if (emailInconclusive) {
    parts.push("Email authentication DNS checks (SPF/DMARC) were inconclusive due to DNS resolution errors.");
  } else {
    parts.push("Core defensive configurations are in place. Maintaining regular monitoring ensures settings do not drift.");
  }

  return parts.join(" ");
}

export function evaluateOverviewStatus(
  checks: ScanCheck[],
  types: string[]
): { status: string; text: string; passed: boolean } {
  const matchChecks = checks.filter((c) => types.some((t) => c.check_type.includes(t)));
  if (matchChecks.length === 0) return { status: "valid", text: "Checked", passed: true };
  const hasFail = matchChecks.some((c) => c.status === "critical" || c.status === "high");
  const hasWarn = matchChecks.some(
    (c) => c.status === "warning" || (c.status as string) === "fail" || (c.score_impact ?? 0) < 0
  );
  const hasInconclusive = matchChecks.some(
    (c) => c.status === "unknown" && c.check_type !== "dkim_status"
  );
  if (hasFail) return { status: "failed", text: "Action Required", passed: false };
  if (hasWarn) return { status: "warning", text: "Needs Attention", passed: false };
  if (hasInconclusive) return { status: "unknown", text: "Inconclusive", passed: false };
  return { status: "passed", text: "Working Well", passed: true };
}

export function classifyChecklistGroup(checkType: string): "transport" | "headers" | "dns_email" | "cookies" | "hygiene" {
  const t = (checkType || "").toLowerCase();
  if (
    t.includes("https") ||
    t.includes("ssl") ||
    t.includes("tls") ||
    t.includes("http_redirect") ||
    t.includes("redirect")
  ) {
    return "transport";
  }
  if (
    t.includes("hsts") ||
    t.includes("csp") ||
    t.includes("frame") ||
    t.includes("content_type") ||
    t.includes("referrer") ||
    t.includes("header")
  ) {
    return "headers";
  }
  if (t.includes("spf") || t.includes("dmarc") || t.includes("dns") || t.includes("dkim")) {
    return "dns_email";
  }
  if (t.includes("cookie")) {
    return "cookies";
  }
  return "hygiene";
}
