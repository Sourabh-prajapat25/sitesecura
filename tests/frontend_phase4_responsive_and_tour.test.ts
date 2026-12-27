import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

import {
  DASHBOARD_TOUR_STEPS,
  DASHBOARD_TOUR_VERSION,
  calculateTourPopoverPosition,
  getDashboardTourSteps,
  getTourStorageKey,
  mergeRectBoxes,
  readTourState,
  saveTourState,
  shouldShowWelcomeTour,
} from "../apps/web/src/lib/dashboardTour";

describe("Phase 4: Guided Tour Steps & Plan Awareness", () => {
  it("shortens the tour to 5 concise high-value steps", () => {
    assert.equal(DASHBOARD_TOUR_STEPS.length, 5);
    assert.deepEqual(
      DASHBOARD_TOUR_STEPS.map((s) => s.id),
      ["add-website", "overview-kpis", "protected-websites", "reports-alerts", "monitoring"]
    );
    for (const step of DASHBOARD_TOUR_STEPS) {
      assert.ok(step.title.length > 0 && step.title.length <= 40);
      assert.ok(step.description.length > 20 && step.description.length <= 160);
      assert.equal(step.supportingPoints.length, 0);
    }
  });

  it("tailors step messaging cleanly to Free vs Basic vs Pro/Agency plans", () => {
    const freeSteps = getDashboardTourSteps("free");
    const basicSteps = getDashboardTourSteps("basic");
    const proSteps = getDashboardTourSteps("pro");
    const agencySteps = getDashboardTourSteps("agency");

    assert.match(freeSteps[4].description, /Upgrade in Billing/i);
    assert.match(basicSteps[4].description, /weekly/i);
    assert.match(proSteps[4].description, /daily/i);
    assert.match(agencySteps[4].description, /daily/i);
    assert.match(freeSteps[3].description, /scan history/i);
    assert.match(proSteps[3].description, /PDF reports/i);
  });
});

describe("Phase 4: Tour Popover Positioning Across Mobile, Tablet & Desktop Viewports", () => {
  const viewports = [
    { width: 360, height: 800 },
    { width: 375, height: 812 },
    { width: 390, height: 844 },
    { width: 430, height: 932 },
    { width: 768, height: 1024 },
    { width: 1024, height: 768 },
    { width: 1280, height: 720 },
    { width: 1366, height: 768 },
    { width: 1920, height: 1080 },
  ];

  it("never places the popover outside viewport bounds for centered or anchored targets", () => {
    for (const vp of viewports) {
      const pop = { width: Math.min(372, vp.width - 24), height: 240 };

      const missingTarget = calculateTourPopoverPosition({
        targetRect: null,
        viewport: vp,
        popover: pop,
        preferredPlacement: "bottom",
      });
      assert.equal(missingTarget.centered, true);
      assert.ok(missingTarget.left >= 12);
      assert.ok(missingTarget.top >= 12);
      assert.ok(missingTarget.left + pop.width <= vp.width - 12);
      assert.ok(missingTarget.top + pop.height <= vp.height - 12);

      const bottomTarget = {
        top: vp.height - 120,
        left: 16,
        width: Math.min(280, vp.width - 32),
        height: 80,
        right: Math.min(296, vp.width - 16),
        bottom: vp.height - 40,
      };
      const bottomLayout = calculateTourPopoverPosition({
        targetRect: bottomTarget,
        viewport: vp,
        popover: pop,
        preferredPlacement: "bottom",
      });
      assert.ok(bottomLayout.top >= 12);
      assert.ok(bottomLayout.left >= 12);
      assert.ok(bottomLayout.top + pop.height <= vp.height - 12);
      assert.ok(bottomLayout.left + pop.width <= vp.width - 12);
    }
  });

  it("chooses upper clearance instead of covering a tall target near the bottom on short viewports", () => {
    const layout = calculateTourPopoverPosition({
      targetRect: { top: 280, left: 16, width: 328, height: 350, right: 344, bottom: 630 },
      viewport: { width: 390, height: 660 },
      popover: { width: 366, height: 220 },
      preferredPlacement: "top",
    });
    assert.equal(layout.placement, "top");
    assert.ok(layout.top + 220 <= 280 - 14);
  });

  it("merges multiple target bounding boxes cleanly", () => {
    const merged = mergeRectBoxes([
      { top: 100, left: 20, width: 100, height: 40, right: 120, bottom: 140 },
      { top: 100, left: 130, width: 110, height: 40, right: 240, bottom: 140 },
    ], 6);
    assert.deepEqual(merged, {
      top: 94,
      left: 14,
      right: 246,
      bottom: 146,
      width: 232,
      height: 52,
    });
  });
});

describe("Phase 4: Persistence & Responsive UI Contracts", () => {
  it("persists completed and dismissed states cleanly per user", () => {
    const store = new Map<string, string>();
    const prevWindow = (globalThis as { window?: unknown }).window;
    (globalThis as { window?: unknown }).window = {
      localStorage: {
        getItem: (k: string) => store.get(k) ?? null,
        setItem: (k: string, v: string) => {
          store.set(k, v);
        },
      },
    };
    try {
      const uid = "user-p4";
      assert.equal(
        shouldShowWelcomeTour({
          authLoading: false,
          isAuthenticated: true,
          userId: uid,
          onboardingStatus: "completed",
          pathname: "/dashboard",
        }),
        true
      );

      saveTourState(uid, "dismissed");
      const saved = readTourState(uid);
      assert.equal(saved?.status, "dismissed");
      assert.equal(saved?.version, DASHBOARD_TOUR_VERSION);
      assert.ok(store.has(getTourStorageKey(uid)));
      assert.equal(
        shouldShowWelcomeTour({
          authLoading: false,
          isAuthenticated: true,
          userId: uid,
          onboardingStatus: "completed",
          pathname: "/dashboard",
        }),
        false
      );
    } finally {
      (globalThis as { window?: unknown }).window = prevWindow;
    }
  });

  it("exposes mobile account menu and fixes flex-col button collapse in dashboard shell components", () => {
    const topbarSrc = fs.readFileSync(
      path.join(process.cwd(), "apps/web/src/components/dashboard/DashboardTopbar.tsx"),
      "utf8"
    );
    const overviewHeaderSrc = fs.readFileSync(
      path.join(process.cwd(), "apps/web/src/components/dashboard/DashboardOverviewHeader.tsx"),
      "utf8"
    );
    const tourContextSrc = fs.readFileSync(
      path.join(process.cwd(), "apps/web/src/components/dashboard/tour/DashboardTourContext.tsx"),
      "utf8"
    );

    assert.ok(!topbarSrc.includes('className="relative hidden sm:block"'), "Account menu must remain accessible on mobile");
    assert.ok(topbarSrc.includes("Take Dashboard Tour"), "Topbar account menu must expose Take Dashboard Tour");
    assert.ok(overviewHeaderSrc.includes("w-full sm:w-auto inline-flex items-center justify-center gap-1.5 min-h-[40px]"), "Add Domain button must preserve >= 40px touch height on mobile");
    assert.ok(tourContextSrc.includes("sitesecura-dashboard-tour-pending-start"), "Tour restart from subpages must persist across layout remounts via sessionStorage");
  });
});
