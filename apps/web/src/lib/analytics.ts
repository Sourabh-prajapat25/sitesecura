import { api } from "./api";
import { ContentAnalyticsEventCreate } from "@/types";

const UTM_STORAGE_KEY = "sitesecura_utm_attribution";
const OPT_OUT_STORAGE_KEY = "sitesecura_analytics_opt_out";
const EVENT_DEDUPE_PREFIX = "sitesecura_evt_";
const EMAIL_PATTERN = /\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi;

const inMemoryDedupe = new Set<string>();

export interface UtmAttribution {
  utm_source?: string;
  utm_medium?: string;
  utm_campaign?: string;
  utm_content?: string;
  utm_term?: string;
  captured_at: string;
}

/**
 * Strip accidental PII (email addresses) and enforce bounded metadata length.
 */
function sanitizeAnalyticsText(value?: string | null, maxLen = 120): string | undefined {
  if (!value || typeof value !== "string") return undefined;
  const cleaned = value.trim().replace(EMAIL_PATTERN, "[redacted]");
  if (!cleaned) return undefined;
  return cleaned.slice(0, maxLen);
}

/**
 * Check whether first-party non-PII analytics is enabled in the browser.
 */
export function isAnalyticsAllowed(): boolean {
  if (typeof window === "undefined") return false;
  try {
    if (window.localStorage?.getItem(OPT_OUT_STORAGE_KEY) === "true") {
      return false;
    }
  } catch {
    // Storage unavailable in private contexts; continue safely without persistent cookies
  }
  return true;
}

export function setAnalyticsOptOut(optOut: boolean): void {
  if (typeof window === "undefined") return;
  try {
    if (optOut) {
      window.localStorage?.setItem(OPT_OUT_STORAGE_KEY, "true");
    } else {
      window.localStorage?.removeItem(OPT_OUT_STORAGE_KEY);
    }
  } catch {
    // Fail silently
  }
}

/**
 * Capture UTM query parameters on landing and persist cleanly in sessionStorage (zero PII).
 */
export function captureUtmAttribution(): UtmAttribution | null {
  if (typeof window === "undefined" || !isAnalyticsAllowed()) return null;

  try {
    const params = new URLSearchParams(window.location.search || "");
    const utmSource = sanitizeAnalyticsText(params.get("utm_source"), 64);
    const utmMedium = sanitizeAnalyticsText(params.get("utm_medium"), 64);
    const utmCampaign = sanitizeAnalyticsText(params.get("utm_campaign"), 100);
    const utmContent = sanitizeAnalyticsText(params.get("utm_content"), 100);
    const utmTerm = sanitizeAnalyticsText(params.get("utm_term"), 100);

    if (utmSource || utmMedium || utmCampaign || utmContent || utmTerm) {
      const attribution: UtmAttribution = {
        ...(utmSource ? { utm_source: utmSource } : {}),
        ...(utmMedium ? { utm_medium: utmMedium } : {}),
        ...(utmCampaign ? { utm_campaign: utmCampaign } : {}),
        ...(utmContent ? { utm_content: utmContent } : {}),
        ...(utmTerm ? { utm_term: utmTerm } : {}),
        captured_at: new Date().toISOString(),
      };
      window.sessionStorage?.setItem(UTM_STORAGE_KEY, JSON.stringify(attribution));
      return attribution;
    }
  } catch {
    // Non-blocking
  }
  return getStoredUtmAttribution();
}

export function getStoredUtmAttribution(): UtmAttribution | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage?.getItem(UTM_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as UtmAttribution;
    return parsed && typeof parsed === "object" ? parsed : null;
  } catch {
    return null;
  }
}

export function trackContentEvent(event: ContentAnalyticsEventCreate): void {
  if (typeof window === "undefined" || !isAnalyticsAllowed()) return;

  const utm = captureUtmAttribution();
  const utmSourceLabel = utm?.utm_source
    ? utm.utm_medium
      ? `${utm.utm_source}:${utm.utm_medium}`
      : utm.utm_source
    : undefined;

  const rawPath = event.path || window.location.pathname;
  const safePath = sanitizeAnalyticsText(rawPath.split("?")[0], 255);
  const safeReferrer =
    event.referrer !== undefined
      ? sanitizeAnalyticsText(event.referrer, 255)
      : sanitizeAnalyticsText(document.referrer || undefined, 255);

  const payload: ContentAnalyticsEventCreate = {
    event_name: event.event_name,
    content_type: sanitizeAnalyticsText(event.content_type, 50),
    content_id: sanitizeAnalyticsText(event.content_id, 200),
    path: safePath,
    referrer: safeReferrer,
    source: sanitizeAnalyticsText(event.source || utmSourceLabel, 100),
    campaign: sanitizeAnalyticsText(event.campaign || utm?.utm_campaign, 100),
  };

  try {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";
    const endpoint = `${apiUrl}/analytics/events`;

    if (typeof navigator !== "undefined" && navigator.sendBeacon) {
      const blob = new Blob([JSON.stringify(payload)], { type: "application/json" });
      const sent = navigator.sendBeacon(endpoint, blob);
      if (!sent) {
        api.recordContentAnalyticsEvent(payload).catch(() => {});
      }
    } else {
      api.recordContentAnalyticsEvent(payload).catch(() => {});
    }
  } catch {
    // Non-blocking: fail silently
  }
}

/**
 * Fires a conversion funnel event at most once per browser session (or persistently across
 * browser sessions via localStorage when persistLocal=true) for a given dedupe key.
 * Prevents duplicate mount, polling, StrictMode, or receipt-reload emissions.
 */
export function trackFunnelEventOnce(
  dedupeKey: string,
  event: ContentAnalyticsEventCreate,
  options?: { persistLocal?: boolean }
): void {
  if (typeof window === "undefined" || !isAnalyticsAllowed()) return;

  const normalizedKey = `${event.event_name}:${dedupeKey}`;
  if (inMemoryDedupe.has(normalizedKey)) return;

  try {
    const storageKey = `${EVENT_DEDUPE_PREFIX}${normalizedKey}`;
    if (
      window.sessionStorage?.getItem(storageKey) ||
      (options?.persistLocal && window.localStorage?.getItem(storageKey))
    ) {
      inMemoryDedupe.add(normalizedKey);
      return;
    }
    inMemoryDedupe.add(normalizedKey);
    window.sessionStorage?.setItem(storageKey, "1");
    if (options?.persistLocal) {
      window.localStorage?.setItem(storageKey, "1");
    }
  } catch {
    inMemoryDedupe.add(normalizedKey);
  }

  trackContentEvent(event);
}
