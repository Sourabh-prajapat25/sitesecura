import type { CheckoutSessionResponse, SessionStatusResponse } from "@/types";
import type { SupportedCurrency } from "@/lib/currency";

function normalizeCheckoutCurrency(raw?: string | null): SupportedCurrency | null {
  if (!raw || typeof raw !== "string") return null;
  const cleaned = raw.trim().toLowerCase();
  if (cleaned === "inr" || cleaned === "usd") return cleaned;
  return null;
}

const DEFAULT_TRUSTED_DODO_HOSTS = ["dodopayments.com", "checkout.dodopayments.com", "test.checkout.dodopayments.com"];
const TRUSTED_PORTAL_HOSTS = ["billing.stripe.com", "dodopayments.com", "sitesecura.com", "app.sitesecura.com"];

function parseConfiguredHosts(raw?: string | null): string[] {
  if (!raw || typeof raw !== "string") return [];
  return raw
    .split(",")
    .map((h) => h.trim().toLowerCase().replace(/^\.+/, ""))
    .filter(Boolean);
}

/**
 * Validates that a Dodo Payments hosted checkout URL is strictly HTTPS,
 * free of embedded userinfo/whitespace/control characters, and hosted on
 * Dodo Payments (`*.dodopayments.com`) or an explicitly configured host allowlist.
 */
export function isTrustedDodoCheckoutUrl(
  rawUrl?: string | null,
  extraAllowedHosts: string[] = parseConfiguredHosts(
    typeof process !== "undefined" ? process.env.NEXT_PUBLIC_DODO_CHECKOUT_HOSTS : undefined
  )
): boolean {
  if (!rawUrl || typeof rawUrl !== "string") return false;
  const trimmed = rawUrl.trim();
  if (!trimmed || /[\s\x00-\x1f\x7f\\]/.test(trimmed)) return false;

  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    return false;
  }

  if (parsed.protocol !== "https:") return false;
  if (parsed.username || parsed.password) return false;

  const host = parsed.hostname.toLowerCase().replace(/\.$/, "");
  if (!host) return false;

  const allowedBases = [...DEFAULT_TRUSTED_DODO_HOSTS, ...extraAllowedHosts];
  return allowedBases.some((allowed) => host === allowed || host.endsWith(`.${allowed}`));
}

/**
 * Validates billing customer portal redirect destinations (internal relative paths
 * or verified Stripe / Dodo / SiteSecura HTTPS hosts).
 */
export function isTrustedBillingPortalUrl(rawUrl?: string | null): boolean {
  if (!rawUrl || typeof rawUrl !== "string") return false;
  const trimmed = rawUrl.trim();
  if (!trimmed || /[\s\x00-\x1f\x7f\\]/.test(trimmed)) return false;
  if (trimmed.startsWith("/") && !trimmed.startsWith("//")) return true;

  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    return false;
  }
  if (parsed.protocol !== "https:") return false;
  if (parsed.username || parsed.password) return false;
  const host = parsed.hostname.toLowerCase().replace(/\.$/, "");
  return TRUSTED_PORTAL_HOSTS.some((allowed) => host === allowed || host.endsWith(`.${allowed}`));
}

export function formatProviderDisplayName(provider?: string | null): string {
  const norm = (provider || "").trim().toLowerCase();
  if (norm === "razorpay") return "Razorpay";
  if (norm === "dodo") return "Dodo Payments";
  if (norm === "stripe") return "Stripe";
  if (norm === "none") return "None";
  return "authorized billing gateway";
}

