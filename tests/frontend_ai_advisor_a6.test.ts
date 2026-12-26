/**
 * SiteSecura Phase AI-A6 Frontend Verification Suite
 *
 * Tests real TypeScript modules compiled from apps/web/src using Node's native test runner
 * and react-dom/server without requiring additional npm test packages:
 * - Type normalization, runtime schema validation & malformed payload rejection
 * - Error sanitization, Retry-After extraction, quota/auth/cooldown error mapping
 * - API client payload construction (roles, target_env validation, AbortSignal)
 * - Scoped client cache key isolation across scan, check, role, and target environment
 * - SSR/DOM accessibility, scan-status gating, score integrity, grouping, and XSS defense
 */

import test from "node:test";
import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";

process.env.NEXT_PUBLIC_FIREBASE_API_KEY ||= "AIzaSyDummyKeyForNodeTestRunnerOnly12345";
process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN ||= "dummy.firebaseapp.com";
process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID ||= "dummy-project";

// Resolved at runtime from compiled scratch output matching tsconfig paths (@/ -> src/)
import {
  ADVISORY_ROLE_OPTIONS,
  TARGET_ENVIRONMENT_OPTIONS,
  AiApiError,
  buildAiClientCacheKey,
  formatFindingReferenceLabel,
  getApplicabilityMeta,
  getGroundingBadgeMeta,
  isScanEligibleForAi,
  isValidTargetEnv,
  normalizeAiEnvelope,
  normalizeChatOutput,
  normalizeExplainOutput,
  normalizeFixGuideOutput,
  normalizeSecurityPlanOutput,
  normalizeSecuritySummaryOutput,
  normalizeTargetEnvInput,
  parseAiApiError,
  scrubSensitiveErrorText,
} from "../apps/web/src/lib/aiAdvisor";
import {
  AiErrorAlert,
  AiStackMetadataBadges,
} from "../apps/web/src/components/security-checks/AiAdvisorCommon";
import { FindingCard } from "../apps/web/src/components/FindingCard";
import { MarkdownRenderer, isSafeUrl } from "../apps/web/src/components/MarkdownRenderer";
import type { Scan, ScanCheck } from "../apps/web/src/types";

let api: typeof import("../apps/web/src/lib/api").api;
let AiSecurityAdvisorCard: typeof import("../apps/web/src/components/security-center/AiSecurityAdvisorCard").AiSecurityAdvisorCard;
let AiSecurityAdvisorDrawer: typeof import("../apps/web/src/components/security-checks/AiSecurityAdvisorDrawer").AiSecurityAdvisorDrawer;
let SecurityAdvisorModal: typeof import("../apps/web/src/components/security-checks/SecurityAdvisorModal").SecurityAdvisorModal;

test.before(async () => {
  process.env.NEXT_PUBLIC_FIREBASE_API_KEY ||= "AIzaSyDummyKeyForNodeTestRunnerOnly12345";
  process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN ||= "dummy.firebaseapp.com";
  process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID ||= "dummy-project";
  ({ api } = await import("../apps/web/src/lib/api"));
  ({ AiSecurityAdvisorCard } = await import("../apps/web/src/components/security-center/AiSecurityAdvisorCard"));
  ({ AiSecurityAdvisorDrawer } = await import("../apps/web/src/components/security-checks/AiSecurityAdvisorDrawer"));
  ({ SecurityAdvisorModal } = await import("../apps/web/src/components/security-checks/SecurityAdvisorModal"));
});

function makeSampleCheck(overrides: Partial<ScanCheck> = {}): ScanCheck {
  return {
    id: "11111111-1111-1111-1111-111111111111",
    check_type: "security_headers",
    name: "Content-Security-Policy",
    status: "high",
    severity: "high",
    score_impact: -15,
    title: "Missing Content-Security-Policy Header",
    summary: "CSP response header was not observed.",
    why_it_matters: "CSP reduces XSS blast radius.",
    how_to_fix: "Set Content-Security-Policy header on HTML responses.",
    estimated_fix_minutes: 15,
    confidence: 0.95,
    ...overrides,
  };
}

