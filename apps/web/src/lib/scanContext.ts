/**
 * Utilities for preserving public scan target domain and scan metadata
 * across registration, email verification, onboarding, and dashboard initial arrival.
 */

const PENDING_SCAN_STORAGE_KEY = "sitesecura_pending_scan";

export interface PendingScanContext {
  domain: string;
  scanId?: string;
  timestamp: number;
}

/**
 * Validates and normalizes a domain string to prevent malicious inputs,
 * scheme injection, localhost targets, and SSRF targets.
 */
export function sanitizeDomain(input?: string | null): string | null {
  if (!input) return null;
  let raw = input.trim();

  // Strip leading protocol if present
  if (raw.startsWith("http://")) raw = raw.slice(7);
  if (raw.startsWith("https://")) raw = raw.slice(8);

  // Strip trailing path, query, or hash
  const slashIdx = raw.indexOf("/");
  if (slashIdx !== -1) raw = raw.slice(0, slashIdx);
  const questionIdx = raw.indexOf("?");
  if (questionIdx !== -1) raw = raw.slice(0, questionIdx);
  const hashIdx = raw.indexOf("#");
  if (hashIdx !== -1) raw = raw.slice(0, hashIdx);

  // Remove port if present
  const colonIdx = raw.indexOf(":");
  if (colonIdx !== -1) raw = raw.slice(0, colonIdx);

  raw = raw.toLowerCase().trim();

  // Reject empty or obvious non-domain inputs
  if (!raw || raw.length < 3 || raw.length > 253) return null;

  // Prohibit loopback, internal subnets, localhost
  if (
    raw === "localhost" ||
    raw.endsWith(".local") ||
    raw.endsWith(".internal") ||
    raw.endsWith(".lan") ||
    raw === "127.0.0.1" ||
    raw.startsWith("127.") ||
    raw.startsWith("10.") ||
    raw.startsWith("192.168.") ||
    raw.startsWith("169.254.") ||
    /^172\.(1[6-9]|2[0-9]|3[0-1])\./.test(raw)
  ) {
    return null;
  }

  // Must contain at least one dot and valid DNS hostname characters
  const domainRegex = /^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$/;
  if (!domainRegex.test(raw)) {
    return null;
  }

  return raw;
}

/**
 * Saves a pending scanned domain and optional scan reference into client storage.
 * Uses both sessionStorage (for tab lifecycle) and localStorage (for OAuth/verification durability).
 */
export function savePendingScan(domain: string, scanId?: string | null): void {
  if (typeof window === "undefined") return;

  const clean = sanitizeDomain(domain);
  if (!clean) return;

  const payload: PendingScanContext = {
    domain: clean,
    scanId: scanId || undefined,
    timestamp: Date.now(),
  };

  try {
    const json = JSON.stringify(payload);
    sessionStorage.setItem(PENDING_SCAN_STORAGE_KEY, json);
    localStorage.setItem(PENDING_SCAN_STORAGE_KEY, json);
  } catch (e) {
    console.warn("Could not save pending scan context to storage:", e);
  }
}

/**
 * Retrieves the pending scanned domain if one exists and is within 24 hours of creation.
 */
export function getPendingScan(): PendingScanContext | null {
  if (typeof window === "undefined") return null;

  try {
    const raw =
      sessionStorage.getItem(PENDING_SCAN_STORAGE_KEY) ||
      localStorage.getItem(PENDING_SCAN_STORAGE_KEY);

    if (!raw) return null;

    const data: PendingScanContext = JSON.parse(raw);
    const clean = sanitizeDomain(data.domain);
    if (!clean) {
      clearPendingScan();
      return null;
    }

    // Expire pending scan after 24 hours (86,400,000 ms)
    if (Date.now() - data.timestamp > 86400000) {
      clearPendingScan();
      return null;
    }

    return {
      domain: clean,
      scanId: data.scanId,
      timestamp: data.timestamp,
    };
  } catch {
    return null;
  }
}

/**
 * Clears the pending scan record from storage.
 */
export function clearPendingScan(): void {
  if (typeof window === "undefined") return;
  try {
    sessionStorage.removeItem(PENDING_SCAN_STORAGE_KEY);
    localStorage.removeItem(PENDING_SCAN_STORAGE_KEY);
  } catch {
    // ignore
  }
}
