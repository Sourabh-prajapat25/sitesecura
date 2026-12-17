/**
 * SiteSecura PAY-3 — Frontend Currency Persistence & Redirect Security Verification
 * Runs under Node 22+ TypeScript strip-types without requiring network services.
 */
import assert from "node:assert";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  normalizeCurrencyParam,
  resolveCurrencyWithDefault,
  sanitizeInternalRedirect,
  buildAuthFlowUrl,
} from "../src/lib/currency.ts";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WEB_ROOT = path.resolve(__dirname, "..");

let passed = 0;
let failed = 0;

function runTest(name, fn) {
  try {
    fn();
    console.log(`  [PASS] ${name}`);
    passed++;
  } catch (err) {
    console.error(`  [FAIL] ${name}:`, err.message);
    failed++;
  }
}

console.log("====================================================");
console.log("RUNNING PAY-3 FRONTEND CURRENCY PERSISTENCE SUITE");
console.log("====================================================");

runTest("normalizeCurrencyParam accepts inr/usd case-insensitively and rejects invalid codes", () => {
  assert.strictEqual(normalizeCurrencyParam("inr"), "inr");
  assert.strictEqual(normalizeCurrencyParam("USD"), "usd");
  assert.strictEqual(normalizeCurrencyParam(" usd "), "usd");
  assert.strictEqual(normalizeCurrencyParam("eur"), null);
  assert.strictEqual(normalizeCurrencyParam("stripe"), null);
  assert.strictEqual(normalizeCurrencyParam(null), null);
  assert.strictEqual(resolveCurrencyWithDefault("gbp", "inr"), "inr");
  assert.strictEqual(resolveCurrencyWithDefault("usd", "inr"), "usd");
});

runTest("sanitizeInternalRedirect blocks open redirects and preserves safe relative paths", () => {
  assert.strictEqual(sanitizeInternalRedirect("/pricing?currency=usd"), "/pricing?currency=usd");
  assert.strictEqual(sanitizeInternalRedirect("/onboarding/plan?plan=pro"), "/onboarding/plan?plan=pro");
  assert.strictEqual(sanitizeInternalRedirect("//evil.com"), null);
  assert.strictEqual(sanitizeInternalRedirect("https://evil.com/phish"), null);
  assert.strictEqual(sanitizeInternalRedirect("/\\evil.com"), null);
  assert.strictEqual(sanitizeInternalRedirect("javascript:alert(1)"), null);
  assert.strictEqual(sanitizeInternalRedirect("/dashboard\r\nSet-Cookie:x=1"), null);
});

runTest("buildAuthFlowUrl preserves plan, interval, currency without duplicate keys or open redirects", () => {
  const step1 = buildAuthFlowUrl("/register", {
    plan: "pro",
    interval: "year",
    currency: "USD",
    domain: "example.com",
  });
  assert.strictEqual(step1, "/register?plan=pro&interval=year&currency=usd&domain=example.com");

  // Re-appending currency on an existing query replaces cleanly rather than duplicating currency=inr&currency=usd
  const step2 = buildAuthFlowUrl("/login?currency=inr&redirect=/pricing", {
    currency: "usd",
    plan: "pro",
  });
  assert.strictEqual(step2, "/login?currency=usd&redirect=%2Fpricing&plan=pro");
  assert.strictEqual((step2.match(/currency=/g) || []).length, 1);

  // External redirect dropped
  const step3 = buildAuthFlowUrl("/login", {
    currency: "usd",
    redirect: "https://evil.com",
  });
  assert.strictEqual(step3, "/login?currency=usd");
});

runTest("All auth & pricing pages wire currency persistence helpers without legacy Stripe checkout wording", () => {
  const requiredCurrencyImports = [
    "src/components/pricing/PricingContent.tsx",
    "src/components/home/HomePricingSection.tsx",
    "src/components/UpgradeModal.tsx",
    "src/components/auth/AuthPageFooter.tsx",
    "src/app/register/page.tsx",
    "src/app/login/page.tsx",
    "src/app/verify-email/page.tsx",
    "src/app/auth/action/page.tsx",
    "src/app/forgot-password/page.tsx",
    "src/app/onboarding/plan/page.tsx",
    "src/lib/auth.ts",
  ];

  for (const rel of requiredCurrencyImports) {
    const src = fs.readFileSync(path.join(WEB_ROOT, rel), "utf8");
    assert(
      src.includes("@/lib/currency") || src.includes("./currency"),
      `${rel} must use shared @/lib/currency helper`
    );
  }

  const upgradeModal = fs.readFileSync(path.join(WEB_ROOT, "src/components/UpgradeModal.tsx"), "utf8");
  assert(!upgradeModal.includes("Stripe"), "UpgradeModal must not claim USD checkout goes through Stripe");
  assert(upgradeModal.includes("Dodo"), "UpgradeModal should identify Dodo Payments for USD");

  const billingPage = fs.readFileSync(path.join(WEB_ROOT, "src/app/dashboard/billing/page.tsx"), "utf8");
  assert(billingPage.includes("Dodo Payments"), "Billing dashboard must reflect Dodo Payments for USD");
});

console.log(`Passed: ${passed}, Failed: ${failed}`);
if (failed > 0) {
  process.exit(1);
}
