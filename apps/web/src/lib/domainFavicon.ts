/**
 * Safe public hostname extraction and first-party favicon resolution helper.
 *
 * Security & privacy design:
 * - Never executes cross-origin HTML fetches or scripts.
 * - Never sends user-typed paths, query parameters, fragments, or credentials.
 * - Blocks localhost, internal TLDs, incomplete domains, non-HTTP(S) schemes,
 *   and raw/private IP addresses before any browser image request is initiated.
 * - Caches resolved outcomes by normalized public hostname with bounded TTLs.
 */

export type FaviconStatus = "idle" | "loading" | "loaded" | "unavailable";

export interface FaviconResolutionState {
  status: FaviconStatus;
  hostname: string | null;
  iconUrl: string | null;
}

interface CacheEntry {
  status: "loaded" | "unavailable";
  iconUrl: string | null;
  expiresAt: number;
}

const HIT_TTL_MS = 10 * 60 * 1000;
const MISS_TTL_MS = 2 * 60 * 1000;
const PROBE_TIMEOUT_MS = 2200;
const MAX_CACHE_ENTRIES = 120;

const BLOCKED_EXACT_HOSTS = new Set([
  "localhost",
  "localhost.localdomain",
  "ip6-localhost",
  "ip6-loopback",
  "local",
  "internal",
  "intranet",
  "broadcasthost",
  "example",
  "invalid",
]);

const BLOCKED_SUFFIXES = [
  ".localhost",
  ".local",
  ".internal",
  ".home",
  ".lan",
  ".corp",
  ".intranet",
  ".arpa",
  ".localdomain",
];

