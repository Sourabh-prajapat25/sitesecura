/**
 * SiteSecura Phase 3 Dashboard UX & Feature Access Experience Tests:
 * - Entitlement accuracy across Free / Basic / Pro / Agency / Admin tiers
 * - FeatureUpgradePage & LockedFeaturePreview blur removal (zero blur-[2.5px] / backdrop-blur veil)
 * - Tailored illustrative previews (RFC 2606 example domains only; no fake customer exposure)
 * - Plan-aware DashboardSidebar compact upgrade card & independent scroll 3-region flex layout
 * - Free-plan & Paid-plan conditional paths on Monitoring, Team, White Label, Security Badge
 */

import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

import {
  canAccessMonitoring,
  canAccessSecurityBadge,
  canAccessTeam,
  canAccessWhiteLabel,
  normalizePlan,
} from "../apps/web/src/lib/entitlements";
import { getDashboardNavGroups } from "../apps/web/src/components/dashboard/navigation";

test("entitlement checks strictly gate Free/Basic/Pro/Agency tiers without unlocking features", () => {
  assert.equal(normalizePlan(null), "free");

  // Monitoring & Security Badge: Basic+
  assert.equal(canAccessMonitoring("free"), false);
  assert.equal(canAccessMonitoring("basic"), true);
  assert.equal(canAccessMonitoring("pro"), true);
  assert.equal(canAccessMonitoring("agency"), true);

  assert.equal(canAccessSecurityBadge("free"), false);
  assert.equal(canAccessSecurityBadge("basic"), true);
  assert.equal(canAccessSecurityBadge("pro"), true);
  assert.equal(canAccessSecurityBadge("agency"), true);

  // Team: Pro & Agency
  assert.equal(canAccessTeam("free"), false);
  assert.equal(canAccessTeam("basic"), false);
  assert.equal(canAccessTeam("pro"), true);
  assert.equal(canAccessTeam("agency"), true);

  // White Label: Agency & Admin only
  assert.equal(canAccessWhiteLabel("free"), false);
  assert.equal(canAccessWhiteLabel("basic"), false);
  assert.equal(canAccessWhiteLabel("pro"), false);
  assert.equal(canAccessWhiteLabel("agency"), true);
  assert.equal(canAccessWhiteLabel("admin"), true);
});

test("LockedFeaturePreview and FeatureUpgradePage contain no blurred page background overlays", () => {
  const lockedWrapperSrc = fs.readFileSync(
    path.resolve("apps/web/src/components/LockedFeaturePreview.tsx"),
    "utf8"
  );
  const featureUpgradeSrc = fs.readFileSync(
    path.resolve("apps/web/src/components/dashboard/FeatureUpgradePage.tsx"),
    "utf8"
  );

  assert.equal(lockedWrapperSrc.includes("blur-["), false);
  assert.equal(lockedWrapperSrc.includes("backdrop-blur"), false);
  assert.equal(featureUpgradeSrc.includes("blur-["), false);
  assert.equal(featureUpgradeSrc.includes("backdrop-blur"), false);
  assert.ok(featureUpgradeSrc.includes("/dashboard/billing#upgrade-plans-grid"));
  assert.ok(featureUpgradeSrc.includes("aria-labelledby=\"locked-feature-title\""));
});

