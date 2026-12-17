import type { NotificationPreferences } from "@/types";

export const DEFAULT_NOTIFICATION_PREFERENCES: NotificationPreferences = {
  email_alerts: true,
  weekly_digest: true,
  ssl_expiry: true,
  score_drop: true,
  critical_finding: true,
};

export interface NotificationPreferenceItem {
  key: keyof NotificationPreferences;
  title: string;
  description: string;
  switchLabel: string;
  dependsOnMaster?: boolean;
}

export const NOTIFICATION_PREFERENCE_ITEMS: NotificationPreferenceItem[] = [
  {
    key: "email_alerts",
    title: "Monitoring Security Alert Emails",
    description:
      "Master toggle for instant monitoring alert emails. Billing receipts, security verification, and account notices are always delivered.",
    switchLabel: "Toggle Monitoring Security Alert Emails",
  },
  {
    key: "ssl_expiry",
    title: "SSL Expiration Alerts",
    description:
      "Receive instant alerts when an SSL certificate approaches expiration (<= 14 days).",
    switchLabel: "Toggle SSL Expiration Alerts",
    dependsOnMaster: true,
  },
  {
    key: "score_drop",
    title: "Security Score Drop Alerts",
    description:
      "Receive alerts when a monitored domain security score drops significantly (> 10 pts).",
    switchLabel: "Toggle Security Score Drop Alerts",
    dependsOnMaster: true,
  },
  {
    key: "critical_finding",
    title: "Critical Vulnerability Alerts",
    description:
      "Receive urgent alerts when critical security vulnerabilities or exposed high-risk findings are detected.",
    switchLabel: "Toggle Critical Vulnerability Alerts",
    dependsOnMaster: true,
  },
  {
    key: "weekly_digest",
    title: "Weekly Security Summary",
    description:
      "Receive a weekly overview of your security posture improvements and resolved issues.",
    switchLabel: "Toggle Weekly Security Summary",
  },
];

export function normalizeNotificationPreferences(
  raw?: Partial<NotificationPreferences> | null,
): NotificationPreferences {
  const normalized: NotificationPreferences = { ...DEFAULT_NOTIFICATION_PREFERENCES };
  if (!raw || typeof raw !== "object") {
    return normalized;
  }
  (Object.keys(DEFAULT_NOTIFICATION_PREFERENCES) as Array<keyof NotificationPreferences>).forEach(
    (key) => {
      if (typeof raw[key] === "boolean") {
        normalized[key] = raw[key] as boolean;
      }
    },
  );
  return normalized;
}

export function buildNotificationPatchPayload(
  draft: NotificationPreferences,
  persisted: NotificationPreferences,
): Partial<NotificationPreferences> {
  const diff: Partial<NotificationPreferences> = {};
  (Object.keys(DEFAULT_NOTIFICATION_PREFERENCES) as Array<keyof NotificationPreferences>).forEach(
    (key) => {
      if (draft[key] !== persisted[key]) {
        diff[key] = draft[key];
      }
    },
  );
  return diff;
}

export interface NotificationPrefsUiState {
  persisted: NotificationPreferences;
  draft: NotificationPreferences;
  loading: boolean;
  saving: boolean;
  dirty: boolean;
  userEdited: boolean;
  loadError: string | null;
  saveError: string | null;
}

export function createInitialNotificationPrefsState(): NotificationPrefsUiState {
  return {
    persisted: { ...DEFAULT_NOTIFICATION_PREFERENCES },
    draft: { ...DEFAULT_NOTIFICATION_PREFERENCES },
    loading: false,
    saving: false,
    dirty: false,
    userEdited: false,
    loadError: null,
    saveError: null,
  };
}

export function applyLoadedNotificationPreferences(
  state: NotificationPrefsUiState,
  fetched?: Partial<NotificationPreferences> | null,
): NotificationPrefsUiState {
  const normalized = normalizeNotificationPreferences(fetched);
  // Ignore stale initial fetch responses if user has already modified or saved toggles locally.
  if (state.userEdited) {
    return {
      ...state,
      persisted: normalized,
      loading: false,
      loadError: null,
    };
  }
  return {
    ...state,
    persisted: normalized,
    draft: { ...normalized },
    loading: false,
    dirty: false,
    loadError: null,
  };
}

export function toggleNotificationDraftKey(
  state: NotificationPrefsUiState,
  key: keyof NotificationPreferences,
): NotificationPrefsUiState {
  const nextDraft: NotificationPreferences = {
    ...state.draft,
    [key]: !state.draft[key],
  };
  const changed =
    Object.keys(buildNotificationPatchPayload(nextDraft, state.persisted)).length > 0;
  return {
    ...state,
    draft: nextDraft,
    dirty: changed,
    userEdited: true,
    saveError: null,
  };
}

export function applyNotificationSaveSuccess(
  state: NotificationPrefsUiState,
  saved?: Partial<NotificationPreferences> | null,
): NotificationPrefsUiState {
  const normalized = normalizeNotificationPreferences(saved ?? state.draft);
  return {
    ...state,
    persisted: normalized,
    draft: { ...normalized },
    saving: false,
    dirty: false,
    userEdited: false,
    saveError: null,
  };
}

export function applyNotificationSaveFailure(
  state: NotificationPrefsUiState,
  errorMessage: string,
): NotificationPrefsUiState {
  // Revert optimistic draft back to last backend-confirmed state so UI never misleads the user.
  return {
    ...state,
    draft: { ...state.persisted },
    saving: false,
    dirty: false,
    saveError: errorMessage,
  };
}
