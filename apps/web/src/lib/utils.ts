import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function getRiskBadgeColor(risk?: string): string {
  switch (risk) {
    case "Excellent":
      return "bg-emerald-50 text-emerald-800 dark:bg-emerald-500/10 dark:text-emerald-400 border-emerald-200 dark:border-emerald-500/20";
    case "Good":
      return "bg-green-50 text-green-800 dark:bg-green-500/10 dark:text-green-400 border-green-200 dark:border-green-500/20";
    case "Medium Risk":
      return "bg-amber-50 text-amber-900 dark:bg-amber-500/10 dark:text-amber-400 border-amber-200 dark:border-amber-500/20";
    case "High Risk":
      return "bg-orange-50 text-orange-900 dark:bg-orange-500/10 dark:text-orange-400 border-orange-200 dark:border-orange-500/20";
    case "Critical Risk":
      return "bg-red-50 text-red-900 dark:bg-red-500/10 dark:text-red-400 border-red-200 dark:border-red-500/20";
    default:
      return "bg-slate-100 text-slate-700 dark:bg-slate-500/10 dark:text-slate-400 border-slate-200 dark:border-slate-500/20";
  }
}

export function getScoreRingColor(score: number): string {
  if (score >= 90) return "#10b981"; // emerald-500
  if (score >= 75) return "#22c55e"; // green-500
  if (score >= 60) return "#f59e0b"; // amber-500
  if (score >= 40) return "#f97316"; // orange-500
  return "#ef4444";                 // red-500
}

/**
 * Resolves a media URL, ensuring relative API media paths (/api/v1/media/...)
 * are mapped to the active API backend host when running in separate origins (dev/prod).
 */
export function resolveMediaUrl(url?: string | null): string {
  if (!url || typeof url !== "string") return "";
  const trimmed = url.trim();
  if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
    return trimmed;
  }
  // Frontend public static assets live on the Next.js origin, not the FastAPI origin
  if (
    trimmed.startsWith("/og/") ||
    trimmed.startsWith("/brand/") ||
    trimmed === "/favicon.ico"
  ) {
    return trimmed;
  }
  if (trimmed.startsWith("/")) {
    const apiBase = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";
    const origin = apiBase.replace(/\/api\/v1\/?$/, "");
    return origin ? `${origin}${trimmed}` : trimmed;
  }
  return trimmed;
}

/**
 * Normalizes SiteSecura media paths so Next.js <Image> routes same-site /api/v1/media/...
 * assets through the internal Next.js rewrite without hitting loopback IP restrictions.
 */
function normalizeBlogImageForNextImage(rawUrl?: string | null): string {
  if (!rawUrl || typeof rawUrl !== "string") return "";
  const trimmed = rawUrl.trim();
  if (!trimmed) return "";

  if (
    trimmed.startsWith("/api/v1/media/") ||
    trimmed.startsWith("/og/") ||
    trimmed.startsWith("/brand/") ||
    trimmed === "/favicon.ico"
  ) {
    return trimmed;
  }

  try {
    const parsed = new URL(trimmed);
    if (
      parsed.pathname.startsWith("/api/v1/media/") &&
      (parsed.hostname === "localhost" ||
        parsed.hostname === "127.0.0.1" ||
        parsed.hostname === "api" ||
        parsed.hostname === "sitesecura.com" ||
        parsed.hostname.endsWith(".sitesecura.com"))
    ) {
      return `${parsed.pathname}${parsed.search}`;
    }
  } catch {
    // Non-URL string; fall through to standard resolution
  }

  return resolveMediaUrl(trimmed);
}

/**
 * Resolves the optimal blog card image URL, preferring the 640px WebP card derivative
 * when available, then the optimized WebP hero, then the original image.
 */
export function resolveBlogCardImageUrl(post: {
  featured_image?: string | null;
  featured_media?: {
    thumbnail_url?: string | null;
    optimized_url?: string | null;
    public_url?: string | null;
  } | null;
}): string {
  const candidate =
    post.featured_media?.thumbnail_url ||
    post.featured_media?.optimized_url ||
    post.featured_media?.public_url ||
    post.featured_image ||
    "";
  return normalizeBlogImageForNextImage(candidate);
}

/**
 * Resolves the optimal blog hero/featured image URL, preferring the 1200px WebP derivative
 * when available, then the original media public URL or featured_image string.
 */
export function resolveBlogHeroImageUrl(post: {
  featured_image?: string | null;
  featured_media?: {
    optimized_url?: string | null;
    public_url?: string | null;
  } | null;
}): string {
  const candidate =
    post.featured_media?.optimized_url ||
    post.featured_media?.public_url ||
    post.featured_image ||
    "";
  return normalizeBlogImageForNextImage(candidate);
}

/**
 * Returns true when an external URL host is not covered by Next.js remotePatterns
 * and should bypass /_next/image optimization rather than throwing a runtime error.
 */
export function isUnconfiguredExternalImage(src: string): boolean {
  if (!src || src.startsWith("/")) return false;
  try {
    const { hostname } = new URL(src);
    return !(
      hostname === "sitesecura.com" ||
      hostname.endsWith(".sitesecura.com") ||
      hostname === "localhost" ||
      hostname === "127.0.0.1" ||
      hostname === "api"
    );
  } catch {
    return false;
  }
}

/**
 * Resolves an author avatar URL for Next.js <Image> without triggering loopback restrictions.
 */
export function resolveBlogAvatarUrl(rawUrl?: string | null): string {
  return normalizeBlogImageForNextImage(rawUrl);
}
