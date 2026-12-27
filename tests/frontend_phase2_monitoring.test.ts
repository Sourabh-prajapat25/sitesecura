/**
 * SiteSecura Phase 2 Frontend Monitoring Visibility & Polling Tests:
 * - Monitoring status vs execution state derivation
 * - Overdue & due-soon boundary handling (120s grace period, paused/running exclusions)
 * - Missing/invalid timestamp resilience in formatScheduledTimestamp & formatMonitoringLastScan
 * - Visibility-aware polling interval calculation (fast during queued/running/due, slow when idle, null when hidden/free/unenrolled)
 * - Component & page wiring sanity checks (MonitoringPortfolio & MonitoringPage)
 */

import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

import {
  MONITORING_ACTIVE_POLL_INTERVAL_MS,
  MONITORING_IDLE_POLL_INTERVAL_MS,
  formatMonitoringLastScan,
  formatMonitoringTimestamp,
  formatScheduledTimestamp,
  getExecutionStateLabel,
  getMonitoringPollIntervalMs,
  getWebsiteExecutionState,
  getWebsiteMonitoringState,
  isMonitoringSiteDueSoon,
  isMonitoringSiteOverdue,
} from "../apps/web/src/lib/monitoring";
import type { MonitoringOverviewResponse, Website } from "../apps/web/src/types";

function makeSite(overrides: Partial<Website> = {}): Website {
  return {
    id: "11111111-1111-1111-1111-111111111111",
    organization_id: "22222222-2222-2222-2222-222222222222",
    name: "Example Site",
    domain: "https://example.com",
    normalized_domain: "example.com",
    status: "active",
    monitoring_enabled: true,
    monitoring_frequency: "daily",
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    monitoring: {
      id: "33333333-3333-3333-3333-333333333333",
      website_id: "11111111-1111-1111-1111-111111111111",
      organization_id: "22222222-2222-2222-2222-222222222222",
      is_active: true,
      frequency: "daily",
      status: "active",
      execution_state: "idle",
      retry_count: 0,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    },
    ...overrides,
  };
}

function makeOverview(
  sites: Website[],
  overrides: Partial<MonitoringOverviewResponse> = {}
): MonitoringOverviewResponse {
  return {
    plan: "pro",
    monitoring_allowed: true,
    max_frequency: "daily",
    max_websites: 10,
    used_websites: sites.length,
    summary: {
      total_registered_websites: sites.length,
      total_monitored_configured: sites.filter((s) => Boolean(s.monitoring)).length,
      monitoring_active: sites.filter((s) => s.monitoring_enabled && s.monitoring?.is_active !== false).length,
      monitoring_paused: sites.filter((s) => s.monitoring && !s.monitoring_enabled).length,
      monitoring_failing: sites.filter((s) => s.monitoring?.status === "failing").length,
      not_enrolled: sites.filter((s) => !s.monitoring).length,
      upcoming_scheduled_scans: 0,
      coverage_percent: 100,
    },
    websites: sites,
    recent_activity: [],
    monitoring_alerts: [],
    ...overrides,
  };
}

test("getWebsiteExecutionState normalizes valid execution states and falls back to idle", () => {
  for (const state of ["idle", "queued", "running", "completed", "failed", "retry_pending"] as const) {
    const site = makeSite({
      monitoring: { ...makeSite().monitoring!, execution_state: state },
    });
    assert.equal(getWebsiteExecutionState(site), state);
  }
  const missingMon = makeSite({ monitoring: undefined });
  assert.equal(getWebsiteExecutionState(missingMon), "idle");
});

test("overdue and due-soon distinguish Beat 120s grace window and never flag paused/queued/running", () => {
  const nowMs = Date.UTC(2026, 11, 21, 10, 0, 0);

  // Within 60s past next_run_at -> Due now, NOT overdue
  const dueSoonSite = makeSite({
    monitoring: {
      ...makeSite().monitoring!,
      execution_state: "idle",
      next_run_at: new Date(nowMs - 60_000).toISOString(),
    },
  });
  assert.equal(isMonitoringSiteDueSoon(dueSoonSite, nowMs), true);
  assert.equal(isMonitoringSiteOverdue(dueSoonSite, nowMs), false);
  assert.equal(getExecutionStateLabel(dueSoonSite, nowMs).label, "Due now");
  assert.equal(formatScheduledTimestamp(dueSoonSite, nowMs), "Due now");

  // Past 180s -> Overdue!
  const overdueSite = makeSite({
    monitoring: {
      ...makeSite().monitoring!,
      execution_state: "idle",
      next_run_at: new Date(nowMs - 180_000).toISOString(),
    },
  });
  assert.equal(isMonitoringSiteDueSoon(overdueSite, nowMs), false);
  assert.equal(isMonitoringSiteOverdue(overdueSite, nowMs), true);
  assert.equal(getExecutionStateLabel(overdueSite, nowMs).label, "Overdue");
  assert.ok(formatScheduledTimestamp(overdueSite, nowMs).startsWith("Overdue ("));

  // Actively running site with old next_run_at -> NOT overdue, shows Running
  const runningSite = makeSite({
    monitoring: {
      ...makeSite().monitoring!,
      execution_state: "running",
      next_run_at: new Date(nowMs - 600_000).toISOString(),
    },
  });
  assert.equal(isMonitoringSiteOverdue(runningSite, nowMs), false);
  assert.equal(getExecutionStateLabel(runningSite, nowMs).label, "Running");

  // Paused site -> never overdue, shows Not scheduled
  const pausedSite = makeSite({
    monitoring_enabled: false,
    monitoring: {
      ...makeSite().monitoring!,
      is_active: false,
      status: "paused",
      next_run_at: new Date(nowMs - 3600_000).toISOString(),
    },
  });
  assert.equal(getWebsiteMonitoringState(pausedSite), "paused");
  assert.equal(isMonitoringSiteOverdue(pausedSite, nowMs), false);
  assert.equal(formatScheduledTimestamp(pausedSite, nowMs), "Not scheduled");
});