function makeSampleScan(overrides: Partial<Scan> = {}): Scan {
  const chk = makeSampleCheck();
  return {
    id: "22222222-2222-2222-2222-222222222222",
    website_id: "33333333-3333-3333-3333-333333333333",
    domain: "https://example.test",
    normalized_domain: "example.test",
    status: "completed",
    scan_type: "manual",
    score: 68,
    risk_level: "Medium Risk",
    passed_checks_count: 5,
    total_checks_count: 6,
    created_at: "2026-12-01T10:00:00Z",
    checks: [chk],
    ...overrides,
  };
}

// ---------------------------------------------------------------------------
// 1. Supported Roles, Target Environment Validation & Cache Key Isolation
// ---------------------------------------------------------------------------

test("supported backend advisory roles and target_env sanitization", () => {
  const roles = ADVISORY_ROLE_OPTIONS.map((r) => r.value);
  assert.deepEqual(roles, ["standard", "owner", "developer", "hosting", "dns", "security"]);

  assert.equal(TARGET_ENVIRONMENT_OPTIONS[0].value, "");
  assert.equal(isValidTargetEnv("nginx"), true);
  assert.equal(isValidTargetEnv("Next.js 14"), true);
  assert.equal(isValidTargetEnv("<script>alert(1)</script>"), false);
  assert.equal(isValidTargetEnv("nginx\nadd_header"), false);
  assert.equal(normalizeTargetEnvInput("  nginx  "), "nginx");
  assert.equal(normalizeTargetEnvInput("<script>bad</script>"), undefined);

  const kBase = buildAiClientCacheKey({
    scanId: "scan-1",
    feature: "fix_guide",
    checkId: "chk-1",
    role: "developer",
    targetEnv: "nginx",
  });
  const kRole = buildAiClientCacheKey({
    scanId: "scan-1",
    feature: "fix_guide",
    checkId: "chk-1",
    role: "owner",
    targetEnv: "nginx",
  });
  const kEnv = buildAiClientCacheKey({
    scanId: "scan-1",
    feature: "fix_guide",
    checkId: "chk-1",
    role: "developer",
    targetEnv: "apache",
  });
  const kScan = buildAiClientCacheKey({
    scanId: "scan-2",
    feature: "fix_guide",
    checkId: "chk-1",
    role: "developer",
    targetEnv: "nginx",
  });
  assert.equal(new Set([kBase, kRole, kEnv, kScan]).size, 4);
});

// ---------------------------------------------------------------------------
// 2. Scan Status Gating & Normalization / Malformed Output Protection
// ---------------------------------------------------------------------------

test("scan eligibility requires completed status", () => {
  assert.equal(isScanEligibleForAi(null).eligible, false);
  assert.equal(isScanEligibleForAi(makeSampleScan({ status: "queued" })).eligible, false);
  assert.equal(isScanEligibleForAi(makeSampleScan({ status: "running" })).eligible, false);
  assert.equal(isScanEligibleForAi(makeSampleScan({ status: "failed" })).eligible, false);
  assert.equal(isScanEligibleForAi(makeSampleScan({ status: "cancelled" })).eligible, false);
  assert.equal(isScanEligibleForAi(makeSampleScan({ status: "completed" })).eligible, true);
});

