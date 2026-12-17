import React from "react";
import { Metadata } from "next";
import Link from "next/link";
import {
  ChevronRight,
  Shield,
  Lock,
  ArrowRight,
  CheckCircle2,
  AlertTriangle,
  HelpCircle,
  Network,
  RefreshCw,
  FileCode,
  BookOpen,
  Search,
  Wrench,
  Activity,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { getSiteUrl, buildSocialMetadata, buildFaqPageJsonLd } from "@/lib/seo";
import { JsonLd } from "@/components/JsonLd";
import { HttpStatusApp } from "@/components/tools/http/HttpStatusApp";
import { HttpStatusFaqAccordion } from "@/components/tools/http/HttpStatusFaqAccordion";
import { HTTP_TOOL_FAQS } from "@/components/tools/http/faqData";

export const metadata: Metadata = buildSocialMetadata({
  title: "HTTP Status Checker - Check HTTP Response Codes | SiteSecura",
  description:
    "Check HTTP response codes and trace redirect chains hop-by-hop with SiteSecura. Investigate 200, 301, 302, 404, and 5xx errors, loops, and HTTPS redirects.",
  path: "/tools/http-status-checker",
  preset: "scanner",
  absoluteTitle: true,
  robots: {
    index: true,
    follow: true,
  },
  twitterDescription:
    "Check HTTP response codes, trace redirect chains hop-by-hop, and investigate HTTP and redirect issues with SiteSecura.",
});

interface StatusCodeExample {
  code: string;
  label: string;
  group: "2xx Success" | "3xx Redirect" | "4xx Client Error" | "5xx Server Error";
  badgeClass: string;
  plainEnglish: string;
  whatToDo: string;
}

const COMMON_STATUS_CODES: StatusCodeExample[] = [
  {
    code: "200",
    label: "OK",
    group: "2xx Success",
    badgeClass: "bg-emerald-50 text-emerald-700 border-emerald-200",
    plainEnglish:
      "The request succeeded and the server returned the requested web page or resource normally.",
    whatToDo:
      "For live public pages over HTTPS, 200 OK is the expected final status after any canonical redirect.",
  },
  {
    code: "301",
    label: "Moved Permanently",
    group: "3xx Redirect",
    badgeClass: "bg-sky-50 text-sky-700 border-sky-200",
    plainEnglish:
      "The page has permanently moved to the new URL in the Location header. Browsers cache this redirect and search engines consolidate ranking signals to the destination.",
    whatToDo:
      "Use 301 for permanent domain migrations, HTTP-to-HTTPS upgrades, and www/non-www canonicalization.",
  },
  {
    code: "302",
    label: "Found (Temporary Redirect)",
    group: "3xx Redirect",
    badgeClass: "bg-sky-50 text-sky-700 border-sky-200",
    plainEnglish:
      "The resource is temporarily located at another URL. Search engines typically keep indexing the original URL rather than transferring authority.",
    whatToDo:
      "Use only for short-term campaigns or maintenance. Switch to 301 or 308 if the URL move is permanent.",
  },
  {
    code: "307",
    label: "Temporary Redirect",
    group: "3xx Redirect",
    badgeClass: "bg-sky-50 text-sky-700 border-sky-200",
    plainEnglish:
      "A stricter temporary redirect that requires the browser or client to keep the same HTTP method (such as POST) when following the redirect.",
    whatToDo:
      "Use for temporary redirects on API endpoints or form handlers where changing POST to GET would break behavior.",
  },
  {
    code: "308",
    label: "Permanent Redirect",
    group: "3xx Redirect",
    badgeClass: "bg-sky-50 text-sky-700 border-sky-200",
    plainEnglish:
      "A permanent redirect like 301, except clients must preserve the exact HTTP request method and body when repeating the request.",
    whatToDo:
      "Ideal for permanent HTTPS or domain redirects on endpoints that accept POST/PUT requests as well as GET.",
  },
  {
    code: "400",
    label: "Bad Request",
    group: "4xx Client Error",
    badgeClass: "bg-amber-50 text-amber-700 border-amber-200",
    plainEnglish:
      "The server rejected the request because the URL syntax, headers, or payload were malformed or oversized.",
    whatToDo:
      "Check for invalid characters, broken query parameters, or oversized cookies/headers sent to the server.",
  },
  {
    code: "401",
    label: "Unauthorized",
    group: "4xx Client Error",
    badgeClass: "bg-amber-50 text-amber-700 border-amber-200",
    plainEnglish:
      "Authentication is required to view this URL, or the provided credentials/token were missing or invalid.",
    whatToDo:
      "Expected on private APIs or login-gated endpoints; unexpected if returned on a public marketing page.",
  },
  {
    code: "403",
    label: "Forbidden",
    group: "4xx Client Error",
    badgeClass: "bg-amber-50 text-amber-700 border-amber-200",
    plainEnglish:
      "The server understood the request but actively refuses access—often due to file permissions, IP blocks, or a Web Application Firewall (WAF).",
    whatToDo:
      "Verify web server permissions, CDN/WAF bot rules, or whether the URL is intentionally restricted.",
  },
  {
    code: "404",
    label: "Not Found",
    group: "4xx Client Error",
    badgeClass: "bg-amber-50 text-amber-700 border-amber-200",
    plainEnglish:
      "Nothing exists at the requested URL path on the server. Visitors hit a missing page error.",
    whatToDo:
      "Restore the page, add a 301 redirect if it moved, or fix broken internal links pointing to the URL.",
  },
  {
    code: "410",
    label: "Gone",
    group: "4xx Client Error",
    badgeClass: "bg-amber-50 text-amber-700 border-amber-200",
    plainEnglish:
      "The resource was permanently removed and is not expected to return, giving crawlers a stronger removal signal than 404.",
    whatToDo:
      "Use 410 for intentionally retired pages with no replacement so search engines de-index them cleanly.",
  },
  {
    code: "429",
    label: "Too Many Requests",
    group: "4xx Client Error",
    badgeClass: "bg-amber-50 text-amber-700 border-amber-200",
    plainEnglish:
      "The server or CDN rate-limited incoming requests because too many requests arrived in a short window.",
    whatToDo:
      "Review rate-limiting rules on your origin or CDN if legitimate visitors or crawlers are being throttled.",
  },
  {
    code: "500",
    label: "Internal Server Error",
    group: "5xx Server Error",
    badgeClass: "bg-rose-50 text-rose-700 border-rose-200",
    plainEnglish:
      "The web server or application crashed or threw an unhandled exception while trying to generate the response.",
    whatToDo:
      "Inspect application error logs, recent deployments, PHP/Node/Python tracebacks, or database connectivity.",
  },
  {
    code: "502",
    label: "Bad Gateway",
    group: "5xx Server Error",
    badgeClass: "bg-rose-50 text-rose-700 border-rose-200",
    plainEnglish:
      "A reverse proxy, load balancer, or CDN received an invalid or broken response from the upstream backend server.",
    whatToDo:
      "Check whether the backend application service is running, listening on the expected port, or crashing under load.",
  },
  {
    code: "503",
    label: "Service Unavailable",
    group: "5xx Server Error",
    badgeClass: "bg-rose-50 text-rose-700 border-rose-200",
    plainEnglish:
      "The server is temporarily unable to handle requests—commonly due to maintenance mode, worker exhaustion, or traffic spikes.",
    whatToDo:
      "Confirm whether maintenance mode is active or scale backend workers/database capacity if overloaded.",
  },
  {
    code: "504",
    label: "Gateway Timeout",
    group: "5xx Server Error",
    badgeClass: "bg-rose-50 text-rose-700 border-rose-200",
    plainEnglish:
      "A proxy or CDN waited for the origin server to respond, but the upstream server took too long and timed out.",
    whatToDo:
      "Profile slow database queries, blocking third-party API calls, or overloaded origin workers.",
  },
];

export default function HttpStatusCheckerPage() {
  const siteUrl = getSiteUrl();

  const breadcrumbsSchema = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [
      {
        "@type": "ListItem",
        position: 1,
        name: "Home",
        item: siteUrl,
      },
      {
        "@type": "ListItem",
        position: 2,
        name: "Tools",
        item: `${siteUrl}/tools`,
      },
      {
        "@type": "ListItem",
        position: 3,
        name: "HTTP Status Checker",
        item: `${siteUrl}/tools/http-status-checker`,
      },
    ],
  };

  const webAppSchema = {
    "@context": "https://schema.org",
    "@type": "WebApplication",
    name: "SiteSecura HTTP Status Checker",
    description:
      "Free HTTP status code and redirect chain checker for inspecting response codes (200, 301, 302, 307, 308, 4xx, 5xx), tracing up to 10 redirect hops, checking response headers, and detecting HTTPS downgrade redirects.",
    url: `${siteUrl}/tools/http-status-checker`,
    applicationCategory: "SecurityApplication",
    operatingSystem: "All",
    browserRequirements: "Requires JavaScript. Requires HTML5.",
    featureList: [
      "Hop-by-hop HTTP status code and redirect chain tracing (up to 10 hops)",
      "Detection of 301, 302, 303, 307, and 308 redirects with Location headers",
      "HTTPS-to-HTTP downgrade detection across redirect chains",
      "Redirect loop and redirect limit diagnostics",
      "Safe response header inspection and per-hop latency measurement",
    ],
    offers: {
      "@type": "Offer",
      price: "0",
      priceCurrency: "USD",
    },
    publisher: {
      "@type": "Organization",
      name: "SiteSecura",
      url: siteUrl,
    },
  };

  const faqSchema = buildFaqPageJsonLd(HTTP_TOOL_FAQS);

  const statusCategories = [
    {
      range: "2xx",
      name: "Successful Responses",
      badge: "bg-emerald-50 text-emerald-700 border-emerald-200",
      description:
        "The server received the request, understood it, and returned a valid response. A final 200 OK status means visitors and crawlers can access the page normally.",
      codes: "200 OK, 201 Created, 204 No Content",
    },
    {
      range: "3xx",
      name: "Redirect Responses",
      badge: "bg-sky-50 text-sky-700 border-sky-200",
      description:
        "The server instructed the browser to go to a different URL via the Location header. Redirects are essential for HTTPS enforcement and moved pages, but excessive hops slow down loading.",
      codes: "301 Moved Permanently, 302 Found, 307 Temporary, 308 Permanent",
    },
    {
      range: "4xx",
      name: "Client Errors",
      badge: "bg-amber-50 text-amber-700 border-amber-200",
      description:
        "Something about the requested URL or client request failed—such as a missing page (404), permanently removed content (410), blocked access (403), or rate limiting (429).",
      codes: "400 Bad Request, 401 Unauthorized, 403 Forbidden, 404 Not Found, 410 Gone, 429 Too Many Requests",
    },
    {
      range: "5xx",
      name: "Server Errors",
      badge: "bg-rose-50 text-rose-700 border-rose-200",
      description:
        "The visitor made a valid request, but the origin server, proxy, or backend application failed to fulfill it. Persistent 5xx errors indicate downtime or infrastructure issues.",
      codes: "500 Internal Server Error, 502 Bad Gateway, 503 Service Unavailable, 504 Gateway Timeout",
    },
  ];

  const redirectGuidanceItems = [
    {
      title: "HTTP to HTTPS Redirects",
      badge: "Transport Security",
      desc: "Visitors typing your domain without https:// often hit port 80 first. Your server should immediately respond with a permanent 301 or 308 redirect to the https:// version. If an HTTPS URL ever redirects back to plain HTTP, SiteSecura flags an insecure SSL/HTTPS downgrade.",
    },
    {
      title: "Permanent vs. Temporary Redirects",
      badge: "SEO & Method Handling",
      desc: "Use 301 or 308 when a URL change is permanent so search engines consolidate ranking signals to the destination. Use 302 or 307 only for temporary moves. Unlike 301/302, 308 and 307 guarantee clients preserve the HTTP request method (such as POST).",
    },
    {
      title: "Redirect Chains",
      badge: "Latency & Crawl Budget",
      desc: "A redirect chain happens when one redirect points to another (for example, http://example.com -> https://example.com -> https://www.example.com). Each hop triggers extra round trips, slowing First Byte times and wasting search engine crawl budget.",
    },
    {
      title: "Redirect Loops",
      badge: "Availability Error",
      desc: "A loop occurs when URL A redirects to URL B and URL B redirects back to URL A (common when a CDN forces HTTPS while the origin forces HTTP). SiteSecura stops automatically when a previously visited URL repeats in the chain.",
    },
    {
      title: "Why Unnecessary Redirect Hops Matter",
      badge: "Best Practice",
      desc: "Every extra redirect adds DNS, TCP, TLS, and server processing time—especially on mobile connections. Aim for at most 1 hop from legacy/HTTP variants directly to your final canonical HTTPS URL.",
    },
  ];

  const troubleshootingItems = [
    {
      problem: "Expected 200 OK, but saw 301/302 chain",
      action:
        "Update internal links, sitemaps, and canonical tags to point directly to the final destination URL, and collapse multi-step server/CDN rules into a single redirect hop.",
    },
    {
      problem: "Redirect loop detected",
      action:
        "Check for conflicting SSL modes (such as Cloudflare 'Flexible' SSL paired with an origin HTTP->HTTPS rule) or contradictory www vs non-www rewrite rules in Nginx, Apache, or WordPress.",
    },
    {
      problem: "Unexpected 403 Forbidden or 429 Too Many Requests",
      action:
        "Review WAF, CDN bot protection, or rate-limit rules. Note that some firewalls intentionally block automated HTTP user agents while allowing normal browsers.",
    },
    {
      problem: "404 Not Found or 410 Gone on old URLs",
      action:
        "If the content moved to a new page, add a 301 redirect to the closest relevant page. If it was intentionally retired with no replacement, 410 Gone signals permanent removal.",
    },
    {
      problem: "502, 503, or 504 errors or timeouts",
      action:
        "Inspect origin server health, upstream process status (e.g., Gunicorn, Node, PHP-FPM), reverse proxy timeout limits, and database response times.",
    },
  ];

  const relatedGuides = [
    {
      title: "HTTPS vs SSL vs TLS: What's the Difference?",
      href: "/blog/https-vs-ssl-vs-tls-difference",
      category: "Transport Security",
    },
    {
      title: "What Are Security Headers and Why Do They Matter?",
      href: "/blog/what-are-security-headers-and-why-they-matter",
      category: "HTTP Headers",
    },
    {
      title: "How to Check Your Website Security",
      href: "/blog/how-to-check-your-website-security",
      category: "Security Guide",
    },
    {
      title: "HTTP Security Headers Implementation Guide",
      href: "/docs/security-checks/http-security-headers",
      category: "Technical Docs",
    },
    {
      title: "SSL/TLS Certificates & Handshake Guide",
      href: "/docs/security-checks/ssl-tls-certificates",
      category: "Technical Docs",
    },
    {
      title: "Understanding SiteSecura Security Scores",
      href: "/docs/getting-started/understanding-security-scores",
      category: "Platform Docs",
    },
  ];

  const relatedTools = [
    {
      name: "Website Security Checker",
      href: "/tools/website-security-checker",
      badge: "Full Scan",
      description:
        "Run a passive perimeter scan across HTTPS, SSL certificates, security headers, cookies, and SPF/DMARC.",
      icon: Shield,
    },
    {
      name: "SSL Certificate Checker",
      href: "/tools/ssl-checker",
      badge: "SSL / TLS",
      description:
        "Inspect certificate validity, CA issuer chain, SAN domain coverage, and expiration countdown.",
      icon: Lock,
    },
    {
      name: "Security Headers Checker",
      href: "/tools/security-headers-checker",
      badge: "HTTP Headers",
      description:
        "Verify HSTS, Content-Security-Policy, X-Frame-Options, and Referrer-Policy response headers.",
      icon: FileCode,
    },
    {
      name: "DNS Checker",
      href: "/tools/dns-checker",
      badge: "DNS Records",
      description:
        "Inspect live A, AAAA, CNAME, MX, NS, TXT, SOA, and CAA DNS records with TTL values.",
      icon: Network,
    },
    {
      name: "Robots.txt & Sitemap Checker",
      href: "/tools/robots-sitemap-checker",
      badge: "Crawl & Index",
      description:
        "Check robots.txt crawl rules and validate XML sitemaps for search engine indexation.",
      icon: Search,
    },
    {
      name: "All Security Tools",
      href: "/tools",
      badge: "Toolkit Hub",
      description:
        "Browse all nine free SiteSecura website security and diagnostic utilities.",
      icon: Wrench,
    },
  ];

  const relatedGlossaryTerms = [
    {
      term: "HTTP",
      slug: "http",
      definition:
        "Hypertext Transfer Protocol: the application protocol used to request and transmit web pages between browsers and servers.",
    },
    {
      term: "HTTPS",
      slug: "https",
      definition:
        "HTTP layered over TLS encryption to protect confidentiality, data integrity, and server identity.",
    },
    {
      term: "Reverse Proxy",
      slug: "reverse-proxy",
      definition:
        "An intermediate server handling TLS termination, routing, and redirects in front of origin applications.",
    },
    {
      term: "HSTS (HTTP Strict Transport Security)",
      slug: "hsts",
      definition:
        "A security header instructing browsers to connect strictly over HTTPS without falling back to HTTP.",
    },
    {
      term: "Configuration Drift",
      slug: "configuration-drift",
      definition:
        "Unintended changes to server, CDN, or redirect settings over time after deployments or hotfixes.",
    },
    {
      term: "CDN (Content Delivery Network)",
      slug: "cdn",
      definition:
        "Distributed edge proxy servers handling caching, SSL termination, and edge redirect rules.",
    },
  ];

  return (
    <div className="flex flex-col min-h-screen bg-[#F7F9FC] text-slate-900 selection:bg-sky-500 selection:text-white">
      <JsonLd data={breadcrumbsSchema} />
      <JsonLd data={webAppSchema} />
      <JsonLd data={faqSchema} />

      <Navbar />

      <main className="flex-1">
        {/* 1. Breadcrumb Navigation */}
        <div className="border-b border-slate-200/80 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-3.5">
            <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
              <Link href="/" className="hover:text-slate-900 transition-colors">
                Home
              </Link>
              <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
              <Link href="/tools" className="hover:text-slate-900 transition-colors">
                Tools
              </Link>
              <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
              <span className="text-slate-900 font-semibold truncate" aria-current="page">
                HTTP Status Checker
              </span>
            </nav>
          </div>
        </div>

        {/* 2-4. Hero: H1, Introductory Explanation & Existing Tool Interface */}
        <section
          id="http-checker-top"
          className="pt-10 pb-12 sm:pt-14 sm:pb-16 border-b border-slate-200/80 bg-gradient-to-b from-white to-[#F7F9FC]"
        >
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-sky-50 border border-sky-200/80 text-sky-700 text-xs font-bold tracking-wide">
              <RefreshCw className="w-3.5 h-3.5 text-sky-600" />
              <span>HTTP STATUS &amp; REDIRECT CHECKER</span>
              <span className="w-1.5 h-1.5 rounded-full bg-sky-400" />
              <span>Hop-by-Hop Visibility</span>
            </div>

            <div className="space-y-3">
              <h1 className="text-3xl sm:text-4xl lg:text-5xl font-black text-slate-950 tracking-tight leading-[1.15]">
                HTTP Status Checker
              </h1>
              <p className="text-base sm:text-lg text-slate-600 max-w-2xl mx-auto leading-relaxed">
                Check HTTP response status codes and trace redirect chains step by step. Inspect 200, 301, 302, 307, 308, 4xx, and 5xx responses, spot redirect loops or HTTPS-to-HTTP downgrades, and view safe response headers in real time.
              </p>
            </div>

            <div className="pt-4">
              <HttpStatusApp />
            </div>
          </div>
        </section>

        {/* 5. Understanding HTTP Status Codes (2xx, 3xx, 4xx, 5xx) */}
        <section aria-labelledby="status-ranges-heading" className="py-14 sm:py-16 border-b border-slate-200/80 bg-white">
          <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
            <div className="max-w-2xl mx-auto text-center space-y-2">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-slate-100 text-slate-700 text-xs font-bold">
                <FileCode className="w-3.5 h-3.5 text-slate-500" />
                <span>HTTP Response Categories</span>
              </div>
              <h2 id="status-ranges-heading" className="text-2xl sm:text-3xl font-extrabold text-slate-950">
                Understanding HTTP Status Codes
              </h2>
              <p className="text-sm sm:text-base text-slate-600">
                Every time a browser or search crawler requests a URL, your server replies with a three-digit HTTP status code grouped into four practical categories.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {statusCategories.map((cat) => (
                <div
                  key={cat.range}
                  className="bg-[#F7F9FC] rounded-3xl p-6 sm:p-7 border border-slate-200/90 space-y-3 text-left"
                >
                  <div className="flex items-center gap-2.5">
                    <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold border ${cat.badge}`}>
                      {cat.range}
                    </span>
                    <h3 className="font-bold text-base sm:text-lg text-slate-900">{cat.name}</h3>
                  </div>
                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">{cat.description}</p>
                  <div className="pt-2 border-t border-slate-200/70 text-xs text-slate-700">
                    <strong className="text-slate-900">Common examples: </strong>
                    <span className="font-mono text-[11px]">{cat.codes}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* 6. Common Status Code Examples (All 15 Required Codes) */}
        <section aria-labelledby="common-codes-heading" className="py-14 sm:py-16 border-b border-slate-200/80 bg-[#F7F9FC]">
          <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
            <div className="max-w-3xl mx-auto text-center space-y-2">
              <h2 id="common-codes-heading" className="text-2xl sm:text-3xl font-extrabold text-slate-950">
                Common HTTP Status Code Examples Explained
              </h2>
              <p className="text-sm sm:text-base text-slate-600">
                Plain-English reference for the 15 HTTP status codes website owners encounter most frequently when checking pages, redirects, and server health.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 sm:gap-5">
              {COMMON_STATUS_CODES.map((item) => (
                <article
                  key={item.code}
                  className="bg-white rounded-2xl p-5 border border-slate-200/90 shadow-xs space-y-3 text-left flex flex-col justify-between"
                >
                  <div className="space-y-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-xs font-bold font-mono border ${item.badgeClass}`}
                      >
                        {item.code} {item.label}
                      </span>
                      <span className="text-[11px] font-semibold text-slate-500">{item.group}</span>
                    </div>
                    <h3 className="text-sm font-bold text-slate-900">
                      HTTP {item.code} — {item.label}
                    </h3>
                    <p className="text-xs text-slate-600 leading-relaxed">{item.plainEnglish}</p>
                  </div>
                  <div className="pt-2.5 border-t border-slate-100 text-xs text-slate-700 leading-relaxed">
                    <strong className="text-slate-900">What to check: </strong>
                    {item.whatToDo}
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* 7. Redirect Guidance */}
        <section aria-labelledby="redirect-guidance-heading" className="py-14 sm:py-16 border-b border-slate-200/80 bg-white">
          <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
            <div className="text-center max-w-2xl mx-auto space-y-2">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-amber-50 text-amber-800 border border-amber-200 text-xs font-bold">
                <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                <span>Redirect Architecture &amp; Best Practices</span>
              </div>
              <h2 id="redirect-guidance-heading" className="text-2xl sm:text-3xl font-extrabold text-slate-950">
                Redirect Guidance: Chains, Loops &amp; HTTPS Upgrades
              </h2>
              <p className="text-sm sm:text-base text-slate-600">
                How redirects work, when to choose permanent vs. temporary status codes, and why keeping chains short improves speed, security, and SEO.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              {redirectGuidanceItems.map((item) => (
                <div
                  key={item.title}
                  className="bg-slate-50/70 rounded-3xl p-6 border border-slate-200/80 space-y-2.5 text-left"
                >
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-bold text-base text-slate-900">{item.title}</h3>
                    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-white border border-slate-200 text-slate-700 shrink-0">
                      {item.badge}
                    </span>
                  </div>
                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">{item.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* 8. How to Interpret Checker Results */}
        <section aria-labelledby="interpret-results-heading" className="py-14 sm:py-16 border-b border-slate-200/80 bg-[#F7F9FC]">
          <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
            <div className="max-w-3xl space-y-2 text-left">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-sky-50 text-sky-700 border border-sky-200 text-xs font-bold">
                <Activity className="w-3.5 h-3.5 text-sky-600" />
                <span>Reading Your Report</span>
              </div>
              <h2 id="interpret-results-heading" className="text-2xl sm:text-3xl font-extrabold text-slate-950">
                How to Interpret Your HTTP Checker Results
              </h2>
              <p className="text-sm sm:text-base text-slate-600">
                Each check follows redirects manually up to 10 hops using a pinned public IP socket and reports the exact outputs returned by your server.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5 text-left">
              {[
                {
                  title: "Final Status & Destination URL",
                  desc: "Shows the terminal HTTP status code (such as 200 OK or 404 Not Found) and the final URL reached after following any Location headers.",
                },
                {
                  title: "Redirect Count",
                  desc: "Reports 0 (Direct) when no redirects occurred, or the exact number of 301/302/303/307/308 redirect hops observed along the chain.",
                },
                {
                  title: "Total & Per-Hop Latency (ms)",
                  desc: "Measures round-trip timing for every individual hop as well as total chain duration so you can spot slow origin or proxy steps.",
                },
                {
                  title: "Protocol Security & SSL Downgrade",
                  desc: "Indicates whether the final destination uses HTTPS and displays a warning banner if any hop transitioned from HTTPS back down to unencrypted HTTP.",
                },
                {
                  title: "Connected IP & Location Headers",
                  desc: "Displays the resolved public IP pinned for each TCP connection alongside the exact Location header and resolved next URL at each redirect step.",
                },
                {
                  title: "Sanitized Response Headers",
                  desc: "Expand 'View Response Headers' on any hop to inspect safe headers like server, cache-control, location, strict-transport-security, and x-frame-options.",
                },
              ].map((card) => (
                <div
                  key={card.title}
                  className="bg-white rounded-2xl p-5 border border-slate-200/90 shadow-xs space-y-2"
                >
                  <h3 className="text-sm sm:text-base font-bold text-slate-900">{card.title}</h3>
                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">{card.desc}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* 9. Common Troubleshooting Guidance & Tool Scope */}
        <section aria-labelledby="troubleshooting-heading" className="py-14 sm:py-16 border-b border-slate-200/80 bg-white">
          <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10 text-left">
            <div className="max-w-3xl space-y-2">
              <h2 id="troubleshooting-heading" className="text-2xl sm:text-3xl font-extrabold text-slate-950">
                Common HTTP &amp; Redirect Troubleshooting Steps
              </h2>
              <p className="text-sm sm:text-base text-slate-600">
                Use these practical checks when your test uncovers unexpected status codes, loops, or slow multi-hop redirects.
              </p>
            </div>

            <div className="space-y-3">
              {troubleshootingItems.map((item) => (
                <div
                  key={item.problem}
                  className="bg-[#F7F9FC] rounded-2xl p-5 border border-slate-200/90 flex flex-col md:flex-row md:items-center justify-between gap-3"
                >
                  <div className="md:w-2/5">
                    <h3 className="text-sm font-bold text-slate-900">{item.problem}</h3>
                  </div>
                  <p className="md:w-3/5 text-xs sm:text-sm text-slate-600 leading-relaxed">
                    {item.action}
                  </p>
                </div>
              ))}
            </div>

            <div className="bg-slate-50 rounded-3xl p-6 sm:p-8 border border-slate-200/90 space-y-4">
              <h3 className="text-lg font-bold text-slate-900">
                Utility Scope &amp; Safety Constraints
              </h3>
              <ul className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs sm:text-sm text-slate-600 leading-relaxed">
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
                  <span>
                    <strong className="text-slate-900">Single-URL Inspection:</strong> Traces the exact URL submitted (defaulting to HTTPS if no scheme is typed); it does not crawl your whole domain.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
                  <span>
                    <strong className="text-slate-900">SSRF &amp; Port Restrictions:</strong> Allows standard web ports (80, 443, 8080, 8443) and blocks private IPs, localhost, and cloud metadata endpoints.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
                  <span>
                    <strong className="text-slate-900">10-Hop Redirect Cap:</strong> Stops safely if a chain exceeds 10 redirects or enters a loop, reporting the hops collected up to that point.
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" />
                  <span>
                    <strong className="text-slate-900">Rate Limit:</strong> Public requests are limited to 15 checks per minute per IP address to protect service stability.
                  </span>
                </li>
              </ul>
            </div>
          </div>
        </section>

        {/* 10. FAQs */}
        <section aria-labelledby="faq-heading" className="py-14 sm:py-16 border-b border-slate-200/80 bg-[#F7F9FC]">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
            <div className="text-center max-w-2xl mx-auto space-y-2">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-slate-100 text-slate-700 text-xs font-bold">
                <HelpCircle className="w-3.5 h-3.5 text-slate-500" />
                <span>Frequently Asked Questions</span>
              </div>
              <h2 id="faq-heading" className="text-2xl sm:text-3xl font-extrabold text-slate-950">
                HTTP Status Checker FAQs
              </h2>
              <p className="text-sm sm:text-base text-slate-600">
                Answers to common questions about HTTP status codes, redirect chains, SEO link equity, and HTTPS redirects.
              </p>
            </div>

            <HttpStatusFaqAccordion faqs={HTTP_TOOL_FAQS} />
          </div>
        </section>

        {/* 11. Related Tools and Articles */}
        <section aria-labelledby="related-heading" className="py-14 sm:py-16 border-b border-slate-200/80 bg-white">
          <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12 text-left">
            <div className="space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h2 id="related-heading" className="text-2xl font-extrabold text-slate-950">
                    Related Security Tools &amp; Guides
                  </h2>
                  <p className="text-sm text-slate-600 mt-1">
                    Pair HTTP status diagnostics with SSL/TLS, security headers, and full perimeter scans.
                  </p>
                </div>
                <Link
                  href="/tools"
                  className="inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700"
                >
                  <span>Browse all tools</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
                {relatedTools.map((tool) => {
                  const IconComp = tool.icon;
                  return (
                    <Link
                      key={tool.href}
                      href={tool.href}
                      className="bg-slate-50/70 rounded-2xl p-5 border border-slate-200/90 shadow-xs hover:shadow-md hover:border-sky-300 transition-all flex flex-col justify-between space-y-3 group"
                    >
                      <div className="space-y-2.5">
                        <div className="flex items-center justify-between">
                          <div className="w-9 h-9 rounded-xl bg-white text-sky-600 flex items-center justify-center group-hover:bg-sky-600 group-hover:text-white transition-colors shadow-2xs">
                            <IconComp className="w-4 h-4" />
                          </div>
                          <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-white text-slate-700 border border-slate-200">
                            {tool.badge}
                          </span>
                        </div>
                        <h3 className="font-bold text-base text-slate-900 group-hover:text-sky-600 transition-colors">
                          {tool.name}
                        </h3>
                        <p className="text-xs text-slate-600 leading-relaxed">{tool.description}</p>
                      </div>

                      <div className="pt-2 border-t border-slate-200/60 flex items-center gap-1 text-xs font-bold text-sky-600">
                        <span>Open Tool</span>
                        <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
                      </div>
                    </Link>
                  );
                })}
              </div>
            </div>

            <div className="space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h3 className="text-xl font-bold text-slate-900">
                    Recommended Articles &amp; Documentation
                  </h3>
                  <p className="text-xs sm:text-sm text-slate-600 mt-0.5">
                    Deepen your understanding of HTTPS encryption, security headers, and website checks.
                  </p>
                </div>
                <div className="flex items-center gap-4 text-xs font-bold">
                  <Link href="/blog" className="text-sky-600 hover:text-sky-700">
                    All Blog Articles &rarr;
                  </Link>
                  <Link href="/docs" className="text-sky-600 hover:text-sky-700">
                    Documentation &rarr;
                  </Link>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {relatedGuides.map((guide) => (
                  <Link
                    key={guide.href}
                    href={guide.href}
                    className="group bg-[#F7F9FC] rounded-2xl p-5 border border-slate-200/90 hover:border-sky-300 hover:bg-white hover:shadow-md transition-all flex flex-col justify-between space-y-3"
                  >
                    <div className="space-y-2">
                      <span className="text-[11px] font-semibold text-slate-600 bg-white px-2 py-0.5 rounded-md border border-slate-200">
                        {guide.category}
                      </span>
                      <h4 className="text-sm font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                        {guide.title}
                      </h4>
                    </div>
                    <span className="text-xs font-semibold text-sky-600 inline-flex items-center gap-1">
                      Read Guide <ArrowRight className="w-3.5 h-3.5" />
                    </span>
                  </Link>
                ))}
              </div>
            </div>

            <div className="space-y-5">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-xl font-bold text-slate-900">
                    Related Security Glossary Terms
                  </h3>
                  <p className="text-xs sm:text-sm text-slate-600 mt-0.5">
                    Plain-English definitions for key HTTP, proxy, and encryption concepts.
                  </p>
                </div>
                <Link href="/glossary" className="text-xs font-bold text-sky-600 hover:text-sky-700">
                  Browse Glossary &rarr;
                </Link>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                {relatedGlossaryTerms.map((g) => (
                  <Link
                    key={g.slug}
                    href={`/glossary#${g.slug}`}
                    className="group bg-[#F7F9FC] rounded-2xl p-4 border border-slate-200/90 hover:border-sky-300 hover:bg-white transition-all space-y-1.5"
                  >
                    <div className="flex items-center justify-between">
                      <h4 className="text-sm font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                        {g.term}
                      </h4>
                      <BookOpen className="w-3.5 h-3.5 text-slate-400 group-hover:text-sky-600" />
                    </div>
                    <p className="text-xs text-slate-600 leading-relaxed">{g.definition}</p>
                  </Link>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* 12. SiteSecura CTA */}
        <section className="py-16 sm:py-20 bg-gradient-to-br from-slate-900 via-slate-950 to-slate-900 text-white">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-sky-500/10 border border-sky-400/20 text-sky-400 text-xs font-bold">
              <Shield className="w-3.5 h-3.5" />
              <span>Complete Website Security Check</span>
            </div>

            <h2 className="text-2xl sm:text-4xl font-extrabold tracking-tight">
              Need More Than an HTTP Status Check?
            </h2>

            <p className="text-sm sm:text-base text-slate-300 max-w-xl mx-auto leading-relaxed">
              Run a full passive security scan for SSL/TLS certificates, security headers, cookies, and SPF/DMARC records—or explore continuous monitoring plans with SiteSecura.
            </p>

            <div className="pt-2 flex flex-col sm:flex-row items-center justify-center gap-3">
              <Link
                href="/tools/website-security-checker"
                className="w-full sm:w-auto px-8 py-4 bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold rounded-2xl text-sm transition-all shadow-lg shadow-sky-500/20 inline-flex items-center justify-center gap-2"
              >
                <span>Run Free Website Security Scan</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                href="/features"
                className="w-full sm:w-auto px-6 py-4 bg-white/10 hover:bg-white/15 text-white font-semibold rounded-2xl text-sm transition-colors"
              >
                Explore Features
              </Link>
              <Link
                href="/pricing"
                className="w-full sm:w-auto px-6 py-4 bg-white/10 hover:bg-white/15 text-white font-semibold rounded-2xl text-sm transition-colors"
              >
                View Pricing
              </Link>
            </div>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
