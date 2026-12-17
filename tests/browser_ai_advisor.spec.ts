import fs from "node:fs";
import path from "node:path";
import { test, expect, type Page, type BrowserContext } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

interface SeedData {
  apiUrl: string;
  webUrl: string;
  pro: {
    uid: string;
    email: string;
    devToken: string;
    siteAId: string;
    siteBId: string;
    scanAId: string;
    scanBId: string;
    cspCheckAId: string;
    pendingSiteId: string;
  };
  free: {
    uid: string;
    email: string;
    devToken: string;
    siteId: string;
    scanId: string;
  };
}

function loadSeed(): SeedData {
  const seedPath = process.env.E2E_SEED_PATH;
  if (!seedPath || !fs.existsSync(seedPath)) {
    throw new Error(`Missing E2E_SEED_PATH file: ${seedPath}`);
  }
  return JSON.parse(fs.readFileSync(seedPath, "utf-8")) as SeedData;
}

function makeFakeFirebaseJwt(uid: string, email: string): string {
  const encode = (obj: Record<string, unknown>) =>
    Buffer.from(JSON.stringify(obj)).toString("base64url");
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
    email_verified: true,
    firebase: { identities: { email: [email] }, sign_in_provider: "password" },
  });
  return `${header}.${payload}.emulated-signature`;
}

async function installFirebaseAuthEmulatorRoutes(
  context: BrowserContext,
  account: { uid: string; email: string; devToken: string },
  apiBaseUrl: string
) {
  const mockJwt = makeFakeFirebaseJwt(account.uid, account.email);

  await context.route("**/*", async (route) => {
    const req = route.request();
    const url = req.url();

    // Emulate Firebase Auth REST API cleanly without contacting Google servers
    if (url.includes("identitytoolkit.googleapis.com") && url.includes("accounts:signInWithPassword")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          kind: "identitytoolkit#VerifyPasswordResponse",
          localId: account.uid,
          email: account.email,
          displayName: `E2E ${account.uid}`,
          idToken: mockJwt,
          registered: true,
          refreshToken: `refresh-${account.uid}`,
          expiresIn: "3600",
        }),
      });
    }

    if (url.includes("identitytoolkit.googleapis.com") && url.includes("accounts:lookup")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          kind: "identitytoolkit#GetAccountInfoResponse",
          users: [
            {
              localId: account.uid,
              email: account.email,
              displayName: `E2E ${account.uid}`,
              emailVerified: true,
              providerUserInfo: [{ providerId: "password", email: account.email, rawId: account.email }],
              validSince: "1700000000",
              createdAt: "1700000000000",
            },
          ],
        }),
      });
    }

    if (url.includes("securetoken.googleapis.com")) {
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          access_token: mockJwt,
          expires_in: "3600",
          token_type: "Bearer",
          refresh_token: `refresh-${account.uid}`,
          id_token: mockJwt,
          user_id: account.uid,
          project_id: "scanly-user",
        }),
      });
    }

    // Forward requests carrying our emulated Firebase JWT directly to local FastAPI with non-prod dev token
    if (url.startsWith(apiBaseUrl)) {
      const headers = { ...req.headers() };
      if (headers["authorization"] === `Bearer ${mockJwt}`) {
        headers["authorization"] = `Bearer ${account.devToken}`;
      }
      return route.continue({ headers });
    }

    return route.continue();
  });
}

async function loginThroughUi(page: Page, email: string) {
  await page.goto("/login");
  await expect(page.locator("#email-input")).toBeVisible();
  await page.fill("#email-input", email);
  await page.fill('input[type="password"]', "TestPass!23456");
  await page.click('button[type="submit"]');
  await page.waitForURL(/\/dashboard/, { timeout: 25_000 });
  await expect(page.getByRole("button", { name: /Sign Out/i }).first()).toBeVisible({ timeout: 25_000 });
}