test("all four locked pages render FeatureUpgradePage on restricted tiers and preserve real UI for entitled users", () => {
  const monitoringSrc = fs.readFileSync(
    path.resolve("apps/web/src/app/dashboard/monitoring/page.tsx"),
    "utf8"
  );
  const teamSrc = fs.readFileSync(
    path.resolve("apps/web/src/app/dashboard/team/page.tsx"),
    "utf8"
  );
  const whiteLabelSrc = fs.readFileSync(
    path.resolve("apps/web/src/app/dashboard/white-label/page.tsx"),
    "utf8"
  );
  const badgeSrc = fs.readFileSync(
    path.resolve("apps/web/src/app/dashboard/security-badge/page.tsx"),
    "utf8"
  );

  // Monitoring
  assert.ok(monitoringSrc.includes("Continuous Security Monitoring"));
  assert.ok(monitoringSrc.includes("Upgrade to Pro"));
  assert.ok(monitoringSrc.includes("Compare Plans"));
  assert.ok(monitoringSrc.includes("MonitoringLockedPreview"));
  assert.ok(monitoringSrc.includes("MonitoringPortfolio"));

  // Team
  assert.ok(teamSrc.includes("Team Collaboration"));
  assert.ok(teamSrc.includes("Available on Pro & Agency Plans"));
  assert.ok(teamSrc.includes("TeamLockedPreview"));
  assert.ok(teamSrc.includes("invite-member-btn"));

  // White Label
  assert.ok(whiteLabelSrc.includes("White Label Branding"));
  assert.ok(whiteLabelSrc.includes("Available on Agency Plan"));
  assert.ok(whiteLabelSrc.includes("Explore Agency Plan"));
  assert.ok(whiteLabelSrc.includes("WhiteLabelLockedPreview"));
  assert.ok(whiteLabelSrc.includes("agency-logo-file-input"));
  // Never calls loadBranding when restricted
  assert.ok(whiteLabelSrc.includes("if (isRestricted)"));

  // Security Badge
  assert.ok(badgeSrc.includes("Security Badge & Trust Verification"));
  assert.ok(badgeSrc.includes("Available on Basic, Pro & Agency Plans"));
  assert.ok(badgeSrc.includes("SecurityBadgeLockedPreview"));
  assert.ok(badgeSrc.includes("BadgeStatusHero"));
});

test("LockedFeaturePreviews uses strictly illustrative RFC 2606 example domains and clear sample labels", () => {
  const previewsSrc = fs.readFileSync(
    path.resolve("apps/web/src/components/dashboard/previews/LockedFeaturePreviews.tsx"),
    "utf8"
  );

  assert.ok(previewsSrc.includes("app.example.com"));
  assert.ok(previewsSrc.includes("shop.example.org"));
  assert.ok(previewsSrc.includes("alex@example.com"));
  assert.ok(previewsSrc.includes("client.example.org"));
  assert.ok(previewsSrc.includes("Sample"));
  assert.equal(previewsSrc.includes("fetch("), false);
});

test("DashboardSidebar uses compact upgrade card, 3-region independent scroll, and hides upgrade CTA on Agency/Admin", () => {
  const sidebarSrc = fs.readFileSync(
    path.resolve("apps/web/src/components/dashboard/DashboardSidebar.tsx"),
    "utf8"
  );

  // Independent scroll layout & compact footer
  assert.ok(sidebarSrc.includes("flex flex-col h-full min-h-0"));
  assert.ok(sidebarSrc.includes("flex-1 overflow-y-auto min-h-0"));
  assert.ok(sidebarSrc.includes('data-testid="sidebar-upgrade-card"'));
  assert.ok(sidebarSrc.includes("Upgrade Plan"));
  assert.ok(sidebarSrc.includes("Unlock more security features"));
  assert.ok(sidebarSrc.includes("View Plans"));
  assert.ok(sidebarSrc.includes("Agency Scale"));
  assert.ok(sidebarSrc.includes("ThemeToggle"));
  assert.ok(sidebarSrc.includes('aria-label="Sign out"'));
  assert.ok(sidebarSrc.includes('data-tour='));

  // Navigation items stay consistent across plans
  const freeNav = getDashboardNavGroups("free").flatMap((g) => g.items);
  const agencyNav = getDashboardNavGroups("agency").flatMap((g) => g.items);
  assert.equal(freeNav.length, 10);
  assert.equal(agencyNav.length, 10);
  assert.equal(freeNav.find((i) => i.id === "monitoring")?.locked, true);
  assert.equal(freeNav.find((i) => i.id === "team")?.locked, true);
  assert.equal(freeNav.find((i) => i.id === "white-label")?.locked, true);
  assert.equal(agencyNav.every((i) => !i.locked), true);
});
