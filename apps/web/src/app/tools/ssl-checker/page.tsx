import React from "react";
import { Metadata } from "next";
import Link from "next/link";
import {
  Shield,
  ShieldCheck,
  Lock,
  CheckCircle2,
  AlertTriangle,
  HelpCircle,
  ArrowRight,
  ChevronRight,
  BookOpen,
  Layers,
  Sparkles,
  Wrench,
  Clock,
  Globe,
  FileCheck,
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
  title: "SSL Certificate Checker - Check SSL Validity & Expiry | SiteSecura",
  description:
    "Check SSL/TLS certificate validity, expiration countdown, issuer CA chain, SAN hostnames, and negotiated TLS 1.2 or 1.3 protocol on port 443 with SiteSecura.",
  path: "/tools/ssl-checker",
  preset: "scanner",
  absoluteTitle: true,
  robots: {
    index: true,
    follow: true,
  },
  twitterDescription:
    "Inspect SSL/TLS certificate expiration, trusted CA chain, SAN coverage, and TLS protocol version with SiteSecura.",
});

const SSL_CHECK_ITEMS = [
  {
    name: "Certificate Validity Window & Expiry",
    badge: "Critical / Warning Thresholds",
    description:
      "Reads the X.509 Not Before and Not After UTC timestamps and calculates days remaining. Flags expired certificates (< 0 days, -30 pts Critical) and certificates expiring within 14 days (<= 14 days, -10 pts Warning).",
  },
  {
    name: "Hostname & Subject Alternative Name (SAN) Match",
    badge: "Strict Hostname Verification",
    description:
      "Enforces strict hostname verification against dNSName Subject Alternative Name entries per RFC 6125, catching certificates that omit www, apex domains, or specific subdomains.",
  },
  {
    name: "Trusted CA & Intermediate Chain Verification",
    badge: "System Trust Store Validation",
    description:
      "Verifies the leaf certificate and intermediate chain against standard public Certificate Authority roots during a strict TLS handshake (CERT_REQUIRED), catching self-signed or unchained certs.",
  },
  {
    name: "Negotiated TLS Version & Cipher Suite",
    badge: "TLS 1.2 / TLS 1.3 Inspection",
    description:
      "Connects directly to the validated public IP on port 443 using SNI (preventing DNS rebinding) and records the negotiated TLS protocol version and active cipher suite.",
  },
];

const BROWSER_ERRORS = [
  {
    code: "NET::ERR_CERT_DATE_INVALID",
    cause: "Certificate has expired past Not After, is not yet valid, or visitor device clock is wrong.",
    action: "Check live expiration date, renew ACME/CA cert, and reload your web server.",
  },
  {
    code: "NET::ERR_CERT_COMMON_NAME_INVALID",
    cause: "Visited hostname (such as www vs. apex) is missing from the certificate SAN extension.",
    action: "Reissue certificate covering all served hostnames in Subject Alternative Names.",
  },
  {
    code: "NET::ERR_CERT_AUTHORITY_INVALID",
    cause: "Certificate is self-signed, untrusted, or server sends cert.pem without intermediate chain.",
    action: "Serve fullchain.pem (leaf + intermediates) from a publicly trusted CA.",
  },
  {
    code: "ERR_SSL_VERSION_OR_CIPHER_MISMATCH",
    cause: "Server only offers retired protocols (SSLv3, TLS 1.0/1.1) or lacks compatible ciphers.",
    action: "Enable TLS 1.2 and TLS 1.3 in Nginx, Apache, or CDN edge settings.",
  },
];

