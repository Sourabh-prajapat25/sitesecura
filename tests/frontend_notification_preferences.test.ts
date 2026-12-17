/**
 * SiteSecura EMAIL-3 Frontend Notification Preferences Verification Suite
 *
 * Tests real TypeScript modules compiled from apps/web/src using Node's native test runner:
 * - Default & partial preference normalization
 * - Partial PATCH diff calculation
 * - Optimistic rollback on failed save, stale-fetch protection & dirty-state transitions
 * - API client & Settings page wiring verification (role="switch", aria-checked, error alerts)
 */

import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

import {
  DEFAULT_NOTIFICATION_PREFERENCES,
  NOTIFICATION_PREFERENCE_ITEMS,
  applyLoadedNotificationPreferences,
  applyNotificationSaveFailure,
  applyNotificationSaveSuccess,
  buildNotificationPatchPayload,
  createInitialNotificationPrefsState,
  normalizeNotificationPreferences,
  toggleNotificationDraftKey,
} from "../apps/web/src/lib/notificationPreferences";

test("normalizes default and partial notification preferences safely", () => {
  assert.deepEqual(normalizeNotificationPreferences(null), DEFAULT_NOTIFICATION_PREFERENCES);
  assert.deepEqual(normalizeNotificationPreferences({ ssl_expiry: false }), {
    email_alerts: true,
    weekly_digest: true,
    ssl_expiry: false,
    score_drop: true,
    critical_finding: true,
  });

  // Malformed non-boolean fields fall back to safe defaults
  assert.deepEqual(
    normalizeNotificationPreferences({
      email_alerts: "false" as unknown as boolean,
      weekly_digest: false,
    }),
    {
      email_alerts: true,
      weekly_digest: false,
      ssl_expiry: true,
      score_drop: true,
      critical_finding: true,
    },
  );
});

test("computes minimal PATCH diff against persisted preferences", () => {
  const persisted = { ...DEFAULT_NOTIFICATION_PREFERENCES };
  const draft = { ...persisted, ssl_expiry: false, weekly_digest: false };
  assert.deepEqual(buildNotificationPatchPayload(draft, persisted), {
    weekly_digest: false,
    ssl_expiry: false,
  });
  assert.deepEqual(buildNotificationPatchPayload(persisted, persisted), {});
});

test("state machine guards stale initial fetch, persists success, and rolls back failed saves", () => {
  // 1. User toggles before late initial fetch resolves -> stale fetch must not clobber draft
  let state = createInitialNotificationPrefsState();
  state = toggleNotificationDraftKey(state, "score_drop");
  assert.equal(state.draft.score_drop, false);
  assert.equal(state.dirty, true);
  assert.equal(state.userEdited, true);

  state = applyLoadedNotificationPreferences(state, {
    email_alerts: true,
    weekly_digest: true,
    ssl_expiry: false,
    score_drop: true,
    critical_finding: true,
  });
  assert.equal(state.draft.score_drop, false, "user edit must survive late initial load");
  assert.equal(state.persisted.ssl_expiry, false);

  // 2. Failed save reverts draft back to persisted baseline and records error
  state = applyNotificationSaveFailure(state, "HTTP 500 Internal Server Error");
  assert.equal(state.saving, false);
  assert.equal(state.dirty, false);
  assert.equal(state.draft.score_drop, true);
  assert.equal(state.draft.ssl_expiry, false);
  assert.equal(state.saveError, "HTTP 500 Internal Server Error");

  // 3. Successful save locks in returned preferences
  state = toggleNotificationDraftKey(state, "weekly_digest");
  assert.equal(state.saveError, null);
  state = applyNotificationSaveSuccess(state, {
    ...state.persisted,
    weekly_digest: false,
  });
  assert.equal(state.persisted.weekly_digest, false);
  assert.equal(state.draft.weekly_digest, false);
  assert.equal(state.dirty, false);
  assert.equal(state.userEdited, false);
});

test("settings page and API client wire all 5 categories cleanly with accessibility and error feedback", () => {
  assert.deepEqual(
    NOTIFICATION_PREFERENCE_ITEMS.map((i) => i.key),
    ["email_alerts", "ssl_expiry", "score_drop", "critical_finding", "weekly_digest"],
  );

  const repoRoot = path.resolve(process.cwd());
  const apiSrc = fs.readFileSync(path.join(repoRoot, "apps", "web", "src", "lib", "api.ts"), "utf-8");
  assert.ok(apiSrc.includes('fetchWithAuth("/auth/preferences")'));
  assert.ok(apiSrc.includes('method: "PATCH"'));

  const settingsSrc = fs.readFileSync(
    path.join(repoRoot, "apps", "web", "src", "app", "dashboard", "settings", "page.tsx"),
    "utf-8",
  );
  assert.ok(settingsSrc.includes("api.getNotificationPreferences"));
  assert.ok(settingsSrc.includes("api.updateNotificationPreferences"));
  assert.ok(settingsSrc.includes("prefsSavingRef.current"));
  assert.ok(settingsSrc.includes('role="switch"'));
  assert.ok(settingsSrc.includes("aria-checked={isChecked}"));
  assert.ok(settingsSrc.includes("aria-label={item.switchLabel}"));
  assert.ok(settingsSrc.includes('role="alert"'));
  assert.ok(settingsSrc.includes("loadNotificationPreferences"));
});
