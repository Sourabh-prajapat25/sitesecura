import React from "react";
import { Metadata } from "next";
import Link from "next/link";
import {
  Shield,
  FileCode,
  CheckCircle2,
  AlertTriangle,
  HelpCircle,
  ArrowRight,
  ChevronRight,
  BookOpen,
  Layers,
  Sparkles,
  Wrench,
  Info,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { getSiteUrl, buildFaqPageJsonLd, buildSocialMetadata } from "@/lib/seo";
import { ToolScannerLauncher } from "@/components/tools/ToolScannerLauncher";
import {
  ToolFaqAccordion,
  ToolFaqAccordionItem,
} from "@/components/tools/ToolFaqAccordion";

export const metadata: Metadata = buildSocialMetadata({
  title: "HTTP Security Headers Checker - Inspect Response Headers | SiteSecura",
  description:
    "Test your domain for HSTS, Content-Security-Policy (CSP), X-Frame-Options, X-Content-Type-Options, Referrer-Policy, and server header exposure with SiteSecura.",
  path: "/tools/security-headers-checker",
  preset: "scanner",
  absoluteTitle: true,
  robots: {
    index: true,
    follow: true,
  },
  twitterDescription:
    "Audit Strict-Transport-Security, CSP, X-Frame-Options, X-Content-Type-Options, and Referrer-Policy response headers.",
});

const HEADER_SPECS = [
  {
    header: "Strict-Transport-Security (HSTS)",
    scoringStatus: "Scored (-8 pts if missing)",
    scored: true,
    purpose:
      "Tells browsers to connect exclusively via HTTPS after caching the header, reducing first-request SSL stripping risks.",
    caution:
      "Start with a short max-age (e.g. 300s) before raising to 31536000s, and never add includeSubDomains until every subdomain serves valid HTTPS.",
  },
  {
    header: "Content-Security-Policy (CSP)",
    scoringStatus: "Scored (-8 pts if missing)",
    scored: true,
    purpose:
      "Restricts allowed origins for scripts, styles, images, frames, and network calls—forming a strong browser-side mitigation layer against XSS.",
    caution:
      "Policies must match your app's real asset domains and inline scripts. Always stage new rules with Content-Security-Policy-Report-Only first.",
  },
  {
    header: "X-Frame-Options",
    scoringStatus: "Scored (-4 pts if missing)",
    scored: true,
    purpose:
      "Prevents other domains from embedding your pages inside hidden <iframe> elements (mitigating clickjacking).",
    caution:
      "Use DENY or SAMEORIGIN unless trusted partner framing is explicitly required via CSP frame-ancestors.",
  },
  {
    header: "X-Content-Type-Options",
    scoringStatus: "Scored (-3 pts if missing)",
    scored: true,
    purpose:
      "With value nosniff, stops browsers from guessing MIME types away from declared Content-Type headers.",
    caution:
      "Ensure CSS and JavaScript responses are served with accurate MIME types before enforcing globally.",
  },
  {
    header: "Referrer-Policy",
    scoringStatus: "Scored (-2 pts if missing)",
    scored: true,
    purpose:
      "Limits how much URL path and query parameter context is sent in Referer headers when visitors follow external links.",
    caution:
      "strict-origin-when-cross-origin preserves same-origin context while sharing only origin to third-party links.",
  },
  {
    header: "Server & X-Powered-By Leakage",
    scoringStatus: "Scored (-3 pts if version disclosed)",
    scored: true,
    purpose:
      "Detects numeric Server version banners or X-Powered-By headers that advertise exact framework or server software versions publicly.",
    caution:
      "Suppressing version banners reduces reconnaissance hints, though keeping underlying software patched remains primary.",
  },
  {
    header: "Permissions-Policy",
    scoringStatus: "Captured Informational Only (Not Scored)",
    scored: false,
    purpose:
      "Restricts browser features such as camera, microphone, geolocation, and payment APIs per origin and embedded frames.",
    caution:
      "SiteSecura extracts observed Permissions-Policy header values in scan metadata (headers_data), while keeping it informational and outside current 0–100 score deductions.",
  },
];

const HEADER_FAQS: ToolFaqAccordionItem[] = [
  {
    question: "Which HTTP security headers does SiteSecura actively score?",
    answer:
      "SiteSecura actively checks and scores five defensive response headers (Strict-Transport-Security, Content-Security-Policy, X-Frame-Options, X-Content-Type-Options, and Referrer-Policy) totaling 25 category points, plus Server/X-Powered-By version leakage under server hygiene. Permissions-Policy is captured as informational header metadata and explained in guidance without score deductions.",
  },
  {
    question: "Can copying a generic CSP or HSTS snippet break my website?",
    answer:
      "Yes. No single CSP or HSTS policy is universally safe for every application. A strict Content-Security-Policy will block unapproved analytics, tag managers, fonts, or inline scripts until staged in Content-Security-Policy-Report-Only mode. Similarly, adding HSTS includeSubDomains breaks any staging or legacy subdomain lacking valid HTTPS.",
  },
  {
    question: "What is the difference between X-Frame-Options and CSP frame-ancestors?",
    answer:
      "X-Frame-Options supports DENY and SAMEORIGIN and protects older browsers, while CSP frame-ancestors is the modern W3C standard supporting multiple trusted partner origins. Because frame-ancestors supersedes X-Frame-Options in modern engines while legacy clients rely on X-Frame-Options, serving consistent rules across both offers clean compatibility.",
  },
  {
    question: "Does passing every security header check make a website immune to XSS or hacking?",
    answer:
      "No. HTTP security headers provide defense-in-depth at the browser layer; they do not prevent every form of Cross-Site Scripting (especially if a policy allows 'unsafe-inline' or misses DOM sinks) and they do not guard against backend authorization flaws, SQL injection, weak passwords, or outdated plugins.",
  },
  {
    question: "Why do my headers look right on the homepage yet fail on login or API URLs?",
    answer:
      "Web servers and reverse proxies frequently attach headers at a location or framework route level. In Nginx, defining any add_header inside a child location block cancels parent server-block headers unless re-included cleanly.",
  },
  {
    question: "How can I inspect a complex Content-Security-Policy string in detail?",
    answer:
      "Use SiteSecura's CSP Policy Analyzer to paste any raw CSP policy offline (zero outbound requests) or inspect a live HTTPS domain for directive fallbacks, unquoted keywords, and risky sources like 'unsafe-inline' or 'unsafe-eval'.",
  },
];

export default function SecurityHeadersCheckerPage() {
  const siteUrl = getSiteUrl();

  const breadcrumbSchema = {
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
        name: "HTTP Security Headers Checker",
        item: `${siteUrl}/tools/security-headers-checker`,
      },
    ],
  };

  const softwareSchema = {
    "@context": "https://schema.org",
    "@type": "WebApplication",
    name: "SiteSecura HTTP Security Headers Checker",
    url: `${siteUrl}/tools/security-headers-checker`,
    applicationCategory: "SecurityApplication",
    operatingSystem: "All",
    browserRequirements: "Requires JavaScript. Requires HTML5.",
    description:
      "Check HTTP security headers including HSTS, Content-Security-Policy, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, and Server/X-Powered-By exposure.",
    featureList: [
      "Strict-Transport-Security (HSTS) Presence & Evidence Check",
      "Content-Security-Policy (CSP) Presence Check",
      "X-Frame-Options Clickjacking Defense Check",
      "X-Content-Type-Options (nosniff) Check",
      "Referrer-Policy Check & Permissions-Policy Observation",
      "Server & X-Powered-By Version Disclosure Check",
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

  const faqSchema = buildFaqPageJsonLd(HEADER_FAQS);

  return (
    <div className="flex flex-col min-h-screen bg-[#F7F9FC] text-slate-900 selection:bg-sky-500 selection:text-white">
      <JsonLd data={breadcrumbSchema} />
      <JsonLd data={softwareSchema} />
      <JsonLd data={faqSchema} />

      <Navbar />

      <main className="flex-1">
        {/* Top Breadcrumbs */}
        <div className="border-b border-slate-200/80 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-3.5">
            <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs text-slate-500">
              <Link href="/" className="hover:text-slate-900 transition-colors">
                Home
              </Link>
              <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" aria-hidden="true" />
              <Link href="/tools" className="hover:text-slate-900 transition-colors">
                Tools
              </Link>
              <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" aria-hidden="true" />
              <span className="font-semibold text-slate-800 truncate" aria-current="page">
                HTTP Security Headers Checker
              </span>
            </nav>
          </div>
        </div>

        {/* Hero & Interactive Launcher */}
        <section className="relative overflow-hidden pt-12 pb-16 sm:pt-16 sm:pb-20 border-b border-slate-200/80 bg-gradient-to-b from-white via-white to-[#F7F9FC]">
          <div className="absolute inset-0 bg-[radial-gradient(#087fe8_1px,transparent_1px)] [background-size:24px_24px] opacity-[0.03] pointer-events-none" />
          <div className="relative max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200/80 shadow-xs">
              <Sparkles className="w-3.5 h-3.5 text-sky-600" aria-hidden="true" />
              <span>Browser Defense Header Inspector</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-black text-slate-950 tracking-tight leading-tight">
              HTTP Security Headers Checker
            </h1>

            <p className="max-w-2xl mx-auto text-base sm:text-lg text-slate-600 leading-relaxed">
              Check your live website for essential HTTP response headers—including HSTS, Content-Security-Policy (CSP), X-Frame-Options, X-Content-Type-Options, and Referrer-Policy—and identify server banner disclosures in seconds.
            </p>

            <div className="pt-2">
              <ToolScannerLauncher
                toolName="HTTP Security Headers Checker"
                toolSlug="security-headers-checker"
                buttonLabel="Analyze Security Headers"
                placeholder="example.com"
                helperText="Inspects live HTTP response headers returned by your domain."
                quickExamples={["example.com", "github.com", "cloudflare.com"]}
              />
            </div>
          </div>
        </section>

        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-12 sm:py-16 space-y-16">
          {/* 1. What HTTP Security Headers Are & Why They Matter */}
          <section aria-labelledby="headers-intro-heading" className="space-y-6">
            <div className="max-w-3xl space-y-3">
              <h2 id="headers-intro-heading" className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                What HTTP Security Headers Are &amp; Why They Matter
              </h2>
              <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                Whenever your server or CDN responds to a visitor, it sends HTTP metadata alongside the HTML document. <strong>HTTP security headers</strong> are defensive browser directives inside those responses that narrow permissive browser defaults—helping prevent clickjacking, MIME-sniffing, protocol downgrade attacks, and unauthorized script execution after TLS delivers the page.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2">
                <h3 className="text-base font-bold text-slate-900">1. HTTPS Alone Leaves Browser Gaps</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Encryption protects bytes on the wire, whereas headers govern what browsers allow inside the rendered tab (framing, third-party script execution, and referrer leaks).
                </p>
              </div>
              <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2">
                <h3 className="text-base font-bold text-slate-900">2. Passive External Verification</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  SiteSecura sends safe passive HTTP requests to inspect the response headers returned by your live endpoint—seeing the exact headers browsers and security auditors observe.
                </p>
              </div>
              <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2">
                <h3 className="text-base font-bold text-slate-900">3. High-Leverage Hardening</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Most defensive headers (<code>X-Content-Type-Options</code>, <code>X-Frame-Options</code>, <code>Referrer-Policy</code>) can be configured cleanly in your server or CDN layer with careful staging.
                </p>
              </div>
            </div>
          </section>

          {/* 2. Exact Scanner Checks vs Educational Headers */}
          <section aria-labelledby="headers-checked-heading" className="space-y-6">
            <div className="max-w-3xl space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" aria-hidden="true" />
                <span>Actively Scored vs. Informational Observation</span>
              </div>
              <h2 id="headers-checked-heading" className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                Headers Evaluated by SiteSecura (<code>headers_check.py</code>)
              </h2>
              <p className="text-sm text-slate-600">
                SiteSecura separates headers that affect your 0–100 score from informational headers documented for best practices.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {HEADER_SPECS.map((spec) => (
                <div
                  key={spec.header}
                  className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                      <FileCode className="w-4 h-4 text-sky-600 shrink-0" aria-hidden="true" />
                      <span>{spec.header}</span>
                    </h3>
                    <span
                      className={
                        spec.scored
                          ? "text-[11px] font-semibold text-sky-700 bg-sky-50 border border-sky-200 px-2.5 py-0.5 rounded-md"
                          : "text-[11px] font-semibold text-slate-600 bg-slate-100 border border-slate-200 px-2.5 py-0.5 rounded-md"
                      }
                    >
                      {spec.scoringStatus}
                    </span>
                  </div>
                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                    {spec.purpose}
                  </p>
                  <p className="text-xs text-slate-500 leading-relaxed pt-1 border-t border-slate-100">
                    <span className="font-semibold text-slate-700">Rollout note: </span>
                    {spec.caution}
                  </p>
                </div>
              ))}
            </div>
          </section>

          {/* 3. Practical Staged Remediation Guidance */}
          <section aria-labelledby="headers-remediation-heading" className="bg-white rounded-3xl p-6 sm:p-8 lg:p-10 border border-slate-200/90 shadow-xs space-y-6">
            <div className="max-w-3xl space-y-2">
              <h2 id="headers-remediation-heading" className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                Understanding Missing Headers &amp; Safe Staged Remediation
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed">
                Avoid pasting aggressive global headers blindly—no single template fits every site without verifying subdomain TLS coverage and third-party scripts first. Stage HSTS and CSP carefully, and generate tailored baseline configurations with our{" "}
                <Link href="/docs/tools/security-config-generator" className="text-sky-600 hover:underline font-semibold">
                  Security Config Generator
                </Link>.
              </p>
            </div>

            <div className="bg-slate-900 rounded-2xl p-5 text-slate-100 font-mono text-xs overflow-x-auto border border-slate-800 space-y-2">
              <div className="font-sans text-xs font-semibold text-slate-300 flex flex-wrap items-center justify-between gap-2">
                <span>Illustrative Low-Risk Nginx Starter Example (Verify in Staging First)</span>
                <span className="text-[11px] text-sky-300 bg-sky-950 px-2 py-0.5 rounded border border-sky-800">
                  Short HSTS Canary + Baseline Headers
                </span>
              </div>
              <pre className="text-slate-200 leading-relaxed">
{`# Safe starting baseline (verify your app & subdomains before expanding max-age or CSP)
add_header X-Content-Type-Options "nosniff" always;
add_header X-Frame-Options "SAMEORIGIN" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;

# Start HSTS with a short canary max-age (300s) before scaling to 31536000s (HTTPS responses only)
add_header Strict-Transport-Security "max-age=300" always;

# Test CSP first with Content-Security-Policy-Report-Only before enforcing
# add_header Content-Security-Policy-Report-Only "default-src 'self'; object-src 'none';" always;`}
              </pre>
            </div>

            <div className="bg-amber-50/70 rounded-2xl p-5 border border-amber-200/80 space-y-2">
              <div className="flex items-center gap-2 text-amber-900">
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" aria-hidden="true" />
                <h3 className="text-sm font-bold">Important Assessment Limitations</h3>
              </div>
              <ul className="text-xs sm:text-sm text-amber-900/90 space-y-1.5">
                <li>• SiteSecura evaluates response headers returned at the scanned target URL; authenticated internal pages or separate API subdomains can serve different header rules.</li>
                <li>• Having defensive headers reduces client-side exposure but does not guarantee immunity from XSS, application logic flaws, or server vulnerabilities.</li>
                <li>• <code>Permissions-Policy</code> is recorded for informational inspection and is not currently deducted in the 0–100 score.</li>
              </ul>
            </div>
          </section>

          {/* 4. Related Tools & Documentation */}
          <section aria-labelledby="headers-related-heading" className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 id="headers-related-heading" className="text-2xl font-bold text-slate-900 tracking-tight">
                  Companion Tools &amp; Header Guides
                </h2>
                <p className="text-sm text-slate-600 mt-1">
                  Validate CSP directives in depth or check your full external posture.
                </p>
              </div>
              <Link href="/tools" className="inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700">
                <span>All Free Tools</span>
                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
              </Link>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <Link
                href="/tools/csp-policy-analyzer"
                className="group bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs hover:border-sky-300 transition-all flex flex-col justify-between space-y-3"
              >
                <div className="space-y-2">
                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-sky-700 bg-sky-50 px-2.5 py-0.5 rounded-full">
                    <Wrench className="w-3 h-3" aria-hidden="true" />
                    CSP Inspector
                  </span>
                  <h3 className="text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                    CSP Policy Analyzer
                  </h3>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    Test raw CSP strings offline or inspect live URL policies for W3C Level 3 directive fallbacks and bypasses.
                  </p>
                </div>
                <span className="text-xs font-bold text-sky-600 inline-flex items-center gap-1">
                  Open CSP Policy Analyzer <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </span>
              </Link>

              <Link
                href="/tools/website-security-checker"
                className="group bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs hover:border-sky-300 transition-all flex flex-col justify-between space-y-3"
              >
                <div className="space-y-2">
                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-sky-700 bg-sky-50 px-2.5 py-0.5 rounded-full">
                    <Shield className="w-3 h-3" aria-hidden="true" />
                    Full Scan
                  </span>
                  <h3 className="text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                    Website Security Checker
                  </h3>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    Evaluate HTTP headers alongside HTTPS/TLS certificates, cookie flags, and DNS email authentication.
                  </p>
                </div>
                <span className="text-xs font-bold text-sky-600 inline-flex items-center gap-1">
                  Open Website Security Checker <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </span>
              </Link>

              <Link
                href="/blog/content-security-policy-csp-guide-for-developers"
                className="group bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs hover:border-sky-300 transition-all flex flex-col justify-between space-y-3"
              >
                <div className="space-y-2">
                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-700 bg-emerald-50 px-2.5 py-0.5 rounded-full">
                    <BookOpen className="w-3 h-3" aria-hidden="true" />
                    Developer Guide
                  </span>
                  <h3 className="text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                    Content Security Policy (CSP) Practical Guide
                  </h3>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    Learn CSP directives, nonces, hashes, Report-Only testing, and Nginx header inheritance pitfalls.
                  </p>
                </div>
                <span className="text-xs font-bold text-sky-600 inline-flex items-center gap-1">
                  Read CSP Guide <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </span>
              </Link>
            </div>

            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600 bg-white rounded-2xl border border-slate-200/80 px-5 py-3.5">
              <span className="font-bold text-slate-800">Related Articles &amp; Docs:</span>
              <Link href="/blog/what-are-security-headers-and-why-they-matter" className="text-sky-600 hover:underline font-medium">
                What Are Security Headers?
              </Link>
              <Link href="/blog/how-to-configure-hsts-without-breaking-subdomains" className="text-sky-600 hover:underline font-medium">
                Configure HSTS Without Breaking Subdomains
              </Link>
              <Link href="/docs/security-checks/http-security-headers" className="text-sky-600 hover:underline font-medium">
                HTTP Security Headers Docs
              </Link>
              <Link href="/docs/tools/security-config-generator" className="text-sky-600 hover:underline font-medium">
                Security Config Generator
              </Link>
            </div>
          </section>

          {/* 5. Frequently Asked Questions */}
          <section aria-labelledby="headers-faq-heading" className="space-y-6">
            <div className="max-w-2xl space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200">
                <HelpCircle className="w-3.5 h-3.5 text-sky-600" aria-hidden="true" />
                <span>Common Security Header Questions</span>
              </div>
              <h2 id="headers-faq-heading" className="text-2xl font-bold text-slate-900 tracking-tight">
                Frequently Asked Questions
              </h2>
            </div>

            <ToolFaqAccordion faqs={HEADER_FAQS} idPrefix="headers-faq" />
          </section>

          {/* 6. Monitoring CTA */}
          <section className="rounded-3xl bg-gradient-to-br from-slate-900 via-slate-950 to-slate-900 text-white p-8 sm:p-12 shadow-xl relative overflow-hidden">
            <div className="relative z-10 max-w-2xl space-y-4">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-sky-950/80 text-sky-400 border border-sky-800/80">
                <Info className="w-3.5 h-3.5 text-sky-400" aria-hidden="true" />
                <span>Catch Configuration Drift Early</span>
              </div>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
                Monitor Response Headers Across Deploys
              </h2>
              <p className="text-sm text-slate-300 leading-relaxed">
                CDN edits and proxy updates frequently drop defensive headers silently. Run automated posture scans to spot missing HSTS, CSP, or framing headers right away.
              </p>
              <div className="flex flex-wrap gap-3 pt-2">
                <Link
                  href="/tools/website-security-checker"
                  className="inline-flex items-center gap-2 px-6 py-3 rounded-xl font-bold text-sm bg-sky-600 hover:bg-sky-500 text-white transition-all"
                >
                  <span>Run Full Website Security Scan</span>
                  <ArrowRight className="w-4 h-4" aria-hidden="true" />
                </Link>
                <Link
                  href="/features/change-notifications"
                  className="inline-flex items-center gap-2 px-5 py-3 rounded-xl font-bold text-sm bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700 transition-all"
                >
                  <span>Change Notifications</span>
                </Link>
              </div>
            </div>
          </section>
        </div>
      </main>

      <Footer />
    </div>
  );
}