const SSL_FAQS: ToolFaqAccordionItem[] = [
  {
    question: "What does an SSL/TLS certificate check verify?",
    answer:
      "SiteSecura resolves your public domain safely (with SSRF protection), connects directly to port 443 using SNI and strict certificate verification, and inspects the X.509 certificate: active date range, days remaining before expiry, Subject Alternative Names (SAN), issuing Certificate Authority, trust-chain validity, and negotiated TLS version and cipher.",
  },
  {
    question: "When does SiteSecura warn that an SSL certificate is expiring soon?",
    answer:
      "In the live scanner engine, SiteSecura raises a High Warning (-10 score impact) when 14 days or fewer remain before expiration, and a Critical failure (-30 score impact) once days remaining drop below zero. Paired with ongoing monitoring, this helps catch broken automated renewals before visitors hit browser blocks.",
  },
  {
    question: "Why does my certificate work on desktop Chrome but fail on mobile devices?",
    answer:
      "That pattern almost always means your server is serving only the leaf certificate (cert.pem) without the intermediate CA bundle (fullchain.pem). Desktop browsers may mask missing intermediates using cached certificates or Authority Information Access (AIA) fetches, whereas mobile browsers reject incomplete chains.",
  },
  {
    question: "What causes a hostname mismatch SSL warning?",
    answer:
      "Modern browsers verify hostnames against Subject Alternative Name (SAN) entries rather than the legacy Common Name. A mismatch occurs when a visitor loads https://www.example.com or https://app.example.com while the certificate only lists example.com. Wildcards (*.example.com) cover one subdomain level and do not include the bare apex domain.",
  },
  {
    question: "Does a valid SSL certificate guarantee that my website is completely secure?",
    answer:
      "No. A valid SSL/TLS certificate confirms transport encryption and server identity between the visitor's browser and your web server. It does not check application source code, database permissions, authentication flaws, or outdated CMS plugins, and it does not replace HTTP security headers or server hardening.",
  },
  {
    question: "Does this SSL checker inspect internal servers or custom ports?",
    answer:
      "No. For safety and uniform web perimeter behavior, SiteSecura blocks private/loopback/metadata IPs via SSRF protections and performs standard HTTPS port 443 handshakes with public root CA trust stores rather than private internal corporate CAs or client-side mTLS certificates.",
  },
];