test("execution state labels surface Retry pending (#N) and Last run failed", () => {
  const retrySite = makeSite({
    monitoring: {
      ...makeSite().monitoring!,
      status: "failing",
      execution_state: "retry_pending",
      retry_count: 2,
    },
  });
  assert.equal(getWebsiteMonitoringState(retrySite), "failing");
  assert.equal(getExecutionStateLabel(retrySite).label, "Retry pending (#2)");

  const failedSite = makeSite({
    monitoring: {
      ...makeSite().monitoring!,
      status: "failing",
      execution_state: "failed",
      retry_count: 3,
    },
  });
  assert.equal(getExecutionStateLabel(failedSite).label, "Last run failed");
});

test("timestamp formatters handle null and invalid dates gracefully", () => {
  const neverSite = makeSite({ last_scan_at: null, monitoring: makeSite().monitoring });
  assert.equal(formatMonitoringLastScan(neverSite), "Never scanned");

  const invalidSite = makeSite({
    last_scan_at: "not-a-date",
    monitoring: { ...makeSite().monitoring!, next_run_at: "invalid-iso" },
  });
  assert.equal(formatMonitoringLastScan(invalidSite), "Never scanned");
  assert.equal(formatScheduledTimestamp(invalidSite), "Not scheduled");
  assert.equal(formatMonitoringTimestamp(null, "Missing"), "Missing");
  assert.equal(formatMonitoringTimestamp("bad-date", "Missing"), "Missing");
});

test("getMonitoringPollIntervalMs pauses on hidden tab or non-active/free workspaces and speeds up during active runs", () => {
  const nowMs = Date.UTC(2026, 11, 21, 10, 0, 0);
  const futureSite = makeSite({
    monitoring: {
      ...makeSite().monitoring!,
      execution_state: "completed",
      next_run_at: new Date(nowMs + 3600_000).toISOString(),
    },
  });
  const queuedSite = makeSite({
    monitoring: {
      ...makeSite().monitoring!,
      execution_state: "queued",
      next_run_at: new Date(nowMs - 5_000).toISOString(),
    },
  });

  // Hidden tab stops polling
  assert.equal(getMonitoringPollIntervalMs(makeOverview([queuedSite]), false, nowMs), null);
  // Locked/free plan stops polling
  assert.equal(
    getMonitoringPollIntervalMs(
      makeOverview([futureSite], { monitoring_allowed: false }),
      true,
      nowMs
    ),
    null
  );
  // Active idle/future sites use idle poll interval
  assert.equal(
    getMonitoringPollIntervalMs(makeOverview([futureSite]), true, nowMs),
    MONITORING_IDLE_POLL_INTERVAL_MS
  );
  // Queued/running/due sites use fast poll interval
  assert.equal(
    getMonitoringPollIntervalMs(makeOverview([queuedSite]), true, nowMs),
    MONITORING_ACTIVE_POLL_INTERVAL_MS
  );
});

test("MonitoringPage and MonitoringPortfolio wire Phase 2 polling and execution visibility", () => {
  const pageSrc = fs.readFileSync(
    path.resolve("apps/web/src/app/dashboard/monitoring/page.tsx"),
    "utf8"
  );
  const portfolioSrc = fs.readFileSync(
    path.resolve("apps/web/src/components/monitoring/MonitoringPortfolio.tsx"),
    "utf8"
  );

  assert.ok(pageSrc.includes("visibilitychange"));
  assert.ok(pageSrc.includes("getMonitoringPollIntervalMs"));
  assert.ok(pageSrc.includes("skipIfInFlight"));
  assert.ok(portfolioSrc.includes("getExecutionStateLabel"));
  assert.ok(portfolioSrc.includes("isMonitoringSiteOverdue"));
  assert.ok(portfolioSrc.includes("Failed attempt:"));
});