// Valid public domain label/TLD regex after URL/punycode normalization
const PUBLIC_HOSTNAME_REGEX =
  /^(?=.{3,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?:[a-z]{2,63}|xn--[a-z0-9-]{2,59})$/;

const IPV4_REGEX = /^(?:\d{1,3}\.){3}\d{1,3}$/;

const faviconCache = new Map<string, CacheEntry>();
const inFlightLookups = new Map<string, Promise<CacheEntry>>();

function isIpLiteral(host: string): boolean {
  if (IPV4_REGEX.test(host)) return true;
  if (host.includes(":") || host.startsWith("[")) return true;
  // Numeric-only integer/hex IP encodings (e.g. 2130706433 or 0x7f000001)
  if (/^(?:0x[0-9a-f]+|\d+)$/i.test(host)) return true;
  return false;
}

/**
 * Normalizes a raw user URL or domain input into a bare public ASCII hostname.
 * Returns null for incomplete input, malformed hosts, non-HTTP(S) schemes,
 * internal/reserved domains, and raw IP literals.
 */
export function extractPublicHostname(rawInput?: string | null): string | null {
  if (!rawInput || typeof rawInput !== "string") return null;
  const trimmed = rawInput.trim();
  if (!trimmed || trimmed.length > 512) return null;

  // Reject whitespace or markup/control characters
  if (/[\s<>"'`\\]/.test(trimmed)) return null;

  // Reject explicit unsafe URI schemes (even without //)
  if (/^(?:javascript|data|vbscript|file|blob|about|mailto|tel|sms):/i.test(trimmed)) {
    return null;
  }

  // If an explicit scheme:// prefix is present, allow only http:// or https://
  const schemeMatch = trimmed.match(/^([a-zA-Z][a-zA-Z0-9+.-]*):\/\//);
  if (schemeMatch) {
    const scheme = schemeMatch[1].toLowerCase();
    if (scheme !== "http" && scheme !== "https") {
      return null;
    }
    if (/^https?:\/\/?$/i.test(trimmed)) {
      return null;
    }
  }

  const candidateUrl = /^https?:\/\//i.test(trimmed)
    ? trimmed
    : `https://${trimmed}`;

  let parsed: URL;
  try {
    parsed = new URL(candidateUrl);
  } catch {
    return null;
  }

  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    return null;
  }

  // Strip trailing dot and normalize case (URL.hostname already converts IDN -> punycode
  // and excludes port, userinfo, path, query, and hash).
  const hostname = parsed.hostname.replace(/\.+$/, "").toLowerCase();
  if (!hostname) return null;

  if (isIpLiteral(hostname)) return null;
  if (BLOCKED_EXACT_HOSTS.has(hostname)) return null;
  if (BLOCKED_SUFFIXES.some((suffix) => hostname.endsWith(suffix))) {
    return null;
  }

  if (!PUBLIC_HOSTNAME_REGEX.test(hostname)) return null;

  return hostname;
}

/**
 * Normalizes user input cleanly for scanner submission while preserving
 * backward compatibility with `api.startScan(cleanDomain)`.
 */
export function normalizeScannerDomain(rawInput: string): string {
  const trimmed = rawInput.trim();
  const publicHost = extractPublicHostname(trimmed);
  if (publicHost) {
    return publicHost;
  }
  return trimmed
    .replace(/^https?:\/\//i, "")
    .replace(/^[^@/]+@/, "")
    .replace(/[/?#].*$/, "")
    .replace(/:[0-9]+$/, "")
    .trim()
    .toLowerCase();
}

function isSafeImageCandidateUrl(candidate?: string | null): string | null {
  if (!candidate || typeof candidate !== "string") return null;
  try {
    const u = new URL(candidate.trim());
    if (u.protocol !== "http:" && u.protocol !== "https:") return null;
    const host = extractPublicHostname(u.hostname);
    if (!host) return null;
    return u.toString();
  } catch {
    return null;
  }
}

export function buildFaviconCandidates(
  hostname: string,
  explicitIconUrl?: string | null
): string[] {
  const candidates: string[] = [];
  const safeExplicit = isSafeImageCandidateUrl(explicitIconUrl);
  if (safeExplicit) {
    candidates.push(safeExplicit);
  }
  candidates.push(`https://${hostname}/favicon.ico`);
  candidates.push(`https://${hostname}/favicon.png`);
  candidates.push(`https://${hostname}/apple-touch-icon.png`);
  return candidates;
}

function setCachedEntry(key: string, entry: CacheEntry) {
  if (faviconCache.size >= MAX_CACHE_ENTRIES) {
    const oldestKey = faviconCache.keys().next().value;
    if (oldestKey) faviconCache.delete(oldestKey);
  }
  faviconCache.set(key, entry);
}

export function getCachedFavicon(
  hostname: string,
  explicitIconUrl?: string | null
): CacheEntry | null {
  const cacheKey = explicitIconUrl ? `${hostname}|${explicitIconUrl}` : hostname;
  const cached = faviconCache.get(cacheKey);
  if (!cached) return null;
  if (Date.now() > cached.expiresAt) {
    faviconCache.delete(cacheKey);
    return null;
  }
  return cached;
}

function probeSingleImage(url: string, timeoutMs: number): Promise<boolean> {
  return new Promise((resolve) => {
    if (typeof window === "undefined" || typeof Image === "undefined") {
      resolve(false);
      return;
    }

    let settled = false;
    const img = new Image();
    img.referrerPolicy = "no-referrer";
    img.decoding = "async";

    const cleanup = () => {
      img.onload = null;
      img.onerror = null;
      clearTimeout(timer);
    };

    const finish = (ok: boolean) => {
      if (settled) return;
      settled = true;
      cleanup();
      resolve(ok);
    };

    const timer = setTimeout(() => {
      img.src = "";
      finish(false);
    }, timeoutMs);

    img.onload = () => {
      const validDimensions = img.naturalWidth > 0 && img.naturalHeight > 0;
      finish(validDimensions);
    };

    img.onerror = () => {
      finish(false);
    };

    img.src = url;
  });
}

/**
 * Resolves and caches a first-party favicon URL for a validated public hostname.
 * Concurrent lookups for the same hostname share one in-flight promise.
 */
export async function resolveWebsiteFavicon(
  hostname: string,
  explicitIconUrl?: string | null
): Promise<CacheEntry> {
  const cacheKey = explicitIconUrl ? `${hostname}|${explicitIconUrl}` : hostname;
  const existing = getCachedFavicon(hostname, explicitIconUrl);
  if (existing) return existing;

  const pending = inFlightLookups.get(cacheKey);
  if (pending) return pending;

  const lookupPromise = (async (): Promise<CacheEntry> => {
    const candidates = buildFaviconCandidates(hostname, explicitIconUrl);
    for (const candidateUrl of candidates) {
      const ok = await probeSingleImage(candidateUrl, PROBE_TIMEOUT_MS);
      if (ok) {
        const hit: CacheEntry = {
          status: "loaded",
          iconUrl: candidateUrl,
          expiresAt: Date.now() + HIT_TTL_MS,
        };
        setCachedEntry(cacheKey, hit);
        return hit;
      }
    }

    const miss: CacheEntry = {
      status: "unavailable",
      iconUrl: null,
      expiresAt: Date.now() + MISS_TTL_MS,
    };
    setCachedEntry(cacheKey, miss);
    return miss;
  })().finally(() => {
    inFlightLookups.delete(cacheKey);
  });

  inFlightLookups.set(cacheKey, lookupPromise);
  return lookupPromise;
}

export function clearFaviconCacheForTesting(): void {
  faviconCache.clear();
  inFlightLookups.clear();
}
