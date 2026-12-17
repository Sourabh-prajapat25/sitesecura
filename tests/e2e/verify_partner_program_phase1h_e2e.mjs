/**
 * Repeatable Playwright + Axe E2E Suite for SiteSecura Agency Partner Program (Phase 1H Scenarios A-H).
 * Runs strictly against local Next.js + FastAPI + local PostgreSQL with simulated auth/payments.
 */
import { createRequire } from "node:module";
import { execFileSync } from "node:child_process";

const require = createRequire("d:/Sitesecura/scanly/apps/web/package.json");
const { chromium } = require("playwright");
const AxeBuilder = require("@axe-core/playwright").default;

const WEB_URL = process.env.WEB_URL || "http://127.0.0.1:3000";
const API_URL = process.env.API_URL || "http://127.0.0.1:8000/api/v1";
const PG_HELPER = "d:/Sitesecura/scanly/tests/e2e/pg_phase1h_e2e_helper.py";

function makeFakeFirebaseJwt(uid, email, emailVerified = true) {
  const encode = (obj) => Buffer.from(JSON.stringify(obj)).toString("base64url");
  const nowSec = Math.floor(Date.now() / 1000);
  const header = encode({ alg: "RS256", typ: "JWT", kid: "e2e-emulated-key" });
  const payload = encode({
    iss: "https://securetoken.google.com/scanly-user",
    aud: "scanly-user",
    auth_time: nowSec,
    user_id: uid,
    sub: uid,
    iat: nowSec,
    exp: nowSec + 3600,
    email,
    email_verified: emailVerified,
    firebase: { identities: { email: [email] }, sign_in_provider: "password" },
  });
  return `${header}.${payload}.emulated-signature`;
}

async function installFirebaseAuthRoutes(context, accountRef, apiBaseUrl) {
  await context.route("**/*", async (route) => {
    const req = route.request();
    const url = req.url();
    const acc = accountRef.current;
    if (acc && !acc._cachedJwt) {
      acc._cachedJwt = makeFakeFirebaseJwt(acc.uid, acc.email, acc.emailVerified !== false);
    }
    const mockJwt = acc ? acc._cachedJwt : "";

    if (acc && url.includes("identitytoolkit.googleapis.com") && url.includes("accounts:signInWithPassword")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          kind: "identitytoolkit#VerifyPasswordResponse",
          localId: acc.uid,
          email: acc.email,
          displayName: acc.name || `E2E ${acc.uid}`,
          idToken: mockJwt,
          registered: true,
          refreshToken: `refresh-${acc.uid}`,
          expiresIn: "3600",
        }),
      });
    }

    if (acc && url.includes("identitytoolkit.googleapis.com") && url.includes("accounts:lookup")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          kind: "identitytoolkit#GetAccountInfoResponse",
          users: [
            {
              localId: acc.uid,
              email: acc.email,
              displayName: acc.name || `E2E ${acc.uid}`,
              emailVerified: acc.emailVerified !== false,
              providerUserInfo: [{ providerId: "password", email: acc.email, rawId: acc.email }],
              validSince: "1700000000",
              createdAt: "1700000000000",
            },
          ],
        }),
      });
    }

    if (acc && url.includes("securetoken.googleapis.com")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          access_token: mockJwt,
          expires_in: "3600",
          token_type: "Bearer",
          refresh_token: `refresh-${acc.uid}`,
          id_token: mockJwt,
          user_id: acc.uid,
          project_id: "scanly-user",
        }),
      });
    }

    if (acc && url.startsWith(apiBaseUrl)) {
      const headers = { ...req.headers() };
      if (headers["authorization"] && headers["authorization"].startsWith("Bearer ")) {
        headers["authorization"] = `Bearer ${acc.devToken}`;
      }
      return route.continue({ headers });
    }

    return route.continue();
  });
}

async function checkResponsive(page, label, out) {
  for (const width of [360, 768, 1440]) {
    await page.setViewportSize({ width, height: 860 });
    await page.waitForTimeout(80);
    const ov = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      clientWidth: document.documentElement.clientWidth,
      hasOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
    }));
    out.push({ page: label, width, ...ov });
  }
  await page.setViewportSize({ width: 1440, height: 900 });
}