test("response normalizers parse optional/null fields and reject malformed payloads", () => {
  const explain = normalizeExplainOutput({
    summary: "CSP missing.",
    what_we_found: "No CSP header observed.",
    why_it_matters: null,
    implementation_owner: "Developer",
    stack_applicability: "general_requires_env_confirmation",
    detected_stack_context: ["Cloudflare", "  ", 42],
    limitations: ["Passive header inspection only."],
  });
  assert.equal(explain.what_we_found, "No CSP header observed.");
  assert.equal(explain.why_it_matters, null);
  assert.deepEqual(explain.detected_stack_context, ["Cloudflare"]);
  assert.equal(explain.stack_applicability, "general_requires_env_confirmation");

  const plan = normalizeSecurityPlanOutput({
    scan_score: 68,
    risk_level: "Medium Risk",
    phases: [
      {
        phase_name: "Phase 1",
        items: [
          {
            rank: 1,
            title: "Deploy CSP",
            severity: "high",
            action_summary: "Configure CSP middleware.",
            affected_finding_ids: ["11111111-1111-1111-1111-111111111111"],
            grounding_status: "verified_finding",
            exceptions_or_cautions: "Start in Report-Only.",
          },
        ],
      },
    ],
    finding_groups: [
      {
        group_key: "grp_abc",
        title: "Missing CSP",
        check_type: "security_headers",
        severity: "high",
        finding_ids: ["11111111-1111-1111-1111-111111111111"],
        affected_resources: ["https://example.test/"],
        grounding: "evidence_confirmed",
      },
    ],
  });
  assert.equal(plan.scan_score, 68);
  assert.equal(plan.finding_groups.length, 1);
  assert.equal(plan.phases[0].items[0].grounding_status, "verified_finding");

  // Malformed payloads must throw AiApiError INVALID_RESPONSE cleanly
  assert.throws(
    () => normalizeAiEnvelope({ content: "plain bad", structured_data: null }, (s) => normalizeFixGuideOutput(s)),
    (err: unknown) => err instanceof AiApiError && err.code === "INVALID_RESPONSE"
  );
  assert.throws(
    () => normalizeSecurityPlanOutput({ phases: [] }),
    (err: unknown) => err instanceof AiApiError && err.code === "INVALID_RESPONSE"
  );
  assert.throws(
    () => normalizeSecuritySummaryOutput("not-an-object"),
    (err: unknown) => err instanceof AiApiError && err.code === "INVALID_RESPONSE"
  );
  assert.throws(
    () => normalizeChatOutput(null, '{"unclosed'),
    (err: unknown) => err instanceof AiApiError && err.code === "INVALID_RESPONSE"
  );
});

// ---------------------------------------------------------------------------
// 3. Error Sanitization & Backend Code Mapping
// ---------------------------------------------------------------------------

test("parseAiApiError maps all backend error codes safely without internal leaks", () => {
  const scrubbed = scrubSensitiveErrorText(
    "Groq error with Bearer gsk_SecretToken123456 at https://u:pass@api.groq.com",
    "Safe fallback"
  );
  assert.equal(scrubbed, "Safe fallback");

  const inProgress = parseAiApiError({
    status: 503,
    retryAfterHeader: "3",
    body: { detail: { error: { code: "AI_GENERATION_IN_PROGRESS", message: "In progress" } } },
  });
  assert.equal(inProgress.code, "AI_GENERATION_IN_PROGRESS");
  assert.equal(inProgress.retryAfterSeconds, 3);
  assert.equal(inProgress.retryable, true);

  const quota = parseAiApiError({
    status: 403,
    body: {
      detail: {
        error: {
          code: "AI_QUOTA_EXCEEDED",
          message: "Monthly AI generation quota (100 requests) exceeded.",
          used: 100,
          limit: 100,
          reset_at: "2027-01-01T00:00:00Z",
        },
      },
    },
  });
  assert.equal(quota.code, "AI_QUOTA_EXCEEDED");
  assert.equal(quota.quotaUsed, 100);
  assert.equal(quota.quotaLimit, 100);
  assert.equal(quota.retryable, false);

  const rateLimited = parseAiApiError({
    status: 429,
    retryAfterHeader: "999",
    body: { detail: { error: { code: "RATE_LIMITED", message: "" } } },
  });
  assert.equal(rateLimited.code, "RATE_LIMITED");
  assert.equal(rateLimited.retryAfterSeconds, 60); // Bounded <= 60s
  assert.ok(!rateLimited.message.includes("3 free scans"));

  const incomplete = parseAiApiError({
    status: 409,
    body: { detail: { error: { code: "SCAN_NOT_COMPLETED", message: "Wait" } } },
  });
  assert.equal(incomplete.code, "SCAN_NOT_COMPLETED");
  assert.equal(incomplete.retryable, false);

  const netErr = parseAiApiError({
    networkError: new Error("Unable to connect to the SiteSecura API server on http://127.0.0.1:8000"),
  });
  assert.equal(netErr.code, "NETWORK_ERROR");
  assert.ok(!netErr.message.includes("127.0.0.1"));
});

