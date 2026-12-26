import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

import {
  deriveAiPipelineSummary,
  deriveApiHealthSummary,
  deriveCeleryHealthSummary,
  derivePostgresHealthSummary,
  deriveQueueTelemetry,
  deriveRedisHealthSummary,
} from "../apps/web/src/lib/adminDashboard";
import type { AdminDashboardStats, AdminSystemHealth } from "../apps/web/src/types";

const SAMPLE_STATS: AdminDashboardStats = {
  total_users: 11,
  active_users: 11,
  new_users_30d: 9,
  users_by_plan: { free: 8, basic: 0, pro: 2, agency: 0, admin: 1 },
  total_organizations: 11,
  total_websites: 5,
  monitored_websites: 3,
  total_scans: 32,
  scans_today: 0,
  scans_this_month: 16,
  scan_success_rate: 100.0,
  scans_by_status: { completed: 32, failed: 0, running: 0, queued: 2 },
  active_subscriptions: 10,
  total_ai_generations: 16,
  open_support_tickets: 0,
  new_contact_messages: 0,
};

function makeHealth(overrides: Partial<AdminSystemHealth> = {}): AdminSystemHealth {
  return {
    database: { status: "healthy", engine: "PostgreSQL", migration_head: "030_blog_performance_indexes" },
    redis: { status: "connected", broker_reachable: true, queue_depth_celery: 0 },
    celery: {
      status: "operational",
      monitoring_status: "healthy",
      beat_status: "operational",
      active_workers: 2,
    },
    ai_providers: {},
    api: { status: "online", environment: "development", version: "1.0.0" },
    ...overrides,
  };
}

describe("Admin Dashboard Telemetry Derivations", () => {
  it("reports Healthy system status only when DB, Redis, Workers, and Beat are all healthy", () => {
    const h = makeHealth();
    const pg = derivePostgresHealthSummary(h, null, false);
    const r = deriveRedisHealthSummary(h, null, false);
    const c = deriveCeleryHealthSummary(h, null, false);

    assert.equal(pg.label, "Healthy");
    assert.equal(pg.migrationHead, "030_blog_performance_indexes");
    assert.equal(r.label, "Healthy");
    assert.equal(c.label, "Healthy");
    assert.equal(c.workersLabel, "2 active workers");
    assert.equal(c.beatLabel, "Healthy");
  });

  it("never reports Celery as Healthy when Redis is connected but workers are stopped or Beat is missing", () => {
    const noWorkers = makeHealth({
      celery: { status: "no_active_workers", active_workers: 0, beat_status: "no_heartbeat_recorded", monitoring_status: "unavailable" },
    });
    const cNoW = deriveCeleryHealthSummary(noWorkers, null, false);
    assert.equal(deriveRedisHealthSummary(noWorkers, null, false).label, "Healthy");
    assert.equal(cNoW.label, "Unavailable");
    assert.equal(cNoW.workersLabel, "0 active workers");

    const staleBeat = makeHealth({
      celery: { status: "operational", active_workers: 1, beat_status: "stale", monitoring_status: "degraded" },
    });
    const cStale = deriveCeleryHealthSummary(staleBeat, null, false);
    assert.equal(cStale.label, "Degraded");
  });

  it("handles API failure and missing/unknown telemetry without showing fake zeros or Operational", () => {
    const pgErr = derivePostgresHealthSummary(null, "Network Error", false);
    const rErr = deriveRedisHealthSummary(null, "Network Error", false);
    const cErr = deriveCeleryHealthSummary(null, "Network Error", false);

    assert.equal(pgErr.label, "Unavailable");
    assert.equal(pgErr.migrationHead, "Unavailable");
    assert.equal(rErr.label, "Unavailable");
    assert.equal(cErr.label, "Unavailable");

    const partial = makeHealth({
      database: { status: "healthy", migration_head: "unknown" },
      redis: { status: "unrecognized", queue_depth_celery: "unknown" },
      celery: {},
    });
    assert.equal(derivePostgresHealthSummary(partial, null, false).migrationHead, "Unavailable");
    assert.equal(deriveRedisHealthSummary(partial, null, false).label, "Unknown");
    assert.equal(deriveCeleryHealthSummary(partial, null, false).label, "Unknown");
  });

  it("separates DB queued scan count from real Redis queue depth cleanly", () => {
    const h = makeHealth({
      redis: { status: "connected", broker_reachable: true, queue_depth_celery: 7 },
    });
    const q = deriveQueueTelemetry(SAMPLE_STATS, null, h, null, false);
    assert.equal(q.dbQueuedValue, "2");
    assert.equal(q.redisQueuedValue, "7");
    assert.equal(q.dbQueuedError, false);
    assert.equal(q.redisQueuedError, false);

    const qErr = deriveQueueTelemetry(null, "500 Internal Server Error", null, "Timeout", false);
    assert.equal(qErr.dbQueuedValue, "Unavailable");
    assert.equal(qErr.redisQueuedValue, "Unavailable");
    assert.equal(qErr.dbQueuedError, true);
    assert.equal(qErr.redisQueuedError, true);
  });
});

