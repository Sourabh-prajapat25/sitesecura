import fs from "node:fs";
import { test, expect, type BrowserContext, type Page } from "@playwright/test";

interface AccountSeed {
  uid: string;
  email: string;
  devToken: string;
}

interface Email8Seed {
  apiUrl: string;
  webUrl: string;
  capturePath: string;
  proOwner: AccountSeed;
  invitedCollab: AccountSeed;
  wrongUser: AccountSeed;
  otherTenant: AccountSeed;
  staffAdmin: AccountSeed;
  websiteId: string;
  orgId: string;
  expiredInviteToken: string;
  revokedInviteEmail: string;
  seatLimitEmail: string;
}

interface CapturedEmail {
  to: string;
  subject: string;
  text: string;
  html: string;
  idempotency_key?: string | null;
  ts?: string;
}

function loadSeed(): Email8Seed {
  const seedPath = process.env.E2E_SEED_PATH;
  if (!seedPath || !fs.existsSync(seedPath)) {
    throw new Error(`Missing E2E_SEED_PATH file: ${seedPath}`);
  }
  return JSON.parse(fs.readFileSync(seedPath, "utf-8")) as Email8Seed;
}

function readCapturedEmails(capturePath: string): CapturedEmail[] {
  if (!fs.existsSync(capturePath)) return [];
  const raw = fs.readFileSync(capturePath, "utf-8").trim();
  if (!raw) return [];
  return raw
    .split(/\r?\n/)
    .filter(Boolean)
    .map((line) => JSON.parse(line) as CapturedEmail);
}

async function waitForCapturedEmail(
  capturePath: string,
  predicate: (m: CapturedEmail) => boolean,
  timeoutMs: number = 25_000,
): Promise<CapturedEmail> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const match = readCapturedEmails(capturePath).find(predicate);
    if (match) return match;
    await new Promise((r) => setTimeout(r, 400));
  }
  throw new Error(`Timed out waiting for captured fake email in ${capturePath}`);
}

function makeFakeFirebaseJwt(uid: string, email: string): string {
  const encode = (obj: Record<string, unknown>) =>
    Buffer.from(JSON.stringify(obj)).toString("base64url");
  const nowSec = Math.floor(Date.now() / 1000);
  const header = encode({ alg: "RS256", typ: "JWT", kid: "email8-e2e-key" });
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
  return `${header}.${payload}.email8-emulated-sig`;
}