// ---------------------------------------------------------------------------
// 4. API Client Request Payload & Response Envelope Verification
// ---------------------------------------------------------------------------

test("api client sends validated role/target_env payloads and preserves cached state", async () => {
  const captured: Array<{ url: string; body: Record<string, unknown> | null }> = [];
  const origWindow = (globalThis as Record<string, unknown>).window;
  const origLocalStorage = (globalThis as Record<string, unknown>).localStorage;
  const origFetch = globalThis.fetch;

  (globalThis as Record<string, unknown>).window = {};
  (globalThis as Record<string, unknown>).localStorage = {
    getItem: (k: string) => (k === "scanly_dev_token" ? "dev-token-test" : null),
  };

  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const parsedBody = typeof init?.body === "string" ? JSON.parse(init.body) : null;
    captured.push({ url: String(input), body: parsedBody });
    return new Response(
      JSON.stringify({
        content: "{}",
        structured_data: {
          title: "Fix CSP",
          priority: "High",
          steps: [{ step_number: 1, title: "Add header", instruction: "Set CSP in Nginx." }],
          stack_applicability: "confirmed_applicable",
          detected_stack_context: ["Nginx"],
        },
        provider_used: "groq1",
        model_used: "llama",
        fallback_used: false,
        latency_ms: 42,
        cached: true,
      }),
      { status: 200, headers: { "Content-Type": "application/json" } }
    );
  }) as typeof fetch;

  try {
    const res = await api.generateFixGuide(
      "22222222-2222-2222-2222-222222222222",
      "11111111-1111-1111-1111-111111111111",
      "nginx",
      "hosting"
    );
    assert.equal(res.cached, true);
    assert.equal(res.structured_data?.stack_applicability, "confirmed_applicable");
    assert.equal(captured[0].body?.target_env, "nginx");
    assert.equal(captured[0].body?.role, "hosting");
  } finally {
    globalThis.fetch = origFetch;
    if (origWindow === undefined) delete (globalThis as Record<string, unknown>).window;
    else (globalThis as Record<string, unknown>).window = origWindow;
    if (origLocalStorage === undefined) delete (globalThis as Record<string, unknown>).localStorage;
    else (globalThis as Record<string, unknown>).localStorage = origLocalStorage;
  }
});

// ---------------------------------------------------------------------------
// 5. SSR Component Rendering, Accessibility, Integrity & XSS Defense
// ---------------------------------------------------------------------------

