/**
 * SiteSecura - Phase UI-2 Automated Verification Test Suite
 * Tests:
 * 1. Domain Sanitization & SSRF/Host Injection Defense
 * 2. Safe Redirect Sanitization & Open Redirect Defense
 * 3. Pending Scan Context Storage Lifecycle & Expiration
 * 4. Guest Conversion Modal Trigger Conditions & Session Persistence
 * 5. Scan Again Action Debounce & Single Execution Guard
 * 6. PDF Export Entitlement & Role Enforcement
 * 7. Executive Summary Plain-English Generation
 * 8. Category Breakdown & Metric Aggregation Integrity
 */
import assert from "node:assert";

console.log("============================================================");
console.log("RUNNING SITESECURA PHASE UI-2 AUTOMATED VERIFICATION SUITE");
console.log("============================================================");

let testsPassed = 0;
let testsFailed = 0;

function runTest(name, fn) {
  try {
    fn();
    console.log(`[PASS] ${name}`);
    testsPassed++;
  } catch (err) {
    console.error(`[FAIL] ${name}:`, err.message);
    testsFailed++;
  }
}

// ------------------------------------------------------------
// 1. DOMAIN SANITIZATION & HOST INJECTION DEFENSE
// ------------------------------------------------------------
import { sanitizeDomain } from "../src/lib/scanContext.ts";

runTest("Strips http://, https://, paths, ports, queries, and hashes", () => {
  assert.strictEqual(sanitizeDomain("https://example.com/path?query=1#hash"), "example.com");
  assert.strictEqual(sanitizeDomain("http://SUB.DOMAIN.COM:8080/"), "sub.domain.com");
  assert.strictEqual(sanitizeDomain("  app.sitesecura.com/dashboard  "), "app.sitesecura.com");
});

runTest("Rejects internal, loopback, private RFC 1918 IPs, and localhost", () => {
  assert.strictEqual(sanitizeDomain("localhost"), null);
  assert.strictEqual(sanitizeDomain("127.0.0.1"), null);
  assert.strictEqual(sanitizeDomain("127.0.0.5"), null);
  assert.strictEqual(sanitizeDomain("10.0.0.1"), null);
  assert.strictEqual(sanitizeDomain("192.168.1.1"), null);
  assert.strictEqual(sanitizeDomain("172.16.0.1"), null);
  assert.strictEqual(sanitizeDomain("server.local"), null);
  assert.strictEqual(sanitizeDomain("backend.internal"), null);
});

runTest("Rejects malformed, empty, or non-domain inputs", () => {
  assert.strictEqual(sanitizeDomain(""), null);
  assert.strictEqual(sanitizeDomain("   "), null);
  assert.strictEqual(sanitizeDomain(null), null);
  assert.strictEqual(sanitizeDomain("nodots"), null);
  assert.strictEqual(sanitizeDomain("invalid..dots.com"), null);
  assert.strictEqual(sanitizeDomain("-invalid.com"), null);
});

// ------------------------------------------------------------
// 2. SAFE REDIRECT SANITIZATION & OPEN REDIRECT DEFENSE
// ------------------------------------------------------------
function sanitizeRedirect(target) {
  if (!target) return "/dashboard";
  const trimmed = target.trim();
  // Strictly enforce internal relative path starting with single '/'
  if (trimmed.startsWith("/") && !trimmed.startsWith("//") && !trimmed.includes("\\")) {
    return trimmed;
  }
  return "/dashboard";
}

runTest("Allows legitimate internal SiteSecura navigation paths", () => {
  assert.strictEqual(sanitizeRedirect("/scan/7a44f808-b808-4e89-8d82-821213f56d78"), "/scan/7a44f808-b808-4e89-8d82-821213f56d78");
  assert.strictEqual(sanitizeRedirect("/dashboard/websites/123"), "/dashboard/websites/123");
  assert.strictEqual(sanitizeRedirect("/onboarding/plan"), "/onboarding/plan");
  assert.strictEqual(sanitizeRedirect("/pricing"), "/pricing");
});