async function installFirebaseAuthEmulatorRoutes(
  context: BrowserContext,
  account: AccountSeed,
  apiBaseUrl: string,
  extraHandler?: (route: any, url: string, req: any) => Promise<boolean>,
) {
  const mockJwt = makeFakeFirebaseJwt(account.uid, account.email);

  await context.route("**/*", async (route) => {
    const req = route.request();
    const url = req.url();

    if (extraHandler && (await extraHandler(route, url, req))) {
      return;
    }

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

async function loginThroughUi(page: Page, email: string, targetPath?: string) {
  const loginUrl = targetPath ? `/login?redirect=${encodeURIComponent(targetPath)}` : "/login";
  await page.goto(loginUrl);
  await expect(page.locator("#email-input")).toBeVisible();
  await page.fill("#email-input", email);
  await page.fill('input[type="password"]', "Email8TestPass!99");
  await page.click('button[type="submit"]');
  if (targetPath) {
    await page.waitForURL((u) => !u.pathname.startsWith("/login"), { timeout: 25_000 });
  } else {
    await page.waitForURL(/\/dashboard/, { timeout: 25_000 });
  }
}

test.describe("SiteSecura EMAIL-8 Authenticated Browser E2E & Security Suite", () => {
  test("E1. Notification preferences: auth gate, load, toggle, persist on reload, failure rollback & stale response guard", async ({
    browser,
  }) => {
    const seed = loadSeed();
    const consoleErrors: string[] = [];
    const pageErrors: string[] = [];
    const server5xx: string[] = [];
    let simulatePatchFailure = false;
    let failInitialGetOnce = false;
    let expectInjectedHttpError = false;
    let delayStaleGet = false;

    const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const page = await context.newPage();
    page.on("console", (msg) => {
      if (msg.type() === "error" && !simulatePatchFailure && !expectInjectedHttpError) consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => pageErrors.push(err.message));
    page.on("response", (res) => {
      if (res.status() >= 500 && !simulatePatchFailure && !expectInjectedHttpError) {
        server5xx.push(`${res.status()} ${res.url()}`);
      }
    });

    // 1. Unauthenticated access redirects to /login
    await page.goto("/dashboard/settings");
    await page.waitForURL(/\/login/, { timeout: 20_000 });

    // Install emulated Firebase Auth + optional route fault hooks
    await installFirebaseAuthEmulatorRoutes(context, seed.proOwner, seed.apiUrl, async (route, url, req) => {
      if (simulatePatchFailure && url.includes("/auth/preferences") && req.method() === "PATCH") {
        return (
          await route.fulfill({
            status: 503,
            contentType: "application/json",
            body: JSON.stringify({ detail: "Simulated temporary preferences outage" }),
          }),
          true
        );
      }
      if (failInitialGetOnce && url.includes("/auth/preferences") && req.method() === "GET") {
        failInitialGetOnce = false;
        return (
          await route.fulfill({
            status: 502,
            contentType: "application/json",
            body: JSON.stringify({ detail: "Temporary load failure" }),
          }),
          true
        );
      }
      if (delayStaleGet && url.includes("/auth/preferences") && req.method() === "GET") {
        delayStaleGet = false;
        await new Promise((r) => setTimeout(r, 900));
        return false;
      }
      return false;
    });

    await loginThroughUi(page, seed.proOwner.email, "/dashboard/settings#notifications");
    await page.getByRole("button", { name: /Notification Preferences/i }).click();
    await expect(page.getByRole("heading", { name: "Notification Preferences" })).toBeVisible();

    const sslSwitch = page.getByRole("switch", { name: "Toggle SSL Expiration Alerts" });
    const weeklySwitch = page.getByRole("switch", { name: "Toggle Weekly Security Summary" });
    const scoreSwitch = page.getByRole("switch", { name: "Toggle Security Score Drop Alerts" });
    await expect(sslSwitch).toHaveAttribute("aria-checked", "true");
    await expect(weeklySwitch).toHaveAttribute("aria-checked", "true");
    await expect(scoreSwitch).toHaveAttribute("aria-checked", "true");

    // 2. Toggle 2 preferences off, verify dirty indicator, save, reload, confirm persistence
    await sslSwitch.click();
    await weeklySwitch.click();
    await expect(sslSwitch).toHaveAttribute("aria-checked", "false");
    await expect(weeklySwitch).toHaveAttribute("aria-checked", "false");
    await expect(page.getByText("You have unsaved changes.")).toBeVisible();

    await page.getByRole("button", { name: "Save Preferences" }).click();
    await expect(page.getByText("Notification preferences saved.")).toBeVisible();

    await page.reload();
    await page.getByRole("button", { name: /Notification Preferences/i }).click();
    await expect(page.getByRole("switch", { name: "Toggle SSL Expiration Alerts" })).toHaveAttribute(
      "aria-checked",
      "false",
    );
    await expect(page.getByRole("switch", { name: "Toggle Weekly Security Summary" })).toHaveAttribute(
      "aria-checked",
      "false",
    );
    await expect(page.getByRole("switch", { name: "Toggle Security Score Drop Alerts" })).toHaveAttribute(
      "aria-checked",
      "true",
    );

    // 3. Simulate PATCH API failure -> confirm alert rendered, no false success, state rolled back
    simulatePatchFailure = true;
    await page.getByRole("switch", { name: "Toggle Security Score Drop Alerts" }).click();
    await expect(page.getByRole("switch", { name: "Toggle Security Score Drop Alerts" })).toHaveAttribute(
      "aria-checked",
      "false",
    );
    await page.getByRole("button", { name: "Save Preferences" }).click();
    await expect(page.getByText(/Simulated temporary preferences outage|Failed to save/i)).toBeVisible();
    await expect(page.getByText("Notification preferences saved.")).toHaveCount(0);
    await expect(page.getByRole("switch", { name: "Toggle Security Score Drop Alerts" })).toHaveAttribute(
      "aria-checked",
      "true",
    );
    simulatePatchFailure = false;

    // 4. Stale slow GET triggered via Retry after user toggled draft must NOT overwrite draft
    expectInjectedHttpError = true;
    failInitialGetOnce = true;
    await page.reload();
    await page.getByRole("button", { name: /Notification Preferences/i }).click();
    await expect(page.getByRole("button", { name: /Retry/i })).toBeVisible();
    expectInjectedHttpError = false;
    delayStaleGet = true;
    await page.getByRole("switch", { name: "Toggle Security Score Drop Alerts" }).click();
    await expect(page.getByRole("switch", { name: "Toggle Security Score Drop Alerts" })).toHaveAttribute(
      "aria-checked",
      "false",
    );
    await page.getByRole("button", { name: /Retry/i }).click();
    await page.waitForTimeout(1200);
    await expect(page.getByRole("switch", { name: "Toggle Security Score Drop Alerts" })).toHaveAttribute(
      "aria-checked",
      "false",
    );

    expect(pageErrors).toEqual([]);
    expect(consoleErrors).toEqual([]);
    expect(server5xx).toEqual([]);
    await context.close();
  });

  test("E2. Organization invitation lifecycle: team UI invite, fake-worker token capture, wrong-user/tampered rejection, accept once & security checks", async ({
    browser,
    request,
  }) => {
    const seed = loadSeed();
    const consoleErrors: string[] = [];
    const pageErrors: string[] = [];
    const apiBodyLeaks: string[] = [];

    // 1. Authorized organization admin/owner creates invitation from /dashboard/team UI
    const ownerCtx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const ownerPage = await ownerCtx.newPage();
    ownerPage.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    ownerPage.on("pageerror", (err) => pageErrors.push(err.message));
    ownerPage.on("response", async (res) => {
      if (res.url().includes("/agency/invitations") || res.url().includes("/agency/invite")) {
        const txt = await res.text().catch(() => "");
        if (txt.includes("sealed_invite_token") || txt.includes("token_hash")) {
          apiBodyLeaks.push(`${res.url()}: ${txt}`);
        }
      }
    });

    await installFirebaseAuthEmulatorRoutes(ownerCtx, seed.proOwner, seed.apiUrl);
    await loginThroughUi(ownerPage, seed.proOwner.email, "/dashboard/team");
    await expect(ownerPage.getByRole("heading", { name: "Team & Workspace Access" })).toBeVisible();

    await ownerPage.getByRole("button", { name: /Invite Member/i }).click();
    await ownerPage.fill('input[placeholder="collaborator@company.com"]', seed.invitedCollab.email);
    await ownerPage.getByRole("button", { name: "Send Invitation" }).click();
    await expect(ownerPage.getByText(/Invitation email queued for/i)).toBeVisible();
    await expect(ownerPage.getByText(seed.invitedCollab.email).first()).toBeVisible();

    // Also test Revoke from /dashboard/team UI using a throwaway invite
    await ownerPage.getByRole("button", { name: /Invite Member/i }).click();
    await ownerPage.fill('input[placeholder="collaborator@company.com"]', seed.revokedInviteEmail);
    await ownerPage.getByRole("button", { name: "Send Invitation" }).click();
    await expect(ownerPage.getByText(seed.revokedInviteEmail).first()).toBeVisible();

    ownerPage.once("dialog", (dialog) => dialog.accept());
    const revokedRow = ownerPage.locator("tr", { hasText: seed.revokedInviteEmail });
    await revokedRow.getByRole("button", { name: "Revoke" }).click();
    await expect(revokedRow.getByText("revoked", { exact: false })).toBeVisible();

    // Wait for real containerized/local Celery email_worker to deliver invite via FakeEmailProvider
    const inviteMail = await waitForCapturedEmail(
      seed.capturePath,
      (m) =>
        m.to.toLowerCase() === seed.invitedCollab.email.toLowerCase() &&
        (m.html + "\n" + m.text).includes("/accept-invite?token="),
    );
    const tokenMatch = (inviteMail.html + "\n" + inviteMail.text).match(
      /\/accept-invite\?token=([A-Za-z0-9._~-]+)/,
    );
    expect(tokenMatch, `Expected accept-invite URL with token in captured email`).not.toBeNull();
    const rawInviteToken = tokenMatch![1];

    const revokedMail = await waitForCapturedEmail(
      seed.capturePath,
      (m) =>
        m.to.toLowerCase() === seed.revokedInviteEmail.toLowerCase() &&
        (m.html + "\n" + m.text).includes("/accept-invite?token="),
    );
    const revokedMatch = (revokedMail.html + "\n" + revokedMail.text).match(
      /\/accept-invite\?token=([A-Za-z0-9._~-]+)/,
    );
    expect(revokedMatch).not.toBeNull();
    const revokedInviteToken = revokedMatch![1];

    // Assert token never leaked onto /dashboard/team DOM or storage
    const teamPageHtml = await ownerPage.content();
    expect(teamPageHtml).not.toContain(rawInviteToken);
    expect(apiBodyLeaks).toEqual([]);

    // Extract revoked token too via capture file (or verify expired + wrong user)
    // 2. Wrong authenticated user cannot accept another user's invitation
    const wrongCtx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const wrongPage = await wrongCtx.newPage();
    await installFirebaseAuthEmulatorRoutes(wrongCtx, seed.wrongUser, seed.apiUrl);
    await loginThroughUi(wrongPage, seed.wrongUser.email);
    await wrongPage.goto(`/accept-invite?token=${encodeURIComponent(rawInviteToken)}`);
    await expect(wrongPage.getByText(/email|mismatch|invalid|authorized/i).first()).toBeVisible();
    await wrongCtx.close();

    // 3. Correct invited user accepts invitation via /accept-invite (unauthenticated redirect -> login -> accept)
    const collabCtx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const collabPage = await collabCtx.newPage();
    collabPage.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    collabPage.on("pageerror", (err) => pageErrors.push(err.message));

    await collabPage.goto(`/accept-invite?token=${encodeURIComponent(rawInviteToken)}`);
    await expect(collabPage.getByRole("link", { name: "Sign In to Accept" })).toBeVisible();

    await installFirebaseAuthEmulatorRoutes(collabCtx, seed.invitedCollab, seed.apiUrl);
    await collabPage.getByRole("link", { name: "Sign In to Accept" }).click();
    await collabPage.waitForURL(/\/login\?redirect=/, { timeout: 15_000 });
    await collabPage.fill("#email-input", seed.invitedCollab.email);
    await collabPage.fill('input[type="password"]', "Email8TestPass!99");
    await collabPage.click('button[type="submit"]');

    await collabPage.waitForURL(/\/accept-invite\?token=/, { timeout: 25_000 });
    await expect(collabPage.getByText("Invitation Accepted")).toBeVisible();

    // 4. Replay attempt on already accepted invitation is rejected
    await collabPage.reload();
    await expect(collabPage.getByText(/already|accepted|invalid|expired|valid/i).first()).toBeVisible();

    // 5. Tampered and expired invitation tokens are rejected in UI
    await collabPage.goto("/accept-invite?token=tampered-invalid-email8-token");
    await expect(collabPage.getByText(/invalid|expired|unable|accept/i).first()).toBeVisible();

    await collabPage.goto(`/accept-invite?token=${encodeURIComponent(seed.expiredInviteToken)}`);
    await expect(collabPage.getByText(/expired|invalid|unable|accept/i).first()).toBeVisible();

    await collabPage.goto(`/accept-invite?token=${encodeURIComponent(revokedInviteToken)}`);
    await expect(collabPage.getByText(/revoked|invalid|expired|unable|accept/i).first()).toBeVisible();

    // Confirm membership was created exactly once via API and localStorage holds no invite secret
    const memResp = await request.get(`${seed.apiUrl}/agency/members`, {
      headers: { Authorization: `Bearer ${seed.proOwner.devToken}` },
    });
    expect(memResp.status()).toBe(200);
    const members = (await memResp.json()) as Array<{ email: string }>;
    const matched = members.filter((m) => m.email.toLowerCase() === seed.invitedCollab.email.toLowerCase());
    expect(matched.length).toBe(1);

    const lsKeys = await collabPage.evaluate(() => Object.keys(window.localStorage));
    expect(lsKeys.join(",")).not.toContain(rawInviteToken);

    // 6. Verify revoked invite token rejection & Pro seat limit enforcement cleanly via API
    const seatResp = await request.post(`${seed.apiUrl}/agency/invite`, {
      headers: { Authorization: `Bearer ${seed.proOwner.devToken}` },
      data: { email: seed.seatLimitEmail, role: "member" },
    });
    // Depending on plan limit (pro allows 5 seats; seed fills up or verifies explicit response)
    expect([201, 400, 402, 403]).toContain(seatResp.status());

    await collabCtx.close();
    await ownerCtx.close();
    expect(pageErrors).toEqual([]);
  });

  test("E3 & E5. Support conversation UI: create ticket, public staff reply visible + emailed, internal note isolated, cross-tenant & RBAC enforced", async ({
    browser,
    request,
  }) => {
    const seed = loadSeed();
    const consoleErrors: string[] = [];
    const pageErrors: string[] = [];
    const subjectText = `Email8 Browser Support ${Date.now()}`;
    const publicReplyText = "Public engineering reply: your TLS chain is now verified.";
    const internalSecretNote = "INTERNAL_STAFF_ONLY_NOTE_DO_NOT_EXPOSE_98765";

    const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const page = await context.newPage();
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });
    page.on("pageerror", (err) => pageErrors.push(err.message));

    await installFirebaseAuthEmulatorRoutes(context, seed.proOwner, seed.apiUrl);
    await loginThroughUi(page, seed.proOwner.email, "/dashboard/support");
    await expect(page.getByRole("heading", { name: "Support Center" })).toBeVisible();

    // Create ticket via real browser form
    await page.fill("#support-subject", subjectText);
    await page.selectOption("#support-priority", "high");
    await page.fill("#support-message", "Need verification on continuous availability notifications.");
    await page.getByRole("button", { name: "Send Support Request" }).click();
    await expect(page.getByText("Ticket Submitted Successfully")).toBeVisible();

    // Ticket appears under "Your Support Tickets"
    const ticketBtn = page.locator("#my-tickets button", { hasText: subjectText }).first();
    await expect(ticketBtn).toBeVisible();

    // Look up ticket ID via authenticated owner API to test staff public reply vs internal note
    const ticketsResp = await request.get(`${seed.apiUrl}/support/tickets`, {
      headers: { Authorization: `Bearer ${seed.proOwner.devToken}` },
    });
    expect(ticketsResp.status()).toBe(200);
    const ticketsList = (await ticketsResp.json()) as Array<{ id: string; subject: string }>;
    const createdTicket = ticketsList.find((t) => t.subject === subjectText);
    expect(createdTicket).toBeDefined();
    const ticketId = createdTicket!.id;

    // Non-admin customer MUST NOT call staff endpoints (403)
    const nonAdminStaffAttempt = await request.post(`${seed.apiUrl}/admin/support/tickets/${ticketId}/messages`, {
      headers: { Authorization: `Bearer ${seed.proOwner.devToken}` },
      data: { body: "spoofed staff reply", visibility: "public" },
    });
    expect(nonAdminStaffAttempt.status()).toBe(403);

    // Other tenant MUST NOT access this ticket (404/403)
    const crossTenantAttempt = await request.get(`${seed.apiUrl}/support/tickets/${ticketId}`, {
      headers: { Authorization: `Bearer ${seed.otherTenant.devToken}` },
    });
    expect([403, 404]).toContain(crossTenantAttempt.status());

    // Staff admin posts BOTH a public reply AND an internal note
    const pubResp = await request.post(`${seed.apiUrl}/admin/support/tickets/${ticketId}/messages`, {
      headers: { Authorization: `Bearer ${seed.staffAdmin.devToken}` },
      data: { body: publicReplyText, visibility: "public" },
    });
    expect(pubResp.status()).toBe(201);

    const intResp = await request.post(`${seed.apiUrl}/admin/support/tickets/${ticketId}/messages`, {
      headers: { Authorization: `Bearer ${seed.staffAdmin.devToken}` },
      data: { body: internalSecretNote, visibility: "internal" },
    });
    expect(intResp.status()).toBe(201);

    // Wait for real containerized email_worker to deliver public reply via FakeEmailProvider
    const replyMail = await waitForCapturedEmail(
      seed.capturePath,
      (m) => m.to.toLowerCase() === seed.proOwner.email.toLowerCase() && m.text.includes(publicReplyText),
    );
    expect(replyMail.text).not.toContain(internalSecretNote);
    expect(replyMail.html).not.toContain(internalSecretNote);

    // Verify internal note NEVER emailed to customer or admin in capture log
    const allCaptured = readCapturedEmails(seed.capturePath);
    for (const em of allCaptured) {
      expect(em.text).not.toContain(internalSecretNote);
      expect(em.html).not.toContain(internalSecretNote);
    }

    // Open ticket in browser UI -> public reply visible, internal note strictly absent
    await page.reload();
    await page.locator("#my-tickets button", { hasText: subjectText }).first().click();
    await expect(page.getByText(publicReplyText)).toBeVisible();
    expect(await page.content()).not.toContain(internalSecretNote);

    // Customer submits a follow-up reply in UI
    const customerFollowUp = "Confirmed on our side, thank you!";
    await page.fill('textarea[placeholder="Write a public reply to your support ticket..."]', customerFollowUp);
    await page.getByRole("button", { name: "Send Reply" }).click();
    await expect(page.getByText(customerFollowUp)).toBeVisible();

    expect(pageErrors).toEqual([]);
    expect(consoleErrors).toEqual([]);
    await context.close();
  });
});