export function formatAmountFromMinorUnits(
  amountMinor?: number | null,
  currency?: string | null
): string | null {
  if (typeof amountMinor !== "number" || !Number.isFinite(amountMinor) || amountMinor <= 0) {
    return null;
  }
  const curr = normalizeCheckoutCurrency(currency) || "usd";
  const major = amountMinor / 100;
  if (curr === "inr") {
    return `₹${major.toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
  }
  return `$${major.toLocaleString("en-US", {
    minimumFractionDigits: Number.isInteger(major) ? 0 : 2,
    maximumFractionDigits: 2,
  })}`;
}

export interface UnifiedCheckoutActionResult {
  kind: "free" | "razorpay" | "redirect";
  response?: CheckoutSessionResponse;
  redirectUrl?: string;
}

/**
 * Initiates a paid checkout session via the authoritative backend API and
 * routes Razorpay (INR) vs. Dodo hosted checkout (USD) cleanly.
 * Never constructs provider URLs client-side or overrides backend provider policy.
 */
export async function initiatePaidCheckout(opts: {
  planId: string;
  interval: "month" | "year";
  currency: SupportedCurrency;
  createSession: (
    plan: string,
    interval: string,
    currency: SupportedCurrency
  ) => Promise<CheckoutSessionResponse>;
  navigateExternal?: (url: string) => void;
}): Promise<UnifiedCheckoutActionResult> {
  const cleanPlan = opts.planId.trim().toLowerCase();
  if (!cleanPlan || cleanPlan === "free") {
    return { kind: "free" };
  }

  const res = await opts.createSession(cleanPlan, opts.interval, opts.currency);
  const provider = (res.provider || "").trim().toLowerCase();

  if (provider === "razorpay" && res.subscription_id) {
    return { kind: "razorpay", response: res };
  }

  if (res.checkout_url) {
    if (provider === "dodo" && !isTrustedDodoCheckoutUrl(res.checkout_url)) {
      throw new Error(
        "Untrusted checkout redirect URL returned by billing service. Please retry or contact support."
      );
    }
    if (!res.checkout_url.startsWith("/") && !isTrustedDodoCheckoutUrl(res.checkout_url)) {
      // Allow same-origin / non-Dodo dev mock redirect only when explicitly HTTPS or relative
      let parsed: URL | null = null;
      try {
        parsed = new URL(res.checkout_url);
      } catch {
        parsed = null;
      }
      if (!parsed || (parsed.protocol !== "https:" && process.env.NODE_ENV === "production")) {
        throw new Error("Invalid checkout redirect URL returned by billing service.");
      }
    }
    if (opts.navigateExternal) {
      opts.navigateExternal(res.checkout_url);
    } else if (typeof window !== "undefined") {
      window.location.assign(res.checkout_url);
    }
    return { kind: "redirect", response: res, redirectUrl: res.checkout_url };
  }

  throw new Error("Billing service did not return a valid checkout session.");
}

/**
 * Extracts only server-supported correlation identifiers (`session_ref` / `session_id`)
 * from return URL query parameters. Untrusted `success=true`, `amount`, or `plan` params
 * are strictly ignored.
 */
export function extractSessionCorrelationCandidates(searchParams: {
  get: (key: string) => string | null;
}): string[] {
  const candidates: string[] = [];
  const rawRef = (searchParams.get("session_ref") || "").trim();
  const rawId = (searchParams.get("session_id") || "").trim();

  if (rawRef) candidates.push(rawRef);
  if (rawId && rawId !== rawRef) candidates.push(rawId);
  return candidates;
}

export type BillingVerificationState =
  | "verifying"
  | "active"
  | "pending"
  | "failed"
  | "canceled"
  | "expired"
  | "unverified"
  | "unavailable"
  | "auth_expired";

export interface BillingVerificationResult {
  state: BillingVerificationState;
  data?: SessionStatusResponse;
  errorMessage?: string;
}

export function classifySessionStatusError(err: unknown): BillingVerificationState {
  const statusCode =
    typeof err === "object" && err !== null && "status" in err && typeof (err as any).status === "number"
      ? (err as any).status
      : null;

  if (statusCode === 401) return "auth_expired";
  if (statusCode === 400 || statusCode === 403 || statusCode === 404) return "unverified";
  return "unavailable";
}

export const POLL_BACKOFF_DELAYS_MS = [800, 1500, 2000, 3000, 4000, 5000, 5000];

function waitWithAbort(ms: number, signal?: AbortSignal): Promise<boolean> {
  return new Promise((resolve) => {
    if (signal?.aborted) {
      resolve(false);
      return;
    }
    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve(true);
    }, ms);
    const onAbort = () => {
      clearTimeout(timer);
      resolve(false);
    };
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

/**
 * Performs sequential, bounded session-status verification with controlled backoff.
 * Guarantees no overlapping requests, immediate termination on confirmed/failed/expired/canceled
 * states, abort safety on unmount, and zero false-success fallbacks on timeouts or network errors.
 */
export async function pollBillingSessionVerification(opts: {
  candidates: string[];
  fetchSessionStatus: (sessionId: string) => Promise<SessionStatusResponse>;
  backoffDelaysMs?: number[];
  signal?: AbortSignal;
  onAttempt?: (attempt: number, maxAttempts: number) => void;
}): Promise<BillingVerificationResult> {
  const candidates = opts.candidates.filter(Boolean);
  if (candidates.length === 0) {
    return {
      state: "unverified",
      errorMessage: "No verified checkout session reference was provided.",
    };
  }

  const delays = opts.backoffDelaysMs ?? POLL_BACKOFF_DELAYS_MS;
  const maxAttempts = delays.length + 1;
  let activeIdx = 0;

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    if (opts.signal?.aborted) {
      return { state: "verifying" };
    }
    opts.onAttempt?.(attempt, maxAttempts);

    try {
      const targetRef = candidates[activeIdx];
      const res = await opts.fetchSessionStatus(targetRef);
      if (opts.signal?.aborted) {
        return { state: "verifying" };
      }

      const normStatus = (res.status || "").trim().toLowerCase();
      if (normStatus === "complete" || res.is_active === true) {
        return { state: "active", data: res };
      }
      if (normStatus === "failed") {
        return { state: "failed", data: res };
      }
      if (normStatus === "canceled" || normStatus === "cancelled") {
        return { state: "canceled", data: res };
      }
      if (normStatus === "expired") {
        return { state: "expired", data: res };
      }
      // Still pending; fall through to bounded delay if attempts remain
      if (attempt === maxAttempts) {
        return { state: "pending", data: res };
      }
    } catch (err: any) {
      if (opts.signal?.aborted || err?.name === "AbortError") {
        return { state: "verifying" };
      }

      const classified = classifySessionStatusError(err);
      if (classified === "unverified" && activeIdx + 1 < candidates.length) {
        // Fallback from session_ref -> session_id (or vice versa) cleanly once
        activeIdx += 1;
        continue;
      }

      if (classified === "auth_expired" || classified === "unverified") {
        return {
          state: classified,
          errorMessage: err?.message || "Unable to verify checkout session.",
        };
      }

      if (attempt === maxAttempts) {
        return {
          state: "unavailable",
          errorMessage:
            err?.message ||
            "Billing verification service is temporarily unavailable. Your payment was not lost—please retry shortly.",
        };
      }
    }

    const delayMs = delays[attempt - 1] ?? 5000;
    const shouldContinue = await waitWithAbort(delayMs, opts.signal);
    if (!shouldContinue) {
      return { state: "verifying" };
    }
  }

  return { state: "pending" };
}