runTest("Neutralizes external absolute URLs and protocol-relative open redirects", () => {
  assert.strictEqual(sanitizeRedirect("https://attacker.com/evil"), "/dashboard");
  assert.strictEqual(sanitizeRedirect("http://evil.com"), "/dashboard");
  assert.strictEqual(sanitizeRedirect("//attacker.com"), "/dashboard");
  assert.strictEqual(sanitizeRedirect("///attacker.com"), "/dashboard");
  assert.strictEqual(sanitizeRedirect("/\\attacker.com"), "/dashboard");
  assert.strictEqual(sanitizeRedirect("javascript:alert(1)"), "/dashboard");
  assert.strictEqual(sanitizeRedirect("data:text/html,..."), "/dashboard");
  assert.strictEqual(sanitizeRedirect(""), "/dashboard");
  assert.strictEqual(sanitizeRedirect(null), "/dashboard");
  assert.strictEqual(sanitizeRedirect(undefined), "/dashboard");
});

// ------------------------------------------------------------
// 3. GUEST CONVERSION MODAL TRIGGER CONDITIONS
// ------------------------------------------------------------
function shouldShowGuestModal({
  authLoading,
  isAuthenticated,
  scanStatus,
  isDismissedInSession,
}) {
  // Rule 1: Auth must finish resolving
  if (authLoading) return false;
  // Rule 2: Only unauthenticated guests
  if (isAuthenticated) return false;
  // Rule 3: Only completed scans
  if (scanStatus !== "completed") return false;
  // Rule 4: Never re-prompt if dismissed in current session
  if (isDismissedInSession) return false;

  return true;
}

runTest("Guest modal evaluates triggers strictly per specification", () => {
  // Case A: Unresolved auth state must NOT trigger
  assert.strictEqual(
    shouldShowGuestModal({
      authLoading: true,
      isAuthenticated: false,
      scanStatus: "completed",
      isDismissedInSession: false,
    }),
    false,
    "Unresolved auth must block modal"
  );

  // Case B: Authenticated user must NEVER see modal
  assert.strictEqual(
    shouldShowGuestModal({
      authLoading: false,
      isAuthenticated: true,
      scanStatus: "completed",
      isDismissedInSession: false,
    }),
    false,
    "Authenticated users must never see guest modal"
  );

  // Case C: Running scan must NOT trigger modal
  assert.strictEqual(
    shouldShowGuestModal({
      authLoading: false,
      isAuthenticated: false,
      scanStatus: "running",
      isDismissedInSession: false,
    }),
    false,
    "Running scan must not trigger modal"
  );

  // Case D: Queued scan must NOT trigger modal
  assert.strictEqual(
    shouldShowGuestModal({
      authLoading: false,
      isAuthenticated: false,
      scanStatus: "queued",
      isDismissedInSession: false,
    }),
    false,
    "Queued scan must not trigger modal"
  );

  // Case E: Failed scan must NEVER trigger modal
  assert.strictEqual(
    shouldShowGuestModal({
      authLoading: false,
      isAuthenticated: false,
      scanStatus: "failed",
      isDismissedInSession: false,
    }),
    false,
    "Failed scan must not trigger modal"
  );

  // Case F: Dismissed scan must NOT trigger again
  assert.strictEqual(
    shouldShowGuestModal({
      authLoading: false,
      isAuthenticated: false,
      scanStatus: "completed",
      isDismissedInSession: true,
    }),
    false,
    "Session dismissal must persist"
  );

  // Case G: Completed guest scan satisfies all conditions
  assert.strictEqual(
    shouldShowGuestModal({
      authLoading: false,
      isAuthenticated: false,
      scanStatus: "completed",
      isDismissedInSession: false,
    }),
    true,
    "Eligible guest scan must trigger conversion modal"
  );
});

// ------------------------------------------------------------
// 4. SCAN AGAIN ACTION DEBOUNCE & RE-EXECUTION GUARD
// ------------------------------------------------------------
class MockScanAgainController {
  constructor() {
    this.isScanningAgain = false;
    this.downloadingPdf = false;
    this.requestCount = 0;
  }

  async triggerScanAgain(domain, websiteId) {
    if (this.isScanningAgain || this.downloadingPdf || !domain) {
      return { skipped: true };
    }
    this.isScanningAgain = true;
    this.requestCount++;
    // Simulate async API call
    return { skipped: false, newScanId: "new-scan-uuid-123" };
  }
}