test("AiSecurityAdvisorCard respects plan, scan completion, and authoritative score", () => {
  const lockedHtml = renderToStaticMarkup(
    React.createElement(AiSecurityAdvisorCard, {
      latestScan: makeSampleScan(),
      plan: "free",
      onOpenAdvisor: () => {},
      onUpgrade: () => {},
    })
  );
  assert.ok(lockedHtml.includes("Upgrade to Unlock Advisor"));
  assert.ok(!lockedHtml.toLowerCase().includes("zero hallucinations"));

  const incompleteHtml = renderToStaticMarkup(
    React.createElement(AiSecurityAdvisorCard, {
      latestScan: makeSampleScan({ status: "running" }),
      plan: "pro",
      onOpenAdvisor: () => {},
      onUpgrade: () => {},
    })
  );
  assert.ok(incompleteHtml.includes("Scan Status: RUNNING"));
  assert.ok(incompleteHtml.includes("disabled"));

  const readyHtml = renderToStaticMarkup(
    React.createElement(AiSecurityAdvisorCard, {
      latestScan: makeSampleScan({ status: "completed", score: 68 }),
      plan: "pro",
      onOpenAdvisor: () => {},
      onUpgrade: () => {},
    })
  );
  assert.ok(readyHtml.includes("Audience Role:"));
  assert.ok(readyHtml.includes("SiteSecura scanner score:"));
  assert.ok(readyHtml.includes("68"));
  assert.ok(readyHtml.includes("never altered by AI"));
});

test("AiSecurityAdvisorDrawer and SecurityAdvisorModal accessibility, gating, and safety", () => {
  const scan = makeSampleScan({ status: "completed", score: 74, risk_level: "Medium Risk" });
  const html = renderToStaticMarkup(
    React.createElement(AiSecurityAdvisorDrawer, {
      isOpen: true,
      onClose: () => {},
      scan,
      check: scan.checks![0],
      domain: "example.test",
      plan: "pro",
      initialTab: "fix",
      onUpgrade: () => {},
    })
  );

  // Dialog semantics, tablist/tabpanel ARIA, accessible labels & all role/env options
  assert.ok(html.includes('role="dialog"'));
  assert.ok(html.includes('aria-modal="true"'));
  assert.ok(html.includes('aria-label="Close Security Advisor"'));
  assert.ok(html.includes('role="tablist"'));
  assert.ok(html.includes('role="tab"'));
  assert.ok(html.includes('role="tabpanel"'));
  assert.ok(html.includes("Active Finding Target"));
  assert.ok(html.includes("Audience Perspective Role"));
  assert.ok(html.includes("Target Server Environment"));
  assert.ok(html.includes("Nginx"));
  assert.ok(html.includes("Cloudflare"));
  assert.ok(html.includes("Scanner Score: 74/100"));

  // Incomplete scan gate in Drawer
  const incompleteDrawerHtml = renderToStaticMarkup(
    React.createElement(AiSecurityAdvisorDrawer, {
      isOpen: true,
      onClose: () => {},
      scan: makeSampleScan({ status: "queued" }),
      domain: "example.test",
      plan: "pro",
      onUpgrade: () => {},
    })
  );
  assert.ok(incompleteDrawerHtml.includes("Scan Status: QUEUED"));
  assert.ok(incompleteDrawerHtml.includes("Complete the security scan before generating AI recommendations."));

  // Closed modal returns empty markup; open modal includes dialog ARIA
  assert.equal(
    renderToStaticMarkup(
      React.createElement(SecurityAdvisorModal, {
        isOpen: false,
        check: scan.checks![0],
        onClose: () => {},
        onUpgrade: () => {},
      })
    ),
    ""
  );
  const openModalHtml = renderToStaticMarkup(
    React.createElement(SecurityAdvisorModal, {
      isOpen: true,
      check: scan.checks![0],
      plan: "pro",
      onClose: () => {},
      onUpgrade: () => {},
    })
  );
  assert.ok(openModalHtml.includes('role="dialog"'));
  assert.ok(openModalHtml.includes('aria-label="Close Security Advisor Modal"'));
});

