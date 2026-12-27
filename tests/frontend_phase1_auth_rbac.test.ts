/**
 * SiteSecura Phase 1 Frontend Regression Tests:
 * - Workspace permission helper behavior across owner/admin/member/viewer/missing/platform-admin
 * - Subscription tier isolation (never derives workspace role from profile.role)
 * - Billing cancel onboarding guard logic & retry destination resolution
 * - Dashboard page wiring verification (all 8 role-dependent pages, AuthProvider, accept-invite, billing/cancel)
 */

import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

import {
  canManageBilling,
  canManageWorkspace,
  canMutateWorkspaceResources,
  getMembershipRole,
  getWorkspaceRoleLabel,
  isPlatformAdmin,
  isWorkspaceAdmin,
  isWorkspaceOwner,
  isWorkspaceViewer,
  normalizeWorkspaceRole,
} from "../apps/web/src/lib/permissions";
import {
  resolveBillingCancelRetryHref,
  shouldRecordOnboardingCancel,
} from "../apps/web/src/lib/billingCancel";

test("normalizeWorkspaceRole accepts only valid workspace roles and rejects plan tiers", () => {
  assert.equal(normalizeWorkspaceRole("owner"), "owner");
  assert.equal(normalizeWorkspaceRole(" ADMIN "), "admin");
  assert.equal(normalizeWorkspaceRole("Member"), "member");
  assert.equal(normalizeWorkspaceRole("viewer"), "viewer");

  for (const tierOrInvalid of ["free", "basic", "pro", "agency", "", null, undefined, "guest"]) {
    assert.equal(normalizeWorkspaceRole(tierOrInvalid), null);
  }
});

test("permission helpers strictly enforce owner/admin/member/viewer and fail closed on missing membership", () => {
  const cases = [
    {
      name: "owner on free plan",
      profile: { role: "free" as const, membership_role: "owner" as const },
      expectedRole: "owner",
      manageWorkspace: true,
      mutate: true,
      billing: true,
      viewer: false,
      label: "Owner",
    },
    {
      name: "admin on pro plan",
      profile: { role: "pro" as const, membership_role: "admin" as const },
      expectedRole: "admin",
      manageWorkspace: true,
      mutate: true,
      billing: true,
      viewer: false,
      label: "Admin",
    },
    {
      name: "member on agency plan",
      profile: { role: "agency" as const, membership_role: "member" as const },
      expectedRole: "member",
      manageWorkspace: false,
      mutate: true,
      billing: true,
      viewer: false,
      label: "Member",
    },
    {
      name: "viewer on pro plan",
      profile: { role: "pro" as const, membership_role: "viewer" as const },
      expectedRole: "viewer",
      manageWorkspace: false,
      mutate: false,
      billing: true,
      viewer: true,
      label: "Viewer",
    },
    {
      name: "missing membership with pro tier",
      profile: { role: "pro" as const, membership_role: null },
      expectedRole: null,
      manageWorkspace: false,
      mutate: false,
      billing: false,
      viewer: false,
      label: "No Workspace Role",
    },
    {
      name: "platform admin with missing membership fails closed on workspace permissions",
      profile: { role: "admin" as const, membership_role: null },
      expectedRole: null,
      manageWorkspace: false,
      mutate: false,
      billing: false,
      viewer: false,
      label: "No Workspace Role",
    },
  ];

  for (const c of cases) {
    assert.equal(getMembershipRole(c.profile), c.expectedRole, c.name);
    assert.equal(canManageWorkspace(c.profile), c.manageWorkspace, c.name);
    assert.equal(canMutateWorkspaceResources(c.profile), c.mutate, c.name);
    assert.equal(canManageBilling(c.profile), c.billing, c.name);
    assert.equal(isWorkspaceViewer(c.profile), c.viewer, c.name);
    assert.equal(getWorkspaceRoleLabel(c.profile), c.label, c.name);
  }

  assert.equal(isWorkspaceOwner({ membership_role: "owner" }), true);
  assert.equal(isWorkspaceAdmin({ membership_role: "admin" }), true);
  assert.equal(isPlatformAdmin({ role: "admin" }), true);
  assert.equal(isPlatformAdmin({ role: "pro" }), false);
});

