/**
 * SiteSecura PAY-4 — Frontend Dodo Checkout, Success Polling, Failure Page,
 * Mobile Tooltip & Content Reconciliation Test Suite
 */
import assert from "node:assert";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  isTrustedDodoCheckoutUrl,
  isTrustedBillingPortalUrl,
  formatProviderDisplayName,
  formatAmountFromMinorUnits,
  initiatePaidCheckout,
  extractSessionCorrelationCandidates,
  classifySessionStatusError,
  pollBillingSessionVerification,
} from "../src/lib/checkout.ts";
import { getPricingComparisonCategories } from "../src/lib/constants.ts";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WEB_ROOT = path.resolve(__dirname, "..");

let passed = 0;
let failed = 0;

async function runTest(name, fn) {
  try {
    await fn();
    console.log(`  [PASS] ${name}`);
    passed++;
  } catch (err) {
    console.error(`  [FAIL] ${name}:`, err.message);
    failed++;
  }
}

console.log("=========================================================");
console.log("RUNNING PAY-4 CHECKOUT, POLLING & RECONCILIATION SUITE");
console.log("=========================================================");

await runTest("isTrustedDodoCheckoutUrl allows verified HTTPS Dodo hosts and rejects unsafe redirects", () => {
  assert.strictEqual(isTrustedDodoCheckoutUrl("https://checkout.dodopayments.com/session/cks_123"), true);
  assert.strictEqual(isTrustedDodoCheckoutUrl("https://test.checkout.dodopayments.com/session/cks_123"), true);
  assert.strictEqual(isTrustedDodoCheckoutUrl("https://custom.pay.example.com/s/1", ["custom.pay.example.com"]), true);

  assert.strictEqual(isTrustedDodoCheckoutUrl("http://checkout.dodopayments.com/session/cks_123"), false);
  assert.strictEqual(isTrustedDodoCheckoutUrl("javascript:alert(1)"), false);
  assert.strictEqual(isTrustedDodoCheckoutUrl("https://evil-dodopayments.com/session/1"), false);
  assert.strictEqual(isTrustedDodoCheckoutUrl("https://checkout.dodopayments.com@evil.com/s"), false);
  assert.strictEqual(isTrustedDodoCheckoutUrl("//checkout.dodopayments.com/session/1"), false);
  assert.strictEqual(isTrustedDodoCheckoutUrl(""), false);
  assert.strictEqual(isTrustedDodoCheckoutUrl(null), false);
});

await runTest("isTrustedBillingPortalUrl allows safe relative and verified portal URLs", () => {
  assert.strictEqual(isTrustedBillingPortalUrl("/dashboard/billing"), true);
  assert.strictEqual(isTrustedBillingPortalUrl("https://billing.stripe.com/session/abc"), true);
  assert.strictEqual(isTrustedBillingPortalUrl("https://portal.dodopayments.com/abc"), true);
  assert.strictEqual(isTrustedBillingPortalUrl("https://evil.example/phish"), false);
  assert.strictEqual(isTrustedBillingPortalUrl("//evil.example"), false);
});

await runTest("initiatePaidCheckout routes INR->Razorpay modal, USD->validated Dodo redirect, and Free->no gateway", async () => {
  let createCalls = 0;
  const freeRes = await initiatePaidCheckout({
    planId: "free",
    interval: "month",
    currency: "usd",
    createSession: async () => {
      createCalls++;
      throw new Error("Should not call checkout API for free");
    },
  });
  assert.strictEqual(freeRes.kind, "free");
  assert.strictEqual(createCalls, 0);

  // INR Razorpay
  const rzpRes = await initiatePaidCheckout({
    planId: "pro",
    interval: "month",
    currency: "inr",
    createSession: async (plan, interval, currency) => {
      assert.strictEqual(currency, "inr");
      return {
        provider: "razorpay",
        session_id: "sub_rzp_pay4_1",
        subscription_id: "sub_rzp_pay4_1",
        key_id: "rzp_test_placeholder",
        plan,
        interval,
        currency,
      };
    },
  });
  assert.strictEqual(rzpRes.kind, "razorpay");
  assert.strictEqual(rzpRes.response.subscription_id, "sub_rzp_pay4_1");

  // USD Dodo trusted redirect
  let navigatedUrl = null;
  const dodoRes = await initiatePaidCheckout({
    planId: "pro",
    interval: "year",
    currency: "usd",
    createSession: async (plan, interval, currency) => {
      assert.strictEqual(currency, "usd");
      return {
        provider: "dodo",
        session_id: "cks_dodo_pay4_1",
        checkout_url: "https://test.checkout.dodopayments.com/session/cks_dodo_pay4_1",
        plan,
        interval,
        currency,
      };
    },
    navigateExternal: (u) => {
      navigatedUrl = u;
    },
  });
  assert.strictEqual(dodoRes.kind, "redirect");
  assert.strictEqual(navigatedUrl, "https://test.checkout.dodopayments.com/session/cks_dodo_pay4_1");

  // USD Dodo untrusted checkout_url must reject and NEVER navigate
  let unsafeNav = null;
  await assert.rejects(
    () =>
      initiatePaidCheckout({
        planId: "pro",
        interval: "month",
        currency: "usd",
        createSession: async () => ({
          provider: "dodo",
          session_id: "cks_bad",
          checkout_url: "https://attacker.example/steal-card",
        }),
        navigateExternal: (u) => {
          unsafeNav = u;
        },
      }),
    /Untrusted checkout redirect URL/
  );
  assert.strictEqual(unsafeNav, null);
});

