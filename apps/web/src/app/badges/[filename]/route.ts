import { NextRequest, NextResponse } from "next/server";
import { getSiteUrl } from "@/lib/seo";

/**
 * Next.js Dynamic Route Handler for /badges/[filename] (VB-4 & SB-1.1 Hardened)
 * Serves dynamic SiteSecura Verified SVG badges through Next.js.
 * Provides resilient application-layer handling with strict HTTP status semantics:
 * - 200 OK + SVG + adaptive cache for verified/unverified/expired/revoked badges
 * - 503 Service Unavailable + no-store cache when backend is down/unreachable
 * - 400 Bad Request + no-store cache for invalid tokens or non-.svg extensions
 */
export async function GET(
  request: NextRequest,
  { params }: { params: { filename: string } }
) {
  const rawFilename = params.filename || "";

  // 1. Strict filename and token validation
  // Filename must end with .svg and token must be 8-128 chars alphanumeric / hyphen / underscore
  const match = rawFilename.match(/^([a-zA-Z0-9_-]{8,128})\.svg$/i);
  if (!match) {
    return new NextResponse("Invalid badge request: filename must be {token}.svg with valid token format", {
      status: 400,
      headers: {
        "Content-Type": "text/plain; charset=utf-8",
        "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
        "X-Content-Type-Options": "nosniff",
      },
    });
  }

  const token = match[1];

  // 2. Strict style parameter validation
  const searchParams = request.nextUrl.searchParams;
  const styleParam = searchParams.get("style")?.toLowerCase();
  const style: "standard" | "compact" = styleParam === "compact" ? "compact" : "standard";

  // 3. Resolve candidate backend API base endpoints
  const rawInternal = process.env.INTERNAL_API_URL?.trim();
  const rawPublic = process.env.NEXT_PUBLIC_API_URL?.trim();

  const candidateBases: string[] = [];
  if (rawInternal && (rawInternal.startsWith("http://") || rawInternal.startsWith("https://"))) {
    candidateBases.push(rawInternal.replace(/\/+$/, ""));
  }
  if (rawPublic && (rawPublic.startsWith("http://") || rawPublic.startsWith("https://"))) {
    candidateBases.push(rawPublic.replace(/\/+$/, ""));
  }
  candidateBases.push("http://api:8000/api/v1");
  candidateBases.push("http://api:8000");

  if (process.env.NODE_ENV !== "production") {
    candidateBases.push("http://127.0.0.1:8000/api/v1");
    candidateBases.push("http://127.0.0.1:8000");
    candidateBases.push("http://localhost:8000/api/v1");
  }

  const uniqueBases = Array.from(new Set(candidateBases));

  // Build target endpoints (trying /public/badges/ and /badges/ root)
  const candidateEndpoints: string[] = [];
  for (const base of uniqueBases) {
    if (base.endsWith("/api/v1")) {
      candidateEndpoints.push(`${base}/public/badges/${encodeURIComponent(token)}.svg?style=${style}`);
    } else {
      candidateEndpoints.push(`${base}/badges/${encodeURIComponent(token)}.svg?style=${style}`);
      candidateEndpoints.push(`${base}/api/v1/public/badges/${encodeURIComponent(token)}.svg?style=${style}`);
    }
  }

  let upstreamResponse: Response | null = null;
  let upstreamSvgText: string | null = null;

  for (const endpoint of candidateEndpoints) {
    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 4000);

      const res = await fetch(endpoint, {
        cache: "no-store",
        redirect: "error",
        signal: controller.signal,
        headers: {
          Accept: "image/svg+xml",
          "X-Forwarded-For": request.headers.get("x-forwarded-for") || "127.0.0.1",
        },
      });
      clearTimeout(timeoutId);

      if (res.ok) {
        const contentType = res.headers.get("content-type") || "";
        if (contentType.toLowerCase().includes("image/svg")) {
          // Bounded response size check during streaming (max 64 KB = 65,536 bytes)
          const MAX_SVG_BYTES = 65536;
          const contentLengthHeader = res.headers.get("content-length");
          if (contentLengthHeader && parseInt(contentLengthHeader, 10) > MAX_SVG_BYTES) {
            continue;
          }

          let bodyText = "";
          let totalBytes = 0;
          let oversized = false;

          if (res.body) {
            const reader = res.body.getReader();
            const decoder = new TextDecoder("utf-8");
            try {
              while (true) {
                const { done, value } = await reader.read();
                if (done) break;
                totalBytes += value.byteLength;
                if (totalBytes > MAX_SVG_BYTES) {
                  oversized = true;
                  try {
                    await reader.cancel();
                  } catch {}
                  break;
                }
                bodyText += decoder.decode(value, { stream: true });
              }
              bodyText += decoder.decode(); // flush remaining buffer
            } catch {
              oversized = true;
            } finally {
              try {
                reader.releaseLock();
              } catch {}
            }
          } else {
            bodyText = await res.text();
            totalBytes = bodyText.length;
            if (totalBytes > MAX_SVG_BYTES) {
              oversized = true;
            }
          }

          if (oversized || totalBytes === 0) {
            continue;
          }

          const trimmed = bodyText.trim();
          // Validate SVG structural markers and absence of malicious tags
          if (
            (trimmed.startsWith("<svg") || trimmed.startsWith("<?xml")) &&
            trimmed.endsWith("</svg>") &&
            trimmed.includes("http://www.w3.org/2000/svg") &&
            !trimmed.toLowerCase().includes("<script") &&
            !trimmed.toLowerCase().includes("<foreignobject") &&
            !trimmed.toLowerCase().includes("javascript:") &&
            !/\son[a-z]+\s*=/i.test(trimmed)
          ) {
            upstreamResponse = res;
            upstreamSvgText = bodyText;
            break;
          }
        }
      }
    } catch {
      // Backend candidate unreachable or timed out; continue to next
    }
  }

  // 4. Case A-D: Valid active, unverified, expired, or revoked badge from upstream API
  if (upstreamResponse && upstreamSvgText) {
    const cacheHeader =
      upstreamResponse.headers.get("cache-control") ||
      "public, max-age=300, s-maxage=300, stale-while-revalidate=60";

    return new NextResponse(upstreamSvgText, {
      status: 200,
      headers: {
        "Content-Type": "image/svg+xml; charset=utf-8",
        "Cache-Control": cacheHeader,
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
        "X-Content-Type-Options": "nosniff",
        "Access-Control-Allow-Origin": "*",
      },
    });
  }

  // 5. Case E & F: Backend Unavailable or unexpected upstream failure
  // Return honest HTTP 503 Service Unavailable with strict no-cache headers.
  // The SVG displays "SERVICE UNAVAILABLE" in a muted gray palette, distinct from verified/unverified.
  const isCompact = style === "compact";
  const width = isCompact ? 130 : 200;
  const height = isCompact ? 28 : 34;

  const unavailableSvg = isCompact
    ? `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" fill="none" role="img" aria-label="SiteSecura: UNAVAILABLE">
  <title>SiteSecura: UNAVAILABLE</title>
  <rect width="${width}" height="${height}" rx="6" fill="#1E293B" stroke="#475569" stroke-width="1"/>
  <text x="18" y="18" fill="#94A3B8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif" font-size="10" font-weight="600" letter-spacing="0.3">UNAVAILABLE</text>
</svg>`
    : `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" fill="none" role="img" aria-label="SiteSecura: UNAVAILABLE">
  <title>SiteSecura: UNAVAILABLE</title>
  <rect x="0" y="0" width="98" height="${height}" fill="#0F172A" rx="6"/>
  <rect x="98" y="0" width="102" height="${height}" fill="#1E293B" rx="6"/>
  <text x="20" y="21.5" fill="#94A3B8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif" font-size="12" font-weight="600">SiteSecura</text>
  <text x="110" y="21.5" fill="#94A3B8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif" font-size="10" font-weight="600" letter-spacing="0.3">UNAVAILABLE</text>
  <rect width="${width}" height="${height}" rx="6" stroke="#334155" stroke-opacity="0.4" stroke-width="1" fill="none"/>
</svg>`;

  return new NextResponse(unavailableSvg, {
    status: 503,
    headers: {
      "Content-Type": "image/svg+xml; charset=utf-8",
      "Cache-Control": "no-store, no-cache, must-revalidate, proxy-revalidate, max-age=0",
      "Pragma": "no-cache",
      "Retry-After": "30",
      "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
      "X-Content-Type-Options": "nosniff",
      "Access-Control-Allow-Origin": "*",
    },
  });
}

/**
 * HEAD request support for /badges/[filename]
 * Preserves the exact same HTTP status and response headers as GET without the response body.
 */
export async function HEAD(
  request: NextRequest,
  context: { params: { filename: string } }
) {
  const getRes = await GET(request, context);
  return new NextResponse(null, {
    status: getRes.status,
    headers: getRes.headers,
  });
}