test("AiErrorAlert, AiStackMetadataBadges, and MarkdownRenderer XSS neutralization", () => {
  const errHtml = renderToStaticMarkup(
    React.createElement(AiErrorAlert, {
      error: {
        code: "AI_GENERATION_IN_PROGRESS",
        message: "An analysis is already being generated.",
        retryAfterSeconds: 3,
        retryable: true,
      },
      cooldownRemaining: 3,
      onRetry: () => {},
    })
  );
  assert.ok(errHtml.includes('role="alert"'));
  assert.ok(errHtml.includes("Retry in 3s"));

  const metaHtml = renderToStaticMarkup(
    React.createElement(AiStackMetadataBadges, {
      implementationOwner: "Hosting Provider",
      stackApplicability: "general_requires_env_confirmation",
      detectedStackContext: ["Nginx", "Cloudflare"],
    })
  );
  assert.ok(metaHtml.includes("Owner: Hosting Provider"));
  assert.ok(metaHtml.includes("General — confirm server stack"));
  assert.ok(metaHtml.includes("Nginx"));

  assert.equal(isSafeUrl("javascript:alert(1)"), false);
  assert.equal(isSafeUrl("https://sitesecura.com/docs"), true);

  const mdHtml = renderToStaticMarkup(
    React.createElement(MarkdownRenderer, {
      content: "[bad](javascript:alert(1)) and <script>alert(1)</script> and **Safe Bold**",
      variant: "compact",
    })
  );
  assert.ok(!mdHtml.includes("javascript:alert"));
  assert.ok(!mdHtml.includes("<script>alert(1)</script>"));
  assert.ok(mdHtml.includes("Safe Bold"));

  assert.equal(getApplicabilityMeta("confirmed_applicable")?.label, "Confirmed for detected stack");
  assert.equal(getGroundingBadgeMeta("verified_finding")?.label, "Verified scan finding");
});

test("FindingCard advisor buttons disable cleanly for incomplete scans and api preserves 503 Retry-After", async () => {
  const chk = makeSampleCheck();
  const disabledCard = renderToStaticMarkup(
    React.createElement(FindingCard, {
      check: chk,
      domain: "example.test",
      defaultExpanded: true,
      advisorDisabled: true,
      onOpenAdvisor: () => {},
    })
  );
  assert.ok(disabledCard.includes("Explain with Advisor"));
  assert.ok(disabledCard.includes("Generate Fix Guide"));
  assert.ok(disabledCard.includes("disabled"));

  const origWindow = (globalThis as Record<string, unknown>).window;
  const origLocalStorage = (globalThis as Record<string, unknown>).localStorage;
  const origFetch = globalThis.fetch;

  (globalThis as Record<string, unknown>).window = {};
  (globalThis as Record<string, unknown>).localStorage = {
    getItem: (k: string) => (k === "scanly_dev_token" ? "dev-token-test" : null),
  };

  try {
    globalThis.fetch = (async () =>
      new Response(
        JSON.stringify({ detail: { error: { code: "AI_GENERATION_IN_PROGRESS", message: "Busy" } } }),
        { status: 503, headers: { "Content-Type": "application/json", "Retry-After": "4" } }
      )) as typeof fetch;

    await assert.rejects(
      () => api.getSecurityPlan("22222222-2222-2222-2222-222222222222", "owner"),
      (err: unknown) =>
        err instanceof AiApiError &&
        err.code === "AI_GENERATION_IN_PROGRESS" &&
        err.httpStatus === 503 &&
        err.retryAfterSeconds === 4
    );

    const ac = new AbortController();
    globalThis.fetch = (async (_u: RequestInfo | URL, init?: RequestInit) => {
      assert.equal(init?.signal, ac.signal);
      const e = new Error("Aborted");
      e.name = "AbortError";
      throw e;
    }) as typeof fetch;

    await assert.rejects(
      () => api.getSecuritySummary("22222222-2222-2222-2222-222222222222", "developer", ac.signal),
      (err: unknown) => err instanceof AiApiError && err.code === "ABORTED"
    );
  } finally {
    globalThis.fetch = origFetch;
    if (origWindow === undefined) delete (globalThis as Record<string, unknown>).window;
    else (globalThis as Record<string, unknown>).window = origWindow;
    if (origLocalStorage === undefined) delete (globalThis as Record<string, unknown>).localStorage;
    else (globalThis as Record<string, unknown>).localStorage = origLocalStorage;
  }
});

