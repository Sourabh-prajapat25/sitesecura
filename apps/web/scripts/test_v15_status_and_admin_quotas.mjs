import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  INITIAL_CHECKING_STATE,
  evaluateReadinessResponse,
} from "../src/lib/systemStatus.ts";
import { PRICING_PLANS, INR_PRICING_PLANS } from "../src/lib/constants.ts";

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
    console.error(`  [FAIL] ${name}`);
    console.error(err);
    failed++;
  }
}

console.log("==============================================================");
console.log("RUNNING V1.5 STATUS PAGE & ADMIN QUOTA LABELS TEST SUITE");
console.log("==============================================================");

runTest("Status evaluator reports Operational only when /ready + database + redis are healthy", () => {
  const res = evaluateReadinessResponse({
    ok: true,
    statusCode: 200,
    payload: { status: "ready", database: "healthy", redis: "healthy", environment: "production" },
  });
  assert.equal(res.overall, "Operational");
  assert.equal(res.apiStatus, "Operational");
  assert.equal(res.workerStatus, "Operational");
  assert.equal(res.databaseStatus, "Operational");
  assert.equal(res.secondaryStatus, "Operational");
});

runTest("Status evaluator reports Unavailable on HTTP 503 failure without degraded JSON", () => {
  const res = evaluateReadinessResponse({
    ok: false,
    statusCode: 503,
    payload: null,
  });
  assert.equal(res.overall, "Unavailable");
  assert.equal(res.apiStatus, "Unavailable");
  assert.notEqual(res.overall, "Operational");
  assert.notEqual(res.databaseStatus, "Operational");
  assert.notEqual(res.workerStatus, "Operational");
});

runTest("Status evaluator reports Unknown on network error or timeout (never Operational)", () => {
  const res = evaluateReadinessResponse({
    ok: false,
    networkError: true,
  });
  assert.equal(res.overall, "Unknown");
  assert.equal(res.apiStatus, "Unknown");
  assert.equal(res.workerStatus, "Unknown");
  assert.equal(res.databaseStatus, "Unknown");
  assert.equal(res.secondaryStatus, "Unknown");
});

runTest("Status evaluator reports Unknown on invalid JSON payload (never Operational)", () => {
  const res = evaluateReadinessResponse({
    ok: true,
    statusCode: 200,
    payload: "not-json-object",
  });
  assert.equal(res.overall, "Unknown");
  assert.equal(res.apiStatus, "Unknown");
  assert.equal(res.databaseStatus, "Unknown");
});

runTest("Status evaluator distinguishes partial service degradation accurately", () => {
  const res = evaluateReadinessResponse({
    ok: true,
    statusCode: 200,
    payload: { status: "degraded", database: "healthy", redis: "unhealthy" },
  });
  assert.equal(res.overall, "Degraded");
  assert.equal(res.apiStatus, "Degraded");
  assert.equal(res.databaseStatus, "Operational");
  assert.equal(res.workerStatus, "Degraded");

  const nonOkDegraded = evaluateReadinessResponse({
    ok: false,
    statusCode: 503,
    payload: { status: "degraded", database: "unhealthy", redis: "healthy" },
  });
  assert.equal(nonOkDegraded.overall, "Degraded");
  assert.equal(nonOkDegraded.databaseStatus, "Degraded");
  assert.equal(nonOkDegraded.workerStatus, "Operational");
});

runTest("Status initial loading and retry transition states work accurately", () => {
  assert.equal(INITIAL_CHECKING_STATE.overall, "Checking");
  assert.equal(INITIAL_CHECKING_STATE.apiStatus, "Checking");
  assert.equal(INITIAL_CHECKING_STATE.workerStatus, "Checking");
  assert.equal(INITIAL_CHECKING_STATE.databaseStatus, "Checking");
  // Simulate retry resetting to Checking then resolving to Operational
  let current = INITIAL_CHECKING_STATE;
  current = evaluateReadinessResponse({ ok: false, networkError: true });
  assert.equal(current.overall, "Unknown");
  current = INITIAL_CHECKING_STATE;
  assert.equal(current.overall, "Checking");
  current = evaluateReadinessResponse({
    ok: true,
    statusCode: 200,
    payload: { status: "ready", database: "healthy", redis: "healthy" },
  });
  assert.equal(current.overall, "Operational");
});

runTest("status/page.tsx wires evaluateReadinessResponse and AbortController with zero offline Operational fallback", () => {
  const src = fs.readFileSync(path.join(WEB_ROOT, "src", "app", "status", "page.tsx"), "utf-8");
  assert.ok(src.includes("evaluateReadinessResponse"));
  assert.ok(src.includes("AbortController"));
  assert.ok(src.includes("cache: \"no-store\""));
  assert.ok(!src.includes("Fallback for offline local development"));
  const catchSection = src.split(".catch(")[1]?.split(")")[0] || "";
  assert.ok(!catchSection.includes("\"Operational\""));
});

runTest("PRICING_PLANS and admin/subscriptions/page.tsx reflect canonical backend quota limits", () => {
  const expected = {
    free: { sites: 1, scans: 10 },
    basic: { sites: 2, scans: 100 },
    pro: { sites: 10, scans: 500 },
    agency: { sites: 100, scans: 3000 },
  };
  for (const list of [PRICING_PLANS, INR_PRICING_PLANS]) {
    for (const [id, limits] of Object.entries(expected)) {
      const plan = list.find((p) => p.id === id);
      assert.ok(plan, `Missing plan ${id}`);
      assert.equal(plan.websiteLimit, limits.sites);
      assert.equal(plan.scansLimit, limits.scans);
    }
  }
  const adminSrc = fs.readFileSync(
    path.join(WEB_ROOT, "src", "app", "admin", "subscriptions", "page.tsx"),
    "utf-8"
  );
  assert.ok(adminSrc.includes("PRICING_PLANS.map"));
  assert.ok(!adminSrc.includes("3 Sites / 50 Scans/mo"));
  assert.ok(!adminSrc.includes("50 Sites / Unlimited Scans"));
});

console.log(`Passed: ${passed}, Failed: ${failed}`);
if (failed > 0) process.exit(1);