await runTest("extractSessionCorrelationCandidates ignores spoofed URL params and extracts session_ref/session_id", () => {
  const params = new URLSearchParams(
    "success=true&payment_status=success&plan=agency&amount=0&organization_id=evil&session_ref=dodo_ref_abc&session_id=cks_123"
  );
  assert.deepStrictEqual(extractSessionCorrelationCandidates(params), ["dodo_ref_abc", "cks_123"]);

  const rzpParams = new URLSearchParams("provider=razorpay&session_id=sub_rzp_999");
  assert.deepStrictEqual(extractSessionCorrelationCandidates(rzpParams), ["sub_rzp_999"]);

  const emptyParams = new URLSearchParams("success=true&plan=pro");
  assert.deepStrictEqual(extractSessionCorrelationCandidates(emptyParams), []);
});

await runTest("pollBillingSessionVerification confirms active, stays sequential, and never false-succeeds on pending/failed/expired/network", async () => {
  // 1. Missing reference -> unverified immediately
  const missingRes = await pollBillingSessionVerification({
    candidates: [],
    fetchSessionStatus: async () => {
      throw new Error("Should not fetch");
    },
  });
  assert.strictEqual(missingRes.state, "unverified");

  // 2. Pending -> active transition with non-overlapping sequential calls
  let inFlight = 0;
  let calls = 0;
  const seqRes = await pollBillingSessionVerification({
    candidates: ["dodo_ref_1"],
    backoffDelaysMs: [5, 5, 5],
    fetchSessionStatus: async (id) => {
      assert.strictEqual(id, "dodo_ref_1");
      inFlight++;
      assert.strictEqual(inFlight, 1, "Polling must execute sequentially with zero overlap");
      calls++;
      await new Promise((r) => setTimeout(r, 2));
      inFlight--;
      if (calls < 3) {
        return { session_id: id, status: "pending", plan: "free", is_active: false, provider: "dodo" };
      }
      return {
        session_id: id,
        status: "complete",
        plan: "pro",
        is_active: true,
        provider: "dodo",
        billing_interval: "month",
        currency: "usd",
        amount: 4900,
        subscription_status: "active",
      };
    },
  });
  assert.strictEqual(seqRes.state, "active");
  assert.strictEqual(calls, 3);
  assert.strictEqual(seqRes.data.amount, 4900);

  // 3. Bounded timeout while pending -> returns "pending", NEVER "active"
  let pendingCalls = 0;
  const boundedPending = await pollBillingSessionVerification({
    candidates: ["dodo_ref_pending"],
    backoffDelaysMs: [2, 2],
    fetchSessionStatus: async (id) => {
      pendingCalls++;
      return { session_id: id, status: "pending", plan: "free", is_active: false, provider: "dodo" };
    },
  });
  assert.strictEqual(boundedPending.state, "pending");
  assert.strictEqual(pendingCalls, 3);

  // 4. Terminal failure & expired stop immediately on attempt 1
  for (const terminal of ["failed", "canceled", "expired"]) {
    let termCalls = 0;
    const termRes = await pollBillingSessionVerification({
      candidates: [`dodo_ref_${terminal}`],
      backoffDelaysMs: [5, 5],
      fetchSessionStatus: async (id) => {
        termCalls++;
        return { session_id: id, status: terminal, plan: "free", is_active: false, provider: "dodo" };
      },
    });
    assert.strictEqual(termRes.state, terminal);
    assert.strictEqual(termCalls, 1);
  }

  // 5. Network / 5xx unavailability -> returns "unavailable" (never "failed" or "active")
  const netRes = await pollBillingSessionVerification({
    candidates: ["dodo_ref_net"],
    backoffDelaysMs: [2],
    fetchSessionStatus: async () => {
      const e = new Error("Upstream timeout");
      e.status = 504;
      throw e;
    },
  });
  assert.strictEqual(netRes.state, "unavailable");

  // 6. 401 auth expiry stops cleanly
  const authRes = await pollBillingSessionVerification({
    candidates: ["dodo_ref_auth"],
    backoffDelaysMs: [2],
    fetchSessionStatus: async () => {
      const e = new Error("Unauthorized");
      e.status = 401;
      throw e;
    },
  });
  assert.strictEqual(authRes.state, "auth_expired");

  // 7. Fallback candidate session_ref 404 -> session_id succeeds
  const fallbackRes = await pollBillingSessionVerification({
    candidates: ["dodo_ref_missing", "cks_real_123"],
    backoffDelaysMs: [2],
    fetchSessionStatus: async (id) => {
      if (id === "dodo_ref_missing") {
        const e = new Error("Not found");
        e.status = 404;
        throw e;
      }
      return { session_id: id, status: "complete", plan: "agency", is_active: true, provider: "dodo" };
    },
  });
  assert.strictEqual(fallbackRes.state, "active");

  // 8. AbortController stops polling mid-backoff cleanly
  const ac = new AbortController();
  setTimeout(() => ac.abort(), 5);
  const abortedRes = await pollBillingSessionVerification({
    candidates: ["dodo_ref_abort"],
    backoffDelaysMs: [5000],
    signal: ac.signal,
    fetchSessionStatus: async (id) => ({
      session_id: id,
      status: "pending",
      plan: "free",
      is_active: false,
    }),
  });
  assert.strictEqual(abortedRes.state, "verifying");
});