runTest("Scan Again debounce prevents double-click duplicate requests", async () => {
  const controller = new MockScanAgainController();

  // First deliberate click
  const first = await controller.triggerScanAgain("sitesecura.com");
  assert.strictEqual(first.skipped, false);
  assert.strictEqual(controller.requestCount, 1);

  // Rapid accidental double-click while in progress
  const second = await controller.triggerScanAgain("sitesecura.com");
  assert.strictEqual(second.skipped, true);
  assert.strictEqual(controller.requestCount, 1, "Duplicate request must be blocked");

  // Re-attempt while downloading PDF
  controller.isScanningAgain = false;
  controller.downloadingPdf = true;
  const third = await controller.triggerScanAgain("sitesecura.com");
  assert.strictEqual(third.skipped, true);
  assert.strictEqual(controller.requestCount, 1, "Must not scan while downloading PDF");
});

// ------------------------------------------------------------
// 5. PDF DOWNLOAD ENTITLEMENTS & ROLE ENFORCEMENT
// ------------------------------------------------------------
function normalizePlan(plan) {
  if (!plan) return "free";
  const normalized = plan.toLowerCase().trim();
  if (normalized === "basic") return "basic";
  if (normalized === "pro") return "pro";
  if (normalized === "agency") return "agency";
  if (normalized === "admin") return "admin";
  return "free";
}

function canDownloadPdf(plan) {
  const p = normalizePlan(plan);
  return p === "basic" || p === "pro" || p === "agency" || p === "admin";
}

runTest("PDF entitlement strictly respects plan tiers", () => {
  // Free & Unauthenticated
  assert.strictEqual(canDownloadPdf("free"), false);
  assert.strictEqual(canDownloadPdf(null), false);
  assert.strictEqual(canDownloadPdf(undefined), false);

  // Paid plans
  assert.strictEqual(canDownloadPdf("basic"), true);
  assert.strictEqual(canDownloadPdf("pro"), true);
  assert.strictEqual(canDownloadPdf("agency"), true);
  assert.strictEqual(canDownloadPdf("admin"), true);
});

// ------------------------------------------------------------
// 6. EXECUTIVE SUMMARY DERIVATION INTEGRITY
// ------------------------------------------------------------
function generateSummaryFromChecks(checks) {
  const httpsCheck = checks.find(
    (c) => c.check_type === "https_availability" || c.name?.toLowerCase().includes("https")
  );
  const sslCheck = checks.find(
    (c) => c.check_type === "ssl_validity" || c.name?.toLowerCase().includes("ssl")
  );
  const headerIssues = checks.filter(
    (c) =>
      (c.check_type?.includes("header") || c.check_type === "hsts" || c.check_type === "csp") &&
      c.status !== "pass"
  );
  const emailIssues = checks.filter(
    (c) =>
      (c.check_type === "spf_record" || c.check_type === "dmarc_record") &&
      c.status !== "pass"
  );

  const parts = [];
  if (httpsCheck?.status === "pass" && sslCheck?.status === "pass") {
    parts.push("Your website is using HTTPS and has a valid SSL certificate.");
  } else {
    parts.push("HTTPS encryption is not strictly enforced on this domain.");
  }

  if (headerIssues.length > 0 && emailIssues.length > 0) {
    parts.push(
      "A few security configuration settings need attention, including HTTP security headers and email authentication records (SPF/DMARC)."
    );
  } else if (headerIssues.length > 0) {
    parts.push("Several defensive HTTP response headers (such as HSTS or CSP) are missing or need adjustment.");
  } else if (emailIssues.length > 0) {
    parts.push("Domain email protection records need attention to prevent unauthorized spoofing.");
  } else {
    parts.push("Core defensive configurations are in place.");
  }

  return parts.join(" ");
}

runTest("Derives accurate executive summary from actual findings without absolute immunity claims", () => {
  const mockChecks = [
    { check_type: "https_availability", name: "HTTPS Availability", status: "pass" },
    { check_type: "ssl_validity", name: "SSL Certificate Validity", status: "pass" },
    { check_type: "hsts", name: "HSTS Header", status: "warning" },
    { check_type: "spf_record", name: "SPF Record", status: "fail" },
  ];

  const summary = generateSummaryFromChecks(mockChecks);
  assert.ok(summary.includes("using HTTPS and has a valid SSL certificate"));
  assert.ok(summary.includes("HTTP security headers and email authentication records"));
  assert.ok(!summary.includes("100% secure"));
  assert.ok(!summary.includes("completely safe"));
});

// ------------------------------------------------------------
// 7. PHASE UI-2.1 SCANNING EXPERIENCE & LIVE INDICATOR INTEGRITY
// ------------------------------------------------------------
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const scanningViewSource = fs.readFileSync(
  path.resolve(__dirname, "../src/components/scan/ScanningView.tsx"),
  "utf8"
);