export default function SslCheckerPage() {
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
        name: "SSL Certificate Checker",
        item: `${siteUrl}/tools/ssl-checker`,
      },
    ],
  };

  const softwareSchema = {
    "@context": "https://schema.org",
    "@type": "WebApplication",
    name: "SiteSecura SSL Certificate Checker",
    url: `${siteUrl}/tools/ssl-checker`,
    applicationCategory: "SecurityApplication",
    operatingSystem: "All",
    browserRequirements: "Requires JavaScript. Requires HTML5.",
    description:
      "Inspect SSL/TLS certificate validity, expiration countdown, issuer CA chain, SAN hostname coverage, and TLS 1.2 or 1.3 protocol negotiation on port 443.",
    featureList: [
      "Direct Port 443 TLS Connection With Socket IP Pinning & SNI",
      "X.509 Validity Window & <= 14-Day Expiry Warning",
      "Public Root CA & Intermediate Chain Verification",
      "Subject Alternative Name (SAN) Hostname Matching",
      "Negotiated TLS Version (TLS 1.2 / TLS 1.3) & Active Cipher Reporting",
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

  const faqSchema = buildFaqPageJsonLd(SSL_FAQS);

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
                SSL Certificate Checker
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
              <span>TLS Transport Encryption Audit</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-black text-slate-950 tracking-tight leading-tight">
              SSL Certificate Checker
            </h1>

            <p className="max-w-2xl mx-auto text-base sm:text-lg text-slate-600 leading-relaxed">
              Test your domain&apos;s live SSL/TLS certificate on port 443. Check certificate expiration dates, Subject Alternative Names (SAN), issuing Certificate Authority trust, and TLS 1.2 or TLS 1.3 negotiation before browser warnings lock out visitors.
            </p>

            <div className="pt-2">
              <ToolScannerLauncher
                toolName="SSL Certificate Checker"
                toolSlug="ssl-checker"
                buttonLabel="Check SSL Certificate"
                placeholder="example.com"
                helperText="Connects via TLS on port 443 to inspect X.509 certificate health."
                quickExamples={["example.com", "cloudflare.com", "github.com"]}
              />
            </div>
          </div>
        </section>

        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-12 sm:py-16 space-y-16">
          {/* 1. What an SSL Certificate Checker Does & How to Check */}
          <section aria-labelledby="how-ssl-works-heading" className="space-y-8">
            <div className="max-w-3xl space-y-3">
              <h2 id="how-ssl-works-heading" className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                What the SSL/TLS Certificate Checker Does &amp; How It Works
              </h2>
              <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                When a browser loads an <code>https://</code> website, it expects an unexpired, publicly trusted X.509 certificate covering the exact domain requested. SiteSecura performs an outbound passive TLS handshake on port 443 against your domain&apos;s validated public IP—requiring zero server agents or firewall changes.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2.5">
                <div className="w-8 h-8 rounded-xl bg-sky-100 text-sky-700 font-bold text-sm flex items-center justify-center">
                  1
                </div>
                <h3 className="text-base font-bold text-slate-900">Enter Your Domain</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Type a public domain name (such as <code>example.com</code> or <code>www.example.com</code>). SSRF checks block loopback and private IP ranges automatically.
                </p>
              </div>
              <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2.5">
                <div className="w-8 h-8 rounded-xl bg-sky-100 text-sky-700 font-bold text-sm flex items-center justify-center">
                  2
                </div>
                <h3 className="text-base font-bold text-slate-900">Direct Port 443 Handshake</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  SiteSecura connects to the pinned public IP with Server Name Indication (SNI) and standard certificate chain verification enabled.
                </p>
              </div>
              <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2.5">
                <div className="w-8 h-8 rounded-xl bg-sky-100 text-sky-700 font-bold text-sm flex items-center justify-center">
                  3
                </div>
                <h3 className="text-base font-bold text-slate-900">Inspect Findings &amp; Expiry</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Review issuer details, days remaining until <code>Not After</code>, SAN hostnames, TLS protocol version, cipher suite, and HTTPS redirect posture.
                </p>
              </div>
            </div>
          </section>

          {/* 2. Verified SSL/TLS Inspection Signals */}
          <section aria-labelledby="ssl-checks-heading" className="space-y-6">
            <div className="max-w-3xl space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" aria-hidden="true" />
                <span>Verified Scanner Checks</span>
              </div>
              <h2 id="ssl-checks-heading" className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                Key SSL/TLS Properties Checked
              </h2>
              <p className="text-sm text-slate-600">
                Each finding reflects checks directly executed by SiteSecura&apos;s passive TLS inspection module (<code>ssl_check.py</code>).
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {SSL_CHECK_ITEMS.map((item) => (
                <div
                  key={item.name}
                  className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                      <Lock className="w-4 h-4 text-sky-600 shrink-0" aria-hidden="true" />
                      <span>{item.name}</span>
                    </h3>
                    <span className="text-[11px] font-semibold text-slate-600 bg-slate-100 px-2.5 py-0.5 rounded-md">
                      {item.badge}
                    </span>
                  </div>
                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                    {item.description}
                  </p>
                </div>
              ))}
            </div>
          </section>

          {/* 3. Deep Technical Reference: Expiry, SANs, CAs, Intermediate Chains & TLS Config */}
          <section aria-labelledby="ssl-concepts-heading" className="bg-white rounded-3xl p-6 sm:p-8 lg:p-10 border border-slate-200/90 shadow-xs space-y-8">
            <div className="max-w-3xl space-y-2">
              <h2 id="ssl-concepts-heading" className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                Understanding Certificate Validity, SANs, Chains &amp; TLS Configuration
              </h2>
              <p className="text-sm text-slate-600">
                Most sudden HTTPS outages come from four predictable operational gaps rather than broken cryptography.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-2">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Clock className="w-4 h-4 text-sky-600 shrink-0" aria-hidden="true" />
                  <span>Certificate Validity &amp; 14-Day Expiry Threshold</span>
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Automated authorities such as Let&apos;s Encrypt issue 90-day certificates where cron or systemd renewals normally run 30 days early. When ACME validation breaks silently, the site keeps serving until the <code>Not After</code> second expires. SiteSecura alerts with a warning at <strong>&le; 14 days remaining</strong> (-10 pts) and flags expired certs as Critical (-30 pts).
                </p>
              </div>

              <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-2">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Globe className="w-4 h-4 text-sky-600 shrink-0" aria-hidden="true" />
                  <span>Hostname &amp; SAN Coverage (<code>www</code> vs. Apex)</span>
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Browsers ignore deprecated <code>Common Name</code> attributes and match strictly against Subject Alternative Names (<code>SAN</code>). Always request SAN coverage for both <code>example.com</code> and <code>www.example.com</code>. Remember that <code>*.example.com</code> covers first-level subdomains (<code>app.example.com</code>) but does not cover the bare apex domain.
                </p>
              </div>

              <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-2">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-sky-600 shrink-0" aria-hidden="true" />
                  <span>Trusted CAs &amp; Intermediate Certificate Chains</span>
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Root Certificate Authorities sign Intermediate CAs, which sign your leaf cert (<code>cert.pem</code>). Web servers must present <strong><code>fullchain.pem</code></strong> (leaf + intermediates). Serving <code>cert.pem</code> alone often slips past desktop Chrome via local caches or AIA fetches while failing on mobile Safari, Android, and <code>curl</code>.
                </p>
              </div>

              <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-2">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <FileCheck className="w-4 h-4 text-sky-600 shrink-0" aria-hidden="true" />
                  <span>HTTPS Redirects &amp; TLS 1.2 / TLS 1.3 Config</span>
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  A valid certificate only protects traffic that actually arrives over HTTPS. Ensure port 80 redirects permanently to HTTPS and configure servers for TLS 1.2 and TLS 1.3 (disabling retired SSLv3, TLS 1.0, and TLS 1.1). Verify redirects alongside certs in our{" "}
                  <Link href="/tools/http-status-checker" className="text-sky-600 hover:text-sky-700 font-semibold underline underline-offset-2">
                    HTTP Status &amp; Redirect Checker
                  </Link>.
                </p>
              </div>
            </div>
          </section>

          {/* 4. Common Browser Errors Table */}
          <section aria-labelledby="browser-errors-heading" className="space-y-6">
            <div className="max-w-3xl space-y-2">
              <h2 id="browser-errors-heading" className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                Common Browser Certificate Errors &amp; Fixes
              </h2>
              <p className="text-sm text-slate-600">
                Match the exact warning shown in Chrome or Firefox to the underlying server fix.
              </p>
            </div>

            <div className="bg-white rounded-2xl border border-slate-200/90 shadow-xs overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs sm:text-sm">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50/80 text-slate-900 font-bold">
                    <th className="py-3.5 px-4">Browser Error Code</th>
                    <th className="py-3.5 px-4">Likely Root Cause</th>
                    <th className="py-3.5 px-4">Practical Fix</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-600">
                  {BROWSER_ERRORS.map((row) => (
                    <tr key={row.code}>
                      <td className="py-3.5 px-4 font-mono text-xs text-slate-900 whitespace-nowrap">
                        {row.code}
                      </td>
                      <td className="py-3.5 px-4">{row.cause}</td>
                      <td className="py-3.5 px-4 text-slate-700">{row.action}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* 5. Interpreting Results: What Passing Does & Does Not Establish */}
          <section aria-labelledby="ssl-results-heading" className="space-y-6">
            <div className="max-w-3xl space-y-2">
              <h2 id="ssl-results-heading" className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                What a Successful SSL Result Does (and Does Not) Establish
              </h2>
              <p className="text-sm text-slate-600">
                Understand exactly how SiteSecura scores SSL/TLS checks and where transport verification ends.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="bg-white rounded-2xl p-5 border border-slate-200/90 shadow-xs space-y-2">
                <span className="inline-block text-xs font-bold px-2.5 py-1 rounded-lg bg-emerald-50 text-emerald-700 border border-emerald-200">
                  Pass (0 deduction)
                </span>
                <h3 className="text-sm font-bold text-slate-900">Trusted &amp; Current</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Certificate is valid (&gt; 14 days left), signed by a public CA, and matches the domain SAN.
                </p>
              </div>
              <div className="bg-white rounded-2xl p-5 border border-slate-200/90 shadow-xs space-y-2">
                <span className="inline-block text-xs font-bold px-2.5 py-1 rounded-lg bg-amber-50 text-amber-700 border border-amber-200">
                  Warning (-10 pts)
                </span>
                <h3 className="text-sm font-bold text-slate-900">Expiring (&le; 14 Days)</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Renewal is urgent; automated ACME timers or CDN cert provisioning should be inspected immediately.
                </p>
              </div>
              <div className="bg-white rounded-2xl p-5 border border-slate-200/90 shadow-xs space-y-2">
                <span className="inline-block text-xs font-bold px-2.5 py-1 rounded-lg bg-red-50 text-red-700 border border-red-200">
                  Critical (-25 to -30 pts)
                </span>
                <h3 className="text-sm font-bold text-slate-900">Expired or Invalid Chain</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Certificate expired, hostname mismatch, self-signed CA, or broken intermediate chain.
                </p>
              </div>
              <div className="bg-white rounded-2xl p-5 border border-slate-200/90 shadow-xs space-y-2">
                <span className="inline-block text-xs font-bold px-2.5 py-1 rounded-lg bg-sky-50 text-sky-700 border border-sky-200">
                  Scope Boundary
                </span>
                <h3 className="text-sm font-bold text-slate-900">Transport Only</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  TLS checks verify encrypted transit and server identity—not app code, SQLi, XSS, or login security.
                </p>
              </div>
            </div>

            <div className="bg-amber-50/70 rounded-3xl p-6 sm:p-8 border border-amber-200/80 space-y-3">
              <div className="flex items-center gap-2 text-amber-900">
                <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" aria-hidden="true" />
                <h3 className="text-lg font-bold">Important Technical Scope &amp; Limitations</h3>
              </div>
              <ul className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-xs sm:text-sm text-amber-900/90">
                <li>• Does not prove backend application code, APIs, or CMS plugins are free of vulnerabilities.</li>
                <li>• Inspects public port 443 endpoints using standard public CA trust roots—not custom ports or internal enterprise/mTLS CAs.</li>
                <li>• Does not enumerate every possible historical cipher combination offline or inspect private key HSM storage.</li>
                <li>• Cannot verify OCSP/CRL revocation if an external CA responder is temporarily unreachable.</li>
              </ul>
            </div>
          </section>

          {/* 6. Related Tools & Learning Resources */}
          <section aria-labelledby="ssl-related-heading" className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 id="ssl-related-heading" className="text-2xl font-bold text-slate-900 tracking-tight">
                  Related Tools, Guides &amp; Documentation
                </h2>
                <p className="text-sm text-slate-600 mt-1">
                  Pair SSL verification with redirect tracing, header checks, and troubleshooting guides.
                </p>
              </div>
              <Link
                href="/tools"
                className="inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700"
              >
                <span>All Free Tools</span>
                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
              </Link>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <Link
                href="/tools/website-security-checker"
                className="group bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs hover:border-sky-300 transition-all flex flex-col justify-between space-y-3"
              >
                <div className="space-y-2">
                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-sky-700 bg-sky-50 px-2.5 py-0.5 rounded-full">
                    <Wrench className="w-3 h-3" aria-hidden="true" />
                    Full Perimeter Scan
                  </span>
                  <h3 className="text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                    Website Security Checker
                  </h3>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    Check HTTPS, SSL/TLS, security headers, cookie flags, and DNS email records together on a 0–100 scale.
                  </p>
                </div>
                <span className="text-xs font-bold text-sky-600 inline-flex items-center gap-1">
                  Open Website Security Checker <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </span>
              </Link>

              <Link
                href="/tools/http-status-checker"
                className="group bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs hover:border-sky-300 transition-all flex flex-col justify-between space-y-3"
              >
                <div className="space-y-2">
                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-sky-700 bg-sky-50 px-2.5 py-0.5 rounded-full">
                    <Layers className="w-3 h-3" aria-hidden="true" />
                    Redirect Tracer
                  </span>
                  <h3 className="text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                    HTTP Status &amp; Redirect Checker
                  </h3>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    Verify <code>http://</code> redirects permanently to <code>https://</code> cleanly without loops or downgrade hops.
                  </p>
                </div>
                <span className="text-xs font-bold text-sky-600 inline-flex items-center gap-1">
                  Check HTTP Redirects <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </span>
              </Link>

              <Link
                href="/blog/ssl-certificate-errors-explained-causes-and-fixes"
                className="group bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs hover:border-sky-300 transition-all flex flex-col justify-between space-y-3"
              >
                <div className="space-y-2">
                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-700 bg-emerald-50 px-2.5 py-0.5 rounded-full">
                    <BookOpen className="w-3 h-3" aria-hidden="true" />
                    Troubleshooting Guide
                  </span>
                  <h3 className="text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                    SSL Certificate Errors Explained
                  </h3>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    Step-by-step fixes for expired certs, broken intermediate chains (<code>fullchain.pem</code>), and SAN mismatches.
                  </p>
                </div>
                <span className="text-xs font-bold text-sky-600 inline-flex items-center gap-1">
                  Read Troubleshooting Guide <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </span>
              </Link>
            </div>

            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600 bg-white rounded-2xl border border-slate-200/80 px-5 py-3.5">
              <span className="font-bold text-slate-800">Further Reading:</span>
              <Link href="/blog/https-vs-ssl-vs-tls-difference" className="text-sky-600 hover:underline font-medium">
                HTTPS vs SSL vs TLS Explained
              </Link>
              <Link href="/docs/security-checks/ssl-tls-certificates" className="text-sky-600 hover:underline font-medium">
                SSL/TLS Technical Documentation
              </Link>
              <Link href="/docs/monitoring/scheduled-scans-and-alerts" className="text-sky-600 hover:underline font-medium">
                Automated Expiry Alerts
              </Link>
              <Link href="/glossary" className="text-sky-600 hover:underline font-medium">
                Security Glossary
              </Link>
            </div>
          </section>

          {/* 7. Frequently Asked Questions (All answers rendered in SSR DOM) */}
          <section aria-labelledby="ssl-faq-heading" className="space-y-6">
            <div className="max-w-2xl space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200">
                <HelpCircle className="w-3.5 h-3.5 text-sky-600" aria-hidden="true" />
                <span>Common SSL/TLS Questions</span>
              </div>
              <h2 id="ssl-faq-heading" className="text-2xl font-bold text-slate-900 tracking-tight">
                Frequently Asked Questions
              </h2>
            </div>

            <ToolFaqAccordion faqs={SSL_FAQS} idPrefix="ssl-faq" />
          </section>

          {/* 8. Monitoring CTA */}
          <section className="rounded-3xl bg-gradient-to-br from-slate-900 via-slate-950 to-slate-900 text-white p-8 sm:p-12 shadow-xl relative overflow-hidden">
            <div className="relative z-10 max-w-2xl space-y-4">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-sky-950/80 text-sky-400 border border-sky-800/80">
                <Shield className="w-3.5 h-3.5 text-sky-400" aria-hidden="true" />
                <span>Prevent Unexpected Expiry Outages</span>
              </div>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
                Track Certificate Renewals Automatically
              </h2>
              <p className="text-sm text-slate-300 leading-relaxed">
                Don&apos;t rely solely on a manual one-time lookup. Monitor your domains continuously and catch approaching SSL expirations, redirect regressions, and header drift before visitors see warnings.
              </p>
              <div className="flex flex-wrap gap-3 pt-2">
                <Link
                  href="/tools/website-security-checker"
                  className="inline-flex items-center gap-2 px-6 py-3 rounded-xl font-bold text-sm bg-sky-600 hover:bg-sky-500 text-white transition-all"
                >
                  <span>Run Full Website Security Check</span>
                  <ArrowRight className="w-4 h-4" aria-hidden="true" />
                </Link>
                <Link
                  href="/features/automated-monitoring"
                  className="inline-flex items-center gap-2 px-5 py-3 rounded-xl font-bold text-sm bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700 transition-all"
                >
                  <span>Explore Monitoring Features</span>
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
