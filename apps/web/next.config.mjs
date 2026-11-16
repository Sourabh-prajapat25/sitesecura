
/** @type {import('next').NextConfig} */

// Start with a monitoring-only CSP.
// This reports potential violations without blocking resources.
const cspReportOnly = [
  "default-src 'self'",
  "base-uri 'self'",
  "object-src 'none'",
  "frame-ancestors 'self'",
  "form-action 'self'",
].join("; ");

const nextConfig = {
  reactStrictMode: true,

  // Avoid exposing production browser source maps.
  productionBrowserSourceMaps: false,

  // Remove the X-Powered-By: Next.js response header.
  poweredByHeader: false,

  env: {
    NEXT_PUBLIC_API_URL:
      process.env.NEXT_PUBLIC_API_URL ||
      "http://localhost:8000/api/v1",
  },

  async redirects() {
    return [
      // Anchor shortcut to homepage scanner input
      {
        source: "/scan-hero",
        destination: "/#scan-hero",
        permanent: true,
      },
      // Backward-compatibility tool redirects
      {
        source: "/tools/dns-lookup",
        destination: "/tools/dns-checker",
        permanent: true,
      },
      {
        source: "/checker",
        destination: "/tools/website-security-checker",
        permanent: true,
      },
      {
        source: "/scanner",
        destination: "/tools/website-security-checker",
        permanent: true,
      },
      {
        source: "/tools/dns",
        destination: "/tools/dns-checker",
        permanent: true,
      },
      {
        source: "/tools/ssl",
        destination: "/tools/ssl-checker",
        permanent: true,
      },
      // Consolidation of legacy white-label feature URL
      {
        source: "/features/white-label-pdf-reports",
        destination: "/features/white-label-branding",
        permanent: true,
      },
      // Legacy /guides to verified documentation articles
      {
        source: "/guides",
        destination: "/docs",
        permanent: true,
      },
      {
        source: "/guides/ssl-handshake",
        destination: "/docs/security-checks/ssl-tls-certificates",
        permanent: true,
      },
      {
        source: "/guides/security-headers",
        destination: "/docs/security-checks/http-security-headers",
        permanent: true,
      },
      {
        source: "/guides/email-security",
        destination: "/docs/security-checks/dns-and-email-security",
        permanent: true,
      },
      {
        source: "/guides/first-scan",
        destination: "/docs/getting-started/first-security-scan",
        permanent: true,
      },
      {
        source: "/guides/understanding-scores",
        destination: "/docs/getting-started/understanding-security-scores",
        permanent: true,
      },
      {
        source: "/guides/content-security-policy",
        destination: "/docs/security-checks/content-security-policy",
        permanent: true,
      },
      {
        source: "/guides/scheduled-scans",
        destination: "/docs/monitoring/scheduled-scans-and-alerts",
        permanent: true,
      },
      // Historical URL variants
      {
        source: "/pricing.html",
        destination: "/pricing",
        permanent: true,
      },
      {
        source: "/about-us",
        destination: "/about",
        permanent: true,
      },
      {
        source: "/contact-us",
        destination: "/contact",
        permanent: true,
      },
    ];
  },

  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          {
            key: "X-Content-Type-Options",
            value: "nosniff",
          },
          {
            key: "X-Frame-Options",
            value: "SAMEORIGIN",
          },
          {
            key: "Referrer-Policy",
            value: "strict-origin-when-cross-origin",
          },
          {
            key: "Content-Security-Policy-Report-Only",
            value: cspReportOnly,
          },
        ],
      },
    ];
  },
};

export default nextConfig;