test("billing cancellation page guard blocks member/viewer from onboarding cancel endpoint", () => {
  // Member / viewer never call owner/admin-only onboarding cancel endpoint
  assert.equal(
    shouldRecordOnboardingCancel({
      authLoading: false,
      isAuthenticated: true,
      profile: { membership_role: "member" },
      membershipRole: "member",
      onboardingStatus: "requires_recovery",
      correlationId: "cks_123",
    }),
    false,
  );
  assert.equal(
    shouldRecordOnboardingCancel({
      authLoading: false,
      isAuthenticated: true,
      profile: { membership_role: "viewer" },
      membershipRole: "viewer",
      onboardingStatus: "pending_plan_selection",
      correlationId: "cks_123",
    }),
    false,
  );

  // Loading auth state waits
  assert.equal(
    shouldRecordOnboardingCancel({
      authLoading: true,
      isAuthenticated: true,
      profile: { membership_role: "owner" },
      membershipRole: "owner",
      onboardingStatus: "pending_plan_selection",
    }),
    false,
  );

  // Owner/admin with pending onboarding or checkout correlation preserves recording
  assert.equal(
    shouldRecordOnboardingCancel({
      authLoading: false,
      isAuthenticated: true,
      profile: { membership_role: "owner" },
      membershipRole: "owner",
      onboardingStatus: "checkout_pending",
    }),
    true,
  );
  assert.equal(
    shouldRecordOnboardingCancel({
      authLoading: false,
      isAuthenticated: true,
      profile: { membership_role: "admin" },
      membershipRole: "admin",
      onboardingStatus: "completed",
      correlationId: "cks_abc",
    }),
    true,
  );

  assert.equal(
    resolveBillingCancelRetryHref({
      profile: { membership_role: "owner" },
      membershipRole: "owner",
      onboardingStatus: "requires_recovery",
      preferredCurrency: "usd",
    }),
    "/onboarding/plan?currency=usd",
  );
  assert.equal(
    resolveBillingCancelRetryHref({
      profile: { membership_role: "member" },
      membershipRole: "member",
      onboardingStatus: "requires_recovery",
      preferredCurrency: "usd",
    }),
    "/dashboard/billing",
  );
});

test("all eight dashboard workspaces, AuthProvider, accept-invite, and billing/cancel use membership_role correctly", () => {
  const repoRoot = path.resolve(process.cwd());

  const eightPages = [
    "apps/web/src/app/dashboard/billing/page.tsx",
    "apps/web/src/app/dashboard/websites/page.tsx",
    "apps/web/src/app/dashboard/monitoring/page.tsx",
    "apps/web/src/app/dashboard/alerts/page.tsx",
    "apps/web/src/app/dashboard/reports/page.tsx",
    "apps/web/src/app/dashboard/settings/page.tsx",
    "apps/web/src/app/dashboard/white-label/page.tsx",
    "apps/web/src/app/dashboard/team/page.tsx",
  ];

  for (const relPath of eightPages) {
    const src = fs.readFileSync(path.join(repoRoot, relPath), "utf-8");
    assert.equal(
      /profile\??\.role/.test(src),
      false,
      `${relPath} must not reference profile.role for workspace permissions or role display`,
    );
    assert.ok(
      src.includes("@/lib/permissions"),
      `${relPath} must import centralized workspace permissions`,
    );
  }

  const billingSrc = fs.readFileSync(
    path.join(repoRoot, "apps/web/src/app/dashboard/billing/page.tsx"),
    "utf-8",
  );
  assert.equal(billingSrc.includes("Owner / Admin Only"), false);
  assert.ok(billingSrc.includes("canManageBilling("));

  const authProviderSrc = fs.readFileSync(
    path.join(repoRoot, "apps/web/src/components/auth/AuthProvider.tsx"),
    "utf-8",
  );
  assert.ok(authProviderSrc.includes("membershipRole"));
  assert.ok(authProviderSrc.includes("normalizeWorkspaceRole"));

  const inviteSrc = fs.readFileSync(
    path.join(repoRoot, "apps/web/src/app/accept-invite/page.tsx"),
    "utf-8",
  );
  const acceptIdx = inviteSrc.indexOf("await api.acceptTeamInvitation(token)");
  const refreshIdx = inviteSrc.indexOf("await refreshProfile()");
  const setAccIdx = inviteSrc.indexOf("setAccepted(res)");
  assert.ok(acceptIdx > -1 && refreshIdx > acceptIdx && setAccIdx > refreshIdx);

  const cancelSrc = fs.readFileSync(
    path.join(repoRoot, "apps/web/src/app/billing/cancel/page.tsx"),
    "utf-8",
  );
  assert.ok(cancelSrc.includes("shouldRecordOnboardingCancel"));
  assert.ok(cancelSrc.includes("if (authLoading) return;"));
  assert.ok(cancelSrc.includes("errorMessage={cancelError}"));
});