test("AI-A7 regression: finding reference formatting preserves titles/types and maps remaining error states", () => {
  const chk = makeSampleCheck();
  assert.equal(formatFindingReferenceLabel(chk.id.toUpperCase(), [chk]), chk.title);
  assert.equal(formatFindingReferenceLabel("security_headers", [chk]), chk.title);
  assert.equal(formatFindingReferenceLabel("Missing Content-Security-Policy Header", [chk]), chk.title);
  assert.equal(
    formatFindingReferenceLabel("99999999-9999-9999-9999-999999999999", [chk]),
    "Check 99999999"
  );
  assert.equal(
    formatFindingReferenceLabel("DMARC Policy Check", [chk]),
    "DMARC Policy Check"
  );

  const disabledErr = parseAiApiError({
    status: 503,
    body: { detail: { error: { code: "AI_FEATURE_DISABLED", message: "Disabled" } } },
  });
  assert.equal(disabledErr.code, "AI_FEATURE_DISABLED");
  assert.equal(disabledErr.retryable, false);

  const upgradeAlertHtml = renderToStaticMarkup(
    React.createElement(AiErrorAlert, {
      error: {
        code: "AI_QUOTA_EXCEEDED",
        httpStatus: 403,
        message: "Monthly quota reached.",
        quotaUsed: 100,
        quotaLimit: 100,
        retryable: false,
      },
      onUpgrade: () => {},
    })
  );
  assert.ok(upgradeAlertHtml.includes("Monthly AI Quota Reached"));
  assert.ok(upgradeAlertHtml.includes("Usage: 100 of 100 monthly requests used."));
  assert.ok(upgradeAlertHtml.includes("View Upgrade Options"));

  const freeModalHtml = renderToStaticMarkup(
    React.createElement(SecurityAdvisorModal, {
      isOpen: true,
      check: chk,
      plan: "free",
      onClose: () => {},
      onUpgrade: () => {},
    })
  );
  assert.ok(freeModalHtml.includes("Upgrade to Pro to Unlock Advisor"));
});

test("Final audit regression: usage pill visible on mobile, WCAG AA link/CTA contrast, and collapsed->expanded state", () => {
  const fs = require("node:fs");
  const path = require("node:path");
  const repoRoot = path.resolve(process.cwd());
  const drawerSrc = fs.readFileSync(
    path.join(repoRoot, "apps", "web", "src", "components", "security-checks", "AiSecurityAdvisorDrawer.tsx"),
    "utf-8"
  );
  const pillIdx = drawerSrc.indexOf('data-testid="ai-usage-pill"');
  assert.ok(pillIdx > -1);
  assert.ok(!drawerSrc.slice(Math.max(0, pillIdx - 250), pillIdx + 100).includes("hidden sm:flex"));

  const findingCardSrc = fs.readFileSync(
    path.join(repoRoot, "apps", "web", "src", "components", "FindingCard.tsx"),
    "utf-8"
  );
  assert.ok(findingCardSrc.includes("setIsExpanded(defaultExpanded || highlighted)"));

  const scan = makeSampleScan({ status: "completed", score: 64, risk_level: "Medium Risk" });
  const cardHtml = renderToStaticMarkup(
    React.createElement(AiSecurityAdvisorCard, {
      latestScan: scan,
      plan: "pro",
      onOpenAdvisor: () => {},
      onUpgrade: () => {},
    })
  );
  assert.ok(cardHtml.includes("bg-sky-700"));
  assert.ok(!cardHtml.includes("bg-sky-600"));

  const mdHtml = renderToStaticMarkup(
    React.createElement(MarkdownRenderer, {
      content: "[Docs](https://sitesecura.com)",
      variant: "compact",
    })
  );
  assert.ok(mdHtml.includes("text-sky-700"));
  assert.ok(!mdHtml.includes("text-sky-600"));
});