describe("Admin Control Center Page Contracts", () => {
  it("renders Registered Websites + continuous monitoring, separates DB vs Redis queues, and removes hardcoded health strings", () => {
    const pageSrc = fs.readFileSync(
      path.join(process.cwd(), "apps/web/src/app/admin/page.tsx"),
      "utf8"
    );
    const apiSrc = fs.readFileSync(
      path.join(process.cwd(), "apps/web/src/lib/api.ts"),
      "utf8"
    );

    // Must not hardcode stale Alembic revision or fake operational health
    assert.ok(!pageSrc.includes("005_add_ai_generations"), "Stale Alembic revision must not be hardcoded");
    assert.ok(!pageSrc.includes("> Operational"), "Redis & Celery Operational must not be hardcoded");
    assert.ok(!pageSrc.includes(">Monitored Websites<"), "Card must distinguish Registered Websites from Continuous Monitoring");

    // Must bind corrected labels, separate queue telemetry, and fetch both endpoints safely
    assert.ok(pageSrc.includes("Registered Websites"));
    assert.ok(pageSrc.includes("continuous monitoring"));
    assert.ok(pageSrc.includes("Queued Scans (DB)"));
    assert.ok(pageSrc.includes("Queued in Redis"));
    assert.ok(pageSrc.includes("api.getAdminDashboard()"));
    assert.ok(pageSrc.includes("api.getAdminSystemHealth()"));
    assert.ok(pageSrc.includes("Promise.allSettled"));

    // Preserve existing navigation & directories
    for (const href of ["/admin/users", "/admin/websites", "/admin/subscriptions", "/admin/audit-logs"]) {
      assert.ok(pageSrc.includes(href), `Missing existing admin link: ${href}`);
    }

    // Typed API client signatures
    assert.ok(apiSrc.includes("Promise<AdminDashboardStats>"));
    assert.ok(apiSrc.includes("Promise<AdminSystemHealth>"));
  });

  it("removes hardcoded fallbacks from /admin/system and truthfully reports Unknown/Unavailable on errors", () => {
    const sysSrc = fs.readFileSync(
      path.join(process.cwd(), "apps/web/src/app/admin/system/page.tsx"),
      "utf8"
    );

    assert.ok(!sysSrc.includes("005_add_ai_generations"), "Stale migration fallback must be removed from /admin/system");
    assert.ok(!sysSrc.includes("redis://localhost:6379/0"), "Hardcoded Redis URL must be removed from /admin/system");
    assert.ok(!sysSrc.includes("scans, monitoring"), "Hardcoded Celery queues fallback must be removed from /admin/system");
    assert.ok(!sysSrc.includes('"Operational"'), "Hardcoded Operational fallback must be removed from /admin/system");
    assert.ok(!sysSrc.includes('"Healthy"'), "Hardcoded Healthy fallback must be removed from /admin/system");
    assert.ok(!sysSrc.includes('"Connected"'), "Hardcoded Connected fallback must be removed from /admin/system");
    assert.ok(!sysSrc.includes('"Online"'), "Hardcoded Online label must be replaced with live health status");
    assert.ok(!sysSrc.includes('"development"'), "Hardcoded development env fallback must be removed");
    assert.ok(!sysSrc.includes("Mode: Console / SMTP"), "Unbacked email mode claim must be removed");

    assert.ok(sysSrc.includes("derivePostgresHealthSummary"));
    assert.ok(sysSrc.includes("deriveRedisHealthSummary"));
    assert.ok(sysSrc.includes("deriveCeleryHealthSummary"));
    assert.ok(sysSrc.includes("deriveApiHealthSummary"));
    assert.ok(sysSrc.includes("Promise.allSettled"));

    const apiOk = deriveApiHealthSummary(makeHealth(), null, false);
    assert.equal(apiOk.label, "Online");
    assert.equal(apiOk.detail, "Env: development (v1.0.0)");

    const apiErr = deriveApiHealthSummary(null, "503 Service Unavailable", false);
    assert.equal(apiErr.label, "Unavailable");
    assert.equal(apiErr.detail, "Environment: Unavailable");

    const apiPartial = deriveApiHealthSummary(makeHealth({ api: {} }), null, false);
    assert.equal(apiPartial.label, "Unknown");
    assert.equal(apiPartial.detail, "Env: Unknown");

    // Static AI pipeline & SSRF architecture claims must not be hardcoded when backend telemetry differs or fails
    const adminPageSrc = fs.readFileSync(
      path.join(process.cwd(), "apps/web/src/app/admin/page.tsx"),
      "utf8"
    );
    assert.ok(!adminPageSrc.includes("Groq1 &rarr; Groq2 &rarr; Gemini"));
    assert.ok(adminPageSrc.includes("deriveAiPipelineSummary"));

    assert.equal(deriveAiPipelineSummary(null, "Timeout", false).label, "Unavailable");
    assert.equal(
      deriveAiPipelineSummary(makeHealth({ ai_providers: { groq1: "configured", gemini: "configured", fallback_enabled: true } }), null, false).label,
      "Groq1 -> Gemini"
    );
    assert.equal(
      deriveAiPipelineSummary(makeHealth({ ai_providers: { groq1: "unconfigured", groq2: "unconfigured", gemini: "unconfigured" } }), null, false).label,
      "No providers configured"
    );
  });
});