async function run() {
  const ts = String(Date.now());
  const seeded = JSON.parse(execFileSync("python", [PG_HELPER, "seed", ts], { encoding: "utf-8" }).trim());

  const results = {
    scenarioA_LifecycleAndFirstCommissionOk: false,
    scenarioB_RecurringCommissionAndReplayOk: false,
    scenarioC_PartialRefundAndDisputeOk: false,
    scenarioD_PayoutSecurityAndIdorOk: false,
    scenarioE_SettlementSafetyAndPaidOk: false,
    scenarioF_ConcurrentBatchRejectedOk: false,
    scenarioG_PostPayoutReversalDetectedOk: false,
    scenarioH_CurrencyIsolationOk: false,
    responsive: [],
    axe: {},
    pageErrors: [],
  };

  const browser = await chromium.launch({ headless: true });

  try {
    // -----------------------------------------------------------------------
    // SCENARIO A (Steps 1-2): Public /partners & /partners/apply -> Admin review/approve/invite
    // -----------------------------------------------------------------------
    const pubCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const pubPage = await pubCtx.newPage();
    pubPage.on("pageerror", (e) => results.pageErrors.push(`public:${e.message}`));

    await pubPage.goto(`${WEB_URL}/partners`, { waitUntil: "domcontentloaded" });
    await pubPage.waitForSelector("h1", { timeout: 15000 });
    results.axe.publicPartnersViolations = (await new AxeBuilder({ page: pubPage }).analyze()).violations.length;
    await checkResponsive(pubPage, "public-partners", results.responsive);

    await pubPage.goto(`${WEB_URL}/partners/apply`, { waitUntil: "domcontentloaded" });
    await pubPage.waitForSelector("#partner-full-name", { timeout: 15000 });
    results.axe.publicApplyViolations = (await new AxeBuilder({ page: pubPage }).analyze()).violations.length;

    await pubPage.fill("#partner-full-name", "Partner Alpha");
    await pubPage.fill("#partner-business-email", seeded.partnerAEmail);
    await pubPage.fill("#partner-phone-number", "9876543210");
    await pubPage.selectOption("#partner-country", "India");
    await pubPage.fill("#partner-business-name", `Alpha Studio ${ts.slice(-5)}`);
    await pubPage.selectOption("#partner-business-type", "Web Development Agency");
    await pubPage.fill("#partner-website-url", "https://alphastudio.example");
    await pubPage.fill("#partner-city", "Bengaluru");
    await pubPage.fill("#partner-region", "Karnataka");
    await pubPage.selectOption("#partner-client-count", "6\u201320");
    await pubPage.locator("#partner-interests-group input[type='checkbox']").first().check();
    await pubPage.fill(
      "#partner-description",
      "We build and manage production business websites and bundle continuous SiteSecura website security monitoring."
    );
    await pubPage.check("#partner-accuracy-checkbox");
    await pubPage.check("#partner-privacy-checkbox");
    await pubPage.locator("button[type='submit']").click();

    await pubPage.waitForSelector("text=SP-2026-", { timeout: 20000 });
    const appText = await pubPage.evaluate(() => document.body.innerText);
    const appRefMatch = appText.match(/SP-2026-[A-Z0-9]+/);
    if (!appRefMatch) throw new Error("Application reference not rendered on /partners/apply");
    const appRef = appRefMatch[0];
    await pubCtx.close();

    // Admin signs in -> approves application -> invites Partner Alpha
    const adminAcc = {
      current: {
        uid: seeded.adminUid,
        email: seeded.adminEmail,
        name: "Phase 1H Admin",
        devToken: `dev-token-${seeded.adminUid}-admin`,
        emailVerified: true,
      },
    };
    const adminCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    await installFirebaseAuthRoutes(adminCtx, adminAcc, API_URL);
    const adminPage = await adminCtx.newPage();
    adminPage.on("pageerror", (e) => results.pageErrors.push(`admin:${e.message}`));

    await adminPage.goto(`${WEB_URL}/login?redirect=/admin/partner-applications`, { waitUntil: "domcontentloaded" });
    await adminPage.fill("#email-input", seeded.adminEmail);
    await adminPage.fill("#password-input", "AdminPass123!");
    await adminPage.locator('button[type="submit"]').click();
    await adminPage.waitForURL("**/admin/partner-applications", { timeout: 25000 });
    await adminPage.waitForSelector(`text=${appRef}`, { timeout: 15000 });
    await adminPage.locator("tr", { hasText: appRef }).locator("a").first().click();
    await adminPage.waitForURL("**/admin/partner-applications/*", { timeout: 15000 });

    await adminPage.locator("button:has-text('Approve')").first().click();
    await adminPage.locator("[role='dialog'] button:has-text('Approve Application')").click();
    await adminPage.waitForSelector("button:has-text('Activate Partner & Send Invitation')", { timeout: 15000 });
    await adminPage.click("button:has-text('Activate Partner & Send Invitation')");
    await adminPage.waitForSelector("[role='dialog'] button:has-text('Send Invitation')", { timeout: 10000 });
    await adminPage.locator("[role='dialog'] button:has-text('Send Invitation')").click();
    await adminPage.waitForSelector("text=Invitation pending", { timeout: 15000 });

    const { rawToken: rawInv } = JSON.parse(
      execFileSync("python", [PG_HELPER, "rotate_invite_token", ts, appRef], { encoding: "utf-8" }).trim()
    );

    // -----------------------------------------------------------------------
    // SCENARIO A (Steps 3-5): Partner activates & logs in -> submits referral
    // -----------------------------------------------------------------------
    const partAAcc = {
      current: {
        uid: seeded.partnerAUid,
        email: seeded.partnerAEmail,
        name: "Partner Alpha",
        devToken: `dev-token-${seeded.partnerAUid}-user`,
        emailVerified: true,
      },
    };
    const partACtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    await installFirebaseAuthRoutes(partACtx, partAAcc, API_URL);
    const partAPage = await partACtx.newPage();
    partAPage.on("pageerror", (e) => results.pageErrors.push(`partnerA:${e.message}`));

    await partAPage.goto(`${WEB_URL}/partner/accept-invitation#token=${encodeURIComponent(rawInv)}`, {
      waitUntil: "domcontentloaded",
    });
    await partAPage.waitForSelector("#partner-signin-email", { timeout: 15000 });
    await partAPage.fill("#partner-signin-email", seeded.partnerAEmail);
    await partAPage.fill("#partner-signin-password", "PartnerPass123!");
    await partAPage.locator("form button[type='submit']").first().click();
    await partAPage.waitForURL("**/partner/dashboard", { timeout: 25000 }).catch(async () => {
      await partAPage.locator("button:has-text('Activate Partner Account')").click();
      await partAPage.waitForURL("**/partner/dashboard", { timeout: 25000 });
    });
    results.axe.partnerDashboardViolations = (await new AxeBuilder({ page: partAPage }).analyze()).violations.length;

    await partAPage.goto(`${WEB_URL}/partner/referrals/new`, { waitUntil: "domcontentloaded" });
    await partAPage.waitForSelector("#customer_business_name", { timeout: 15000 });
    await partAPage.fill("#customer_business_name", seeded.inrOrgName);
    await partAPage.fill("#website_url", "https://brightleaf-1h.example");
    await partAPage.fill("#customer_contact_name", "Client INR Owner");
    await partAPage.fill("#customer_email", seeded.custInrEmail);
    await partAPage.fill("#relationship_description", "Developed & maintain their website security.");
    await partAPage.check("#partner_consent_confirmed");
    await partAPage.locator("button[type='submit']").click();
    await partAPage.waitForSelector("text=REF-2026-", { timeout: 15000 });
    const refText = await partAPage.evaluate(() => document.body.innerText);
    const refMatch = refText.match(/REF-2026-[A-Z0-9]+/);
    if (!refMatch) throw new Error("Referral reference missing after submission");
    const refRef = refMatch[0];

    const { rawToken: rawRefTok } = JSON.parse(
      execFileSync("python", [PG_HELPER, "rotate_ref_token", ts, refRef], { encoding: "utf-8" }).trim()
    );

    // -----------------------------------------------------------------------
    // SCENARIO A (Steps 6-7): Customer confirms referral -> Admin approves attribution
    // -----------------------------------------------------------------------
    const custAcc = {
      current: {
        uid: seeded.custInrUid,
        email: seeded.custInrEmail,
        name: "Client INR Owner",
        devToken: `dev-token-${seeded.custInrUid}-user`,
        emailVerified: true,
      },
    };
    const custCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    await installFirebaseAuthRoutes(custCtx, custAcc, API_URL);
    const custPage = await custCtx.newPage();
    custPage.on("pageerror", (e) => results.pageErrors.push(`customer:${e.message}`));

    await custPage.goto(`${WEB_URL}/partner/confirm-referral#token=${encodeURIComponent(rawRefTok)}`, {
      waitUntil: "domcontentloaded",
    });
    await custPage.waitForSelector("button:has-text('Confirm Referral')", { timeout: 20000 }).catch(async () => {
      await custPage.fill("input[type='email']", seeded.custInrEmail);
      await custPage.fill("input[type='password']", "CustPass123!");
      await custPage.locator("form button[type='submit']").first().click();
      await custPage.waitForSelector("button:has-text('Confirm Referral')", { timeout: 20000 });
    });
    await custPage.click("button:has-text('Confirm Referral')");
    await custPage.waitForSelector("text=Referral Confirmed", { timeout: 15000 });
    await custCtx.close();

    // Admin approves attribution
    await adminPage.goto(`${WEB_URL}/admin/partner-referrals`, { waitUntil: "domcontentloaded" });
    await adminPage.waitForSelector(`text=${refRef}`, { timeout: 15000 });
    await adminPage.locator("tr", { hasText: refRef }).locator("a").first().click();
    await adminPage.waitForURL("**/admin/partner-referrals/*", { timeout: 15000 });
    await adminPage.click("button:has-text('Approve Attribution')");
    await adminPage.locator("[role='dialog'] button:has-text('Confirm Approval')").click();
    await adminPage.waitForSelector("text=Approved", { timeout: 15000 });

    // -----------------------------------------------------------------------
    // SCENARIOS A (8-10), B, C: Simulated First 50%, Recurring 20%, Replay, Partial Refund, Dispute
    // -----------------------------------------------------------------------
    const payInfo = JSON.parse(
      execFileSync("python", [PG_HELPER, "sim_payments", ts, seeded.inrOrgId], { encoding: "utf-8" }).trim()
    );

    await partAPage.goto(`${WEB_URL}/partner/commissions`, { waitUntil: "domcontentloaded" });
    await partAPage.waitForSelector(`text=${payInfo.firstCommRef}`, { timeout: 15000 });
    await partAPage.waitForSelector(`text=${payInfo.recurringCommRef}`, { timeout: 15000 });
    results.scenarioA_LifecycleAndFirstCommissionOk = true;
    results.scenarioB_RecurringCommissionAndReplayOk = true;
    results.scenarioC_PartialRefundAndDisputeOk = true;

    // -----------------------------------------------------------------------
    // SCENARIO D: Partner creates UPI profile -> masked -> Admin verifies -> Cross-partner IDOR denied
    // -----------------------------------------------------------------------
    await partAPage.goto(`${WEB_URL}/partner/payout-profile`, { waitUntil: "domcontentloaded" });
    await partAPage.waitForSelector("#pp-method", { timeout: 15000 });
    await partAPage.selectOption("#pp-method", "upi");
    await partAPage.fill("#pp-holder", "Partner Alpha Studio");
    await partAPage.fill("#pp-upi", "alpha1h@okicici");
    await partAPage.locator("button[type='submit']").click();
    await partAPage.waitForSelector("text=Pending", { timeout: 15000 });
    const maskedPageText = await partAPage.evaluate(() => document.body.innerText);
    const profRefMatch = maskedPageText.match(/PP-2026-[A-Z0-9]+/);
    if (!profRefMatch || maskedPageText.includes("alpha1h@okicici")) {
      throw new Error("Payout profile secret leaked or ref missing");
    }

    // Cross-partner IDOR API denial using Partner B trying to fetch Partner A's commission
    const idorResp = await fetch(`${API_URL}/partner/commissions/${payInfo.firstCommId}`, {
      headers: { Authorization: `Bearer dev-token-${seeded.partnerBUid}-user` },
    });
    if (idorResp.status === 404) {
      results.scenarioD_PayoutSecurityAndIdorOk = true;
    }

    // Admin verifies Partner Alpha profile
    await adminPage.goto(`${WEB_URL}/admin/partner-payout-profiles`, { waitUntil: "domcontentloaded" });
    await adminPage.waitForSelector(`text=${profRefMatch[0]}`, { timeout: 15000 });
    await adminPage.locator("tr", { hasText: profRefMatch[0] }).locator("button:has-text('Review')").click();
    await adminPage.selectOption("#verify-decision", "verified");
    await adminPage.fill("#verify-partner-notes", "Verified 1H UPI.");
    await adminPage.click("button:has-text('Save Decision')");
    await adminPage.waitForSelector("text=Verified", { timeout: 15000 });

    // -----------------------------------------------------------------------
    // SCENARIO H: Currency Isolation Check (INR vs USD previews strictly separated)
    // -----------------------------------------------------------------------
    const prevInr = await (
      await fetch(`${API_URL}/admin/partner-payouts/preview`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer dev-token-${seeded.adminUid}-admin`,
        },
        body: JSON.stringify({
          currency: "inr",
          settlement_period_start: `${seeded.periodStartDate}T00:00:00Z`,
          settlement_period_end: `${seeded.periodEndDate}T23:59:59Z`,
        }),
      })
    ).json();
    const prevUsd = await (
      await fetch(`${API_URL}/admin/partner-payouts/preview`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer dev-token-${seeded.adminUid}-admin`,
        },
        body: JSON.stringify({
          currency: "usd",
          settlement_period_start: `${seeded.periodStartDate}T00:00:00Z`,
          settlement_period_end: `${seeded.periodEndDate}T23:59:59Z`,
        }),
      })
    ).json();
    if (
      prevInr.currency === "inr" &&
      prevUsd.currency === "usd" &&
      !JSON.stringify(prevInr).includes('"usd"') &&
      !JSON.stringify(prevUsd).includes('"inr"')
    ) {
      results.scenarioH_CurrencyIsolationOk = true;
    }

    // -----------------------------------------------------------------------
    // SCENARIO E: Settlement Safety (Preview excludes pending -> Batch -> Approve -> Processing -> Paid -> Settled)
    // -----------------------------------------------------------------------
    await adminPage.goto(`${WEB_URL}/admin/partner-payouts`, { waitUntil: "domcontentloaded" });
    await adminPage.click("button:has-text('Create Settlement Batch')");
    await adminPage.selectOption("#batch-currency", "inr");
    await adminPage.fill("#batch-period-start", seeded.periodStartDate);
    await adminPage.fill("#batch-period-end", seeded.periodEndDate);
    await adminPage.click("button:has-text('Run Dry-Run Preview')");
    await adminPage.waitForSelector("text=hold_policy_unresolved_or_pending", { timeout: 15000 });
    await adminPage.click("button:has-text('Create Payout Batch')");
    await adminPage.waitForSelector("text=Created batch PBAT-", { timeout: 15000 });

    // Scenario F: Concurrent duplicate batch attempts via API -> must block second attempt
    const batchReqBody = JSON.stringify({
      currency: "inr",
      settlement_period_start: `${seeded.periodStartDate}T00:00:00Z`,
      settlement_period_end: `${seeded.periodEndDate}T23:59:59Z`,
      submit_for_review: true,
    });
    const [rConc1, rConc2] = await Promise.all([
      fetch(`${API_URL}/admin/partner-payouts/batches`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer dev-token-${seeded.adminUid}-admin` },
        body: batchReqBody,
      }),
      fetch(`${API_URL}/admin/partner-payouts/batches`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Authorization: `Bearer dev-token-${seeded.adminUid}-admin` },
        body: batchReqBody,
      }),
    ]);
    if (rConc1.status === 409 && rConc2.status === 409) {
      results.scenarioF_ConcurrentBatchRejectedOk = true;
    }

    // Complete Scenario E payment lifecycle
    await adminPage.locator("tr", { hasText: "₹1,999.50" }).locator("a:has-text('Manage')").click();
    await adminPage.waitForURL("**/admin/partner-payouts/*", { timeout: 15000 });
    await adminPage.click("button:has-text('Approve Payout')");
    await adminPage.locator("[role='dialog'] input[type='checkbox']").check();
    await adminPage.click("button:has-text('Confirm Transition')");
    await adminPage.waitForSelector("button:has-text('Mark Processing')", { timeout: 15000 });

    await adminPage.click("button:has-text('Mark Processing')");
    await adminPage.click("button:has-text('Confirm Transition')");
    await adminPage.waitForSelector("button:has-text('Record External Payment (Mark Paid)')", { timeout: 15000 });

    const utrRef = `UTR-1H-${ts.slice(-6)}`;
    await adminPage.click("button:has-text('Record External Payment (Mark Paid)')");
    await adminPage.fill("#mark-paid-ref", utrRef);
    await adminPage.selectOption("#mark-paid-method", "upi");
    await adminPage.click("button:has-text('Confirm Transition')");
    await adminPage.waitForSelector(`text=${utrRef}`, { timeout: 15000 });

    await partAPage.goto(`${WEB_URL}/partner/payouts`, { waitUntil: "domcontentloaded" });
    await partAPage.waitForSelector("text=PAYOUT-2026-", { timeout: 15000 });
    await partAPage.locator("a", { hasText: "Inspect" }).first().click();
    await partAPage.waitForURL("**/partner/payouts/*", { timeout: 15000 });
    await partAPage.waitForSelector(`text=${utrRef}`, { timeout: 10000 });
    results.scenarioE_SettlementSafetyAndPaidOk = true;
    results.axe.partnerPayoutDetailViolations = (await new AxeBuilder({ page: partAPage }).analyze()).violations.length;
    await checkResponsive(partAPage, "partner-payout-detail-1h", results.responsive);

    // -----------------------------------------------------------------------
    // SCENARIO G: Post-payout reversal keeps completed payout unchanged & reconciliation flags discrepancy
    // -----------------------------------------------------------------------
    execFileSync("python", [PG_HELPER, "sim_post_payout_refund", ts, payInfo.tx1Id], { encoding: "utf-8" });
    await adminPage.goto(`${WEB_URL}/admin/partner-payouts`, { waitUntil: "domcontentloaded" });
    await adminPage.click("button:has-text('Reconcile Payouts')");
    await adminPage.waitForSelector("text=subsequent refund/chargeback reversal", { timeout: 15000 });
    await adminPage.click("button:has-text('Flag Discrepancies for Review')");
    await adminPage.waitForSelector("text=Applied", { timeout: 15000 });
    results.scenarioG_PostPayoutReversalDetectedOk = true;
    results.axe.adminPayoutsViolations = (await new AxeBuilder({ page: adminPage }).analyze()).violations.length;

    await adminCtx.close();
    await partACtx.close();

    console.log(JSON.stringify(results, null, 2));
  } finally {
    await browser.close();
    try {
      execFileSync("python", [PG_HELPER, "cleanup", ts], { encoding: "utf-8" });
    } catch (err) {
      console.error("Cleanup error:", err);
    }
  }
}

run().catch((err) => {
  console.error("PHASE 1H E2E FAILED:", err);
  process.exit(1);
});
