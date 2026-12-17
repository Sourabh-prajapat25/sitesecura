export type SupportedCurrency = "inr" | "usd";

const PREFERRED_CURRENCY_STORAGE_KEY = "sitesecura_preferred_currency";

export function normalizeCurrencyParam(raw?: string | null): SupportedCurrency | null {
  if (!raw || typeof raw !== "string") return null;
  const cleaned = raw.trim().toLowerCase();
  if (cleaned === "inr" || cleaned === "usd") {
    return cleaned;
  }
  return null;
}

export function resolveCurrencyWithDefault(
  raw?: string | null,
  fallback: SupportedCurrency = "inr"
): SupportedCurrency {
  return normalizeCurrencyParam(raw) ?? fallback;
}

export function sanitizeInternalRedirect(
  target?: string | null,
  defaultPath: string | null = null
): string | null {
  if (!target || typeof target !== "string") return defaultPath;
  const trimmed = target.trim();
  if (
    trimmed.startsWith("/") &&
    !trimmed.startsWith("//") &&
    !trimmed.includes("\\") &&
    !/[\x00-\x1f\x7f]/.test(trimmed)
  ) {
    return trimmed;
  }
  return defaultPath;
}

export function savePreferredCurrency(currency?: string | null): void {
  const norm = normalizeCurrencyParam(currency);
  if (!norm || typeof window === "undefined") return;
  try {
    window.sessionStorage.setItem(PREFERRED_CURRENCY_STORAGE_KEY, norm);
  } catch {
    // Ignore storage unavailability
  }
}

export function readPreferredCurrency(): SupportedCurrency | null {
  if (typeof window === "undefined") return null;
  try {
    return normalizeCurrencyParam(window.sessionStorage.getItem(PREFERRED_CURRENCY_STORAGE_KEY));
  } catch {
    return null;
  }
}

export interface AuthFlowUrlParams {
  plan?: string | null;
  interval?: string | null;
  currency?: string | null;
  domain?: string | null;
  scanId?: string | null;
  redirect?: string | null;
}

export function buildAuthFlowUrl(basePath: string, opts: AuthFlowUrlParams = {}): string {
  const [pathname, existingQuery] = basePath.split("?", 2);
  const params = new URLSearchParams(existingQuery || "");

  if (opts.plan) params.set("plan", opts.plan.trim().toLowerCase());
  if (opts.interval) params.set("interval", opts.interval.trim().toLowerCase());

  const cleanCurrency = normalizeCurrencyParam(opts.currency);
  if (cleanCurrency) {
    params.set("currency", cleanCurrency);
  } else if (opts.currency !== undefined) {
    const existingCurr = normalizeCurrencyParam(params.get("currency"));
    if (!existingCurr) params.delete("currency");
  }

  if (opts.domain) params.set("domain", opts.domain);
  if (opts.scanId) params.set("scan_id", opts.scanId);

  const safeRedirect = sanitizeInternalRedirect(opts.redirect, null);
  if (safeRedirect) {
    params.set("redirect", safeRedirect);
  }

  const queryStr = params.toString();
  return queryStr ? `${pathname}?${queryStr}` : pathname;
}