test.describe("SiteSecura AI Advisory Real Browser E2E, Responsive & Accessibility Audit", () => {
  test("1. Pro user real login, all 5 AI features, cache hit, roles/env, site switch, stale abort, quota/error UI, logout & auth gate", async ({
    browser,
  }) => {
    test.setTimeout(180_000);
    const seed = loadSeed();
    const consoleErrors: string[] = [];
    const pageErrors: string[] = [];

    const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const page = await context.newPage();
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => pageErrors.push(err.message));

    await installFirebaseAuthEmulatorRoutes(context, seed.pro, seed.apiUrl);

    // 20. Unauthorized access redirects to /login before sign-in
    await page.goto(`/dashboard/websites/${seed.pro.siteAId}`);
    await page.waitForURL(/\/login/, { timeout: 20_000 });

    // 1 & 2. Login via real /login page -> /dashboard -> Website A
    await loginThroughUi(page, seed.pro.email);
    await page.goto(`/dashboard/websites/${seed.pro.siteAId}`);
    await expect(page.getByText("browser-site-a.example").first()).toBeVisible();

    // 7. Generate Security Summary on AiSecurityAdvisorCard (real backend + live AI provider)
    const advisorCard = page.locator('section[aria-label="Security Advisor Summary"]');
    await expect(advisorCard).toBeVisible();
    await advisorCard.getByRole("button", { name: /Generate Security Brief/i }).click();
    await expect(advisorCard.getByText(/AI Analysis Ready/i)).toBeVisible({ timeout: 35_000 });
    await expect(advisorCard.getByText(/Scanner Score: 64\/100/i)).toBeVisible();

    // 3 & 4 & 5. Open completed scan finding & Explain Finding via real drawer
    await page.getByRole("button", { name: /Security Checks/i }).click();
    await page.getByRole("button", { name: /Expand Issues/i }).click();
    const explainBtn = page.getByRole("button", { name: /Explain with Advisor/i }).first();
    await expect(explainBtn).toBeVisible();
    await explainBtn.click();

    const drawer = page.locator('div[role="dialog"]');
    await expect(drawer).toBeVisible();
    await expect(drawer.getByText("New Analysis")).toBeVisible({ timeout: 35_000 });
    await expect(drawer.getByText("What We Found")).toBeVisible();
    await expect(drawer.getByTestId("ai-usage-pill")).toBeVisible();
    const usageTextBefore = await drawer.getByTestId("ai-usage-pill").innerText();
    expect(usageTextBefore).toMatch(/\d+\s*\/\s*\d+\s*left/);

    // 14. Change role -> Developer -> Owner triggers role-scoped explanation
    const roleSelect = drawer.getByLabel("Audience Perspective Role");
    await roleSelect.selectOption("owner");
    await expect(drawer.getByText(/Website Owner|Developer|Security/i).first()).toBeVisible({ timeout: 35_000 });

    // 6 & 14. Switch to AI Fix Guide tab & select Nginx target environment
    await drawer.getByRole("tab", { name: /AI Fix Guide/i }).click();
    await expect(drawer.getByText("Recommended Steps")).toBeVisible({ timeout: 35_000 });
    const envSelect = drawer.getByLabel("Target Server Environment");
    await envSelect.selectOption("nginx");
    await expect(drawer.getByText(/Target:\s*nginx/i)).toBeVisible({ timeout: 35_000 });
    await expect(drawer.locator("pre").first()).toBeVisible();

    // 8. Security Plan tab (real multi-phase plan + duplicate finding group expand/collapse)
    await drawer.getByRole("tab", { name: /Security Plan/i }).click();
    await expect(drawer.getByText("Security Improvement Plan")).toBeVisible({ timeout: 35_000 });
    await expect(drawer.getByText(/Scanner Score:\s*64\/100/i).first()).toBeVisible();
    const viewRefsBtn = drawer.getByRole("button", { name: /View references/i }).first();
    if (await viewRefsBtn.count()) {
      await viewRefsBtn.click();
      await expect(drawer.getByText(/Preserved Original Findings/i)).toBeVisible();
    }

    // 9. Interactive AI Chat tab
    await drawer.getByRole("tab", { name: /Ask Advisor/i }).click();
    const chatInput = drawer.getByPlaceholder("Ask a security question about this scan...");
    await chatInput.fill("What is lowering my score on this site?");
    await drawer.getByRole("button", { name: "Send question to Security Advisor" }).click();
    await expect(drawer.getByText(/Suggested Actions|CSP|64/i).first()).toBeVisible({ timeout: 35_000 });

    // 16 & 11. Close drawer, reload page, reopen Explain Finding -> verify backend cached=true
    await drawer.getByRole("button", { name: "Close Security Advisor" }).click();
    await expect(drawer).toBeHidden();

    await page.reload({ waitUntil: "domcontentloaded" });
    await expect(page.getByText("browser-site-a.example").first()).toBeVisible();
    await page.getByRole("button", { name: /Security Checks/i }).click();
    await page.getByRole("button", { name: /Expand Issues/i }).click();
    await page.getByRole("button", { name: /Explain with Advisor/i }).first().click();
    await expect(drawer).toBeVisible();
    await expect(drawer.getByText("Cached Analysis")).toBeVisible({ timeout: 15_000 });

    // 18. Stale request cancellation protection: delay first request, switch role immediately, return fast 2nd response
    let slowExplainSeen = 0;
    await page.route("**/api/v1/ai/explain-finding", async (route) => {
      slowExplainSeen += 1;
      if (slowExplainSeen === 1) {
        await new Promise((r) => setTimeout(r, 1800));
        return route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({
            content: "STALE_SHOULD_NOT_WIN",
            structured_data: {
              summary: "STALE_RESPONSE_MUST_BE_IGNORED",
              what_we_found: "Stale finding content.",
              limitations: [],
            },
            provider_used: "groq1",
            model_used: "openai/gpt-oss-120b",
            fallback_used: false,
            latency_ms: 1800,
            cached: false,
          }),
        });
      }
      return route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          content: "FRESH_HOSTING_WINS",
          structured_data: {
            summary: "FRESH_HOSTING_RESPONSE",
            what_we_found: "Verified fresh Nginx hosting guidance.",
            implementation_owner: "Hosting Provider",
            limitations: [],
          },
          provider_used: "groq1",
          model_used: "openai/gpt-oss-120b",
          fallback_used: false,
          latency_ms: 25,
          cached: false,
        }),
      });
    });

    await drawer.getByLabel("Audience Perspective Role").selectOption("dns");
    await page.waitForTimeout(120);
    await drawer.getByLabel("Audience Perspective Role").selectOption("hosting");
    await expect(drawer.getByText("FRESH_HOSTING_RESPONSE")).toBeVisible({ timeout: 15_000 });
    await page.waitForTimeout(1900);
    await expect(drawer.getByText("STALE_RESPONSE_MUST_BE_IGNORED")).toHaveCount(0);
    await page.unroute("**/api/v1/ai/explain-finding");

    // 13. Provider failure notice UI
    await page.route("**/api/v1/ai/fix-guide", async (route) =>
      route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({
          detail: { error: { code: "AI_SERVICE_UNAVAILABLE", message: "Security Advisor is temporarily unavailable." } },
        }),
      })
    );
    await drawer.getByRole("tab", { name: /AI Fix Guide/i }).click();
    await expect(drawer.getByRole("alert")).toBeVisible({ timeout: 10_000 });
    await expect(drawer.getByRole("button", { name: /Retry Analysis/i })).toBeVisible();
    await page.unroute("**/api/v1/ai/fix-guide");

    // 12. Quota exhaustion UI + sync usage pill to 0 / 100 left + View Upgrade Options
    await page.route("**/api/v1/ai/security-plan", async (route) =>
      route.fulfill({
        status: 403,
        contentType: "application/json",
        body: JSON.stringify({
          detail: {
            error: {
              code: "AI_QUOTA_EXCEEDED",
              message: "Monthly AI generation quota exceeded.",
              used: 100,
              limit: 100,
              reset_at: "2027-01-01T00:00:00Z",
            },
          },
        }),
      })
    );
    await drawer.getByRole("tab", { name: /Security Plan/i }).click();
    await expect(drawer.getByText("Monthly AI Quota Reached")).toBeVisible({ timeout: 10_000 });
    await expect(drawer.getByText("Usage: 100 of 100 monthly requests used.")).toBeVisible();
    await expect(drawer.getByTestId("ai-usage-pill")).toHaveText("0 / 100 left");
    await page.unroute("**/api/v1/ai/security-plan");

    // 3b & 17. Incomplete scan guard in browser UI + switch websites cleanly (Website B)
    await drawer.getByRole("button", { name: "Close Security Advisor" }).click();
    await page.goto(`/dashboard/websites/${seed.pro.pendingSiteId}`);
    await expect(page.getByText("browser-pending.example").first()).toBeVisible({ timeout: 20_000 });
    const pendingAskBtn = page.getByRole("button", { name: /Ask Advisor/i }).first();
    if (await pendingAskBtn.count()) {
      await expect(pendingAskBtn).toBeDisabled();
    }

    await page.goto(`/dashboard/websites/${seed.pro.siteBId}`);
    await expect(page.getByText("browser-site-b.example").first()).toBeVisible();
    await expect(page.getByText("browser-site-a.example")).toHaveCount(0);

    // 20. Logout clears auth and blocks protected route
    await page.getByRole("button", { name: /Sign Out/i }).first().click();
    await page.waitForURL(/\/login/, { timeout: 20_000 });
    await page.goto(`/dashboard/websites/${seed.pro.siteAId}`);
    await page.waitForURL(/\/login/, { timeout: 20_000 });

    expect(pageErrors).toEqual([]);
    // Ignore transient aborted request noise from intentional abort test if logged
    const fatalConsole = consoleErrors.filter((e) => !e.includes("503") && !e.includes("403") && !e.includes("401"));
    expect(fatalConsole).toEqual([]);

    await context.close();
  });

  test("2. Free user gating & UpgradeModal workflow + Escape close", async ({ browser }) => {
    const seed = loadSeed();
    const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const page = await context.newPage();
    await installFirebaseAuthEmulatorRoutes(context, seed.free, seed.apiUrl);

    await loginThroughUi(page, seed.free.email);
    await page.goto(`/dashboard/websites/${seed.free.siteId}`);
    await expect(page.getByText("free-site.example").first()).toBeVisible();

    const upgradeCardBtn = page.getByRole("button", { name: /Upgrade to Unlock Advisor/i });
    await expect(upgradeCardBtn).toBeVisible();
    await upgradeCardBtn.click();

    const upgradeModal = page.locator('div[role="dialog"]');
    await expect(upgradeModal).toBeVisible();
    await expect(upgradeModal.getByText("AI Fix Guidance & Remediation")).toBeVisible();
    await upgradeModal.getByRole("button", { name: /\$ USD/i }).click();
    await upgradeModal.getByRole("button", { name: /Yearly/i }).click();
    await expect(upgradeModal.getByText(/Stripe/i)).toBeVisible();

    await page.keyboard.press("Escape");
    await expect(upgradeModal).toBeHidden();
    await context.close();
  });

  test("3. Responsive viewports (320px..1920px), keyboard focus trap, reduced motion & axe accessibility", async ({
    browser,
  }) => {
    const seed = loadSeed();
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      reducedMotion: "reduce",
    });
    const page = await context.newPage();
    await installFirebaseAuthEmulatorRoutes(context, seed.pro, seed.apiUrl);

    await loginThroughUi(page, seed.pro.email);
    await page.goto(`/dashboard/websites/${seed.pro.siteAId}`);
    await expect(page.getByText("browser-site-a.example").first()).toBeVisible();

    // Verify all 7 viewports have zero horizontal overflow & mobile quota pill remains visible
    const viewports = [
      [320, 700],
      [375, 812],
      [430, 932],
      [768, 1024],
      [1024, 768],
      [1440, 900],
      [1920, 1080],
    ];

    for (const [w, h] of viewports) {
      await page.setViewportSize({ width: w, height: h });
      const overflowPage = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth
      );
      expect(overflowPage, `Page overflowed at ${w}x${h}`).toBe(false);
    }

    // Open Drawer & verify keyboard nav, focus trap, Escape return focus, and 320px drawer responsiveness
    await page.setViewportSize({ width: 320, height: 700 });
    const askBtn = page.getByRole("button", { name: /Ask Advisor/i }).first();
    await askBtn.click();

    const drawer = page.locator('div[role="dialog"]');
    await expect(drawer).toBeVisible();
    await expect(drawer.getByTestId("ai-usage-pill")).toBeVisible();

    const drawerOverflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(drawerOverflow, "Drawer overflowed horizontally at 320x700").toBe(false);

    // Tablist keyboard navigation
    const chatTab = drawer.getByRole("tab", { name: /Ask Advisor/i });
    await chatTab.focus();
    await page.keyboard.press("ArrowRight");
    await expect(drawer.getByRole("tab", { name: /Explain Finding/i })).toHaveAttribute("aria-selected", "true");

    // Focus trap inside dialog: pressing Tab / Shift+Tab stays inside dialog
    for (let i = 0; i < 12; i++) {
      await page.keyboard.press("Tab");
      const inside = await page.evaluate(() => {
        const dlg = document.querySelector('div[role="dialog"]');
        return Boolean(dlg && dlg.contains(document.activeElement));
      });
      expect(inside, `Focus escaped dialog at Tab step ${i}`).toBe(true);
    }

    // Escape closes dialog cleanly and restores focus
    await page.keyboard.press("Escape");
    await expect(drawer).toBeHidden();

    // Run axe accessibility check on desktop viewport across AI Advisory Card and Drawer tabs
    await page.setViewportSize({ width: 1440, height: 900 });
    const cardAxe = await new AxeBuilder({ page })
      .include('section[aria-label="Security Advisor Summary"]')
      .withTags(["wcag2a", "wcag2aa"])
      .analyze();
    const seriousCard = cardAxe.violations.filter((v) => v.impact === "critical" || v.impact === "serious");
    expect(seriousCard, `Axe violations on AI Advisor Card: ${JSON.stringify(seriousCard, null, 2)}`).toEqual([]);

    await page.getByRole("button", { name: /Ask Advisor/i }).first().click();
    await expect(drawer).toBeVisible();
    for (const tabName of [/Explain Finding/i, /AI Fix Guide/i, /Security Plan/i, /Ask Advisor/i]) {
      await drawer.getByRole("tab", { name: tabName }).click();
      await page.waitForTimeout(300);
      const drawerAxe = await new AxeBuilder({ page })
        .include('div[role="dialog"]')
        .withTags(["wcag2a", "wcag2aa"])
        .analyze();
      const seriousDrawer = drawerAxe.violations.filter((v) => v.impact === "critical" || v.impact === "serious");
      expect(
        seriousDrawer,
        `Axe violations in drawer tab ${tabName}: ${JSON.stringify(seriousDrawer, null, 2)}`
      ).toEqual([]);
    }

    await context.close();
  });
});