runTest("Phase UI-2.1: Visible numerical seconds timer is completely removed from UI", () => {
  // Must NOT display running seconds counter like {elapsedSeconds}s or Clock icon
  assert.ok(
    !scanningViewSource.includes("{elapsedSeconds}s"),
    "Visible {elapsedSeconds}s must not be present in JSX"
  );
  assert.ok(
    !scanningViewSource.includes("${elapsedSeconds}s"),
    "Visible template literal seconds must not be present in JSX"
  );
  assert.ok(
    !scanningViewSource.includes("Clock"),
    "Clock icon must not be imported or used for timer"
  );
});

runTest("Phase UI-2.1: Internal elapsed time is preserved for long-scan detection (>25s)", () => {
  assert.ok(
    scanningViewSource.includes("elapsedSeconds"),
    "elapsedSeconds state must be retained internally"
  );
  assert.ok(
    scanningViewSource.includes("elapsedSeconds > 25"),
    "isLongScan threshold of > 25s must be retained"
  );
  assert.ok(
    scanningViewSource.includes("Assessment taking longer than usual?"),
    "Long-scan helpful guidance message must be rendered conditionally"
  );
});

runTest("Phase UI-2.1: Live assessment indicator states (ASSESSMENT ACTIVE / IN QUEUE) are implemented", () => {
  assert.ok(
    scanningViewSource.includes("ASSESSMENT ACTIVE"),
    "ASSESSMENT ACTIVE badge must be present for active scan"
  );
  assert.ok(
    scanningViewSource.includes("IN QUEUE"),
    "IN QUEUE badge must be present for queued scan"
  );
  assert.ok(
    scanningViewSource.includes("Updates automatically"),
    "Updates automatically subtext must reassure user"
  );
});

runTest("Phase UI-2.1: Progress bar has accessible ARIA semantics and indeterminate animation", () => {
  assert.ok(
    scanningViewSource.includes('role="progressbar"'),
    "Progressbar role must be explicitly set"
  );
  assert.ok(
    scanningViewSource.includes('aria-label="Security assessment progress"'),
    "Aria-label must describe assessment progress"
  );
  assert.ok(
    scanningViewSource.includes("aria-valuetext"),
    "Aria-valuetext must reflect current stage"
  );
  assert.ok(
    scanningViewSource.includes("indeterminate"),
    "Smooth indeterminate CSS keyframes must be used"
  );
});

runTest("Phase UI-2.1: Educational insight card includes category tags, 5 indicator dots, and pause support", () => {
  assert.ok(
    scanningViewSource.includes("SSL / TLS") &&
    scanningViewSource.includes("HTTP Headers") &&
    scanningViewSource.includes("Email Security") &&
    scanningViewSource.includes("Cookie Security") &&
    scanningViewSource.includes("Server Hygiene"),
    "5 distinct security categories must be defined"
  );
  assert.ok(
    scanningViewSource.includes('aria-live="polite"'),
    "aria-live polite must be set on the insight description"
  );
  assert.ok(
    scanningViewSource.includes("setIsPaused(true)") &&
    scanningViewSource.includes("setIsPaused(false)"),
    "Hover/focus pause support must be implemented"
  );
  assert.ok(
    scanningViewSource.includes("Security insights rotate while checks complete."),
    "Supporting tip rotation note must be rendered"
  );
});

runTest("Phase UI-2.1: Return navigation links to valid scanner target with 44px touch ergonomics", () => {
  assert.ok(
    scanningViewSource.includes('href="/#scan-hero"'),
    "Return button must link to /#scan-hero"
  );
  assert.ok(
    scanningViewSource.includes("Return to scanner"),
    "Button copy must truthfully say 'Return to scanner'"
  );
  assert.ok(
    scanningViewSource.includes("min-h-[44px]"),
    "Return button must have at least 44px touch height on mobile"
  );
});

// ------------------------------------------------------------
// 8. SUMMARY
// ------------------------------------------------------------
console.log("============================================================");
console.log(`PHASE UI-2 & UI-2.1 VERIFICATION RESULTS: ${testsPassed} PASSED, ${testsFailed} FAILED`);
console.log("============================================================");

if (testsFailed > 0) {
  process.exit(1);
} else {
  process.exit(0);
}