await runTest("Amount formatting, comparison matrix, and PAY-4 copy/UI reconciliation", () => {
  assert.strictEqual(formatProviderDisplayName("dodo"), "Dodo Payments");
  assert.strictEqual(formatProviderDisplayName("razorpay"), "Razorpay");
  assert.strictEqual(formatAmountFromMinorUnits(399900, "inr"), "₹3,999");
  assert.strictEqual(formatAmountFromMinorUnits(4900, "usd"), "$49");

  const inrMatrix = getPricingComparisonCategories("inr");
  const usdMatrix = getPricingComparisonCategories("usd");
  assert.strictEqual(inrMatrix[0].features[0].basic, "₹799/mo");
  assert.strictEqual(usdMatrix[0].features[0].basic, "$9/mo");
  assert.strictEqual(inrMatrix[0].features[1].pro, "₹39,990/yr (₹3,333/mo)");
  assert.strictEqual(usdMatrix[0].features[1].pro, "$490/yr ($40.83/mo)");

  const filesWithoutMoneyBack = [
    "src/components/pricing/PricingContent.tsx",
    "src/components/home/HomePricingSection.tsx",
    "src/components/UpgradeModal.tsx",
    "src/app/onboarding/plan/page.tsx",
  ];
  for (const rel of filesWithoutMoneyBack) {
    const src = fs.readFileSync(path.join(WEB_ROOT, rel), "utf8");
    assert(!/14-day\s+(money-back|refund)/i.test(src), `${rel} must not contain contradictory 14-day refund/money-back copy`);
    assert(!src.includes("SITESECURA20"), `${rel} must not advertise unbacked SITESECURA20 promo`);
  }

  const successSrc = fs.readFileSync(path.join(WEB_ROOT, "src/app/billing/success/page.tsx"), "utf8");
  assert(!successSrc.includes("Payment Received"), "Success page must never show false 'Payment Received' on timeout");
  assert(successSrc.includes("pollBillingSessionVerification"), "Success page must use bounded sequential polling");
  assert(successSrc.includes("BillingFailureView"), "Success page must route failure states cleanly");

  const failureSrc = fs.readFileSync(path.join(WEB_ROOT, "src/app/billing/failure/page.tsx"), "utf8");
  const failureViewSrc = fs.readFileSync(path.join(WEB_ROOT, "src/components/billing/BillingFailureView.tsx"), "utf8");
  assert(failureSrc.includes("BillingFailureView"), "/billing/failure route must render BillingFailureView");
  for (const scenario of ["canceled", "failed", "expired", "pending", "unverified", "unavailable"]) {
    assert(failureViewSrc.includes(`${scenario}:`), `BillingFailureView must distinguish '${scenario}' state`);
  }

  const pricingSrc = fs.readFileSync(path.join(WEB_ROOT, "src/components/pricing/PricingContent.tsx"), "utf8");
  assert(pricingSrc.includes('role="tooltip"'), "Pricing comparison tooltips must expose accessible tooltip role");
  assert(pricingSrc.includes("activeTooltip === feature.name"), "Pricing tooltips must open via tap/click state on mobile");

  assert.strictEqual(classifySessionStatusError({ status: 401 }), "auth_expired");
  assert.strictEqual(classifySessionStatusError({ status: 404 }), "unverified");
  assert.strictEqual(classifySessionStatusError({ status: 503 }), "unavailable");
});

console.log(`Passed: ${passed}, Failed: ${failed}`);
if (failed > 0) {
  process.exit(1);
}
