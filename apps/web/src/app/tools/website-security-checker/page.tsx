import React from "react";
import { Metadata } from "next";
import Link from "next/link";
import {
  Shield,
  ShieldCheck,
  Lock,
  FileCode,
  Mail,
  Globe,
  Cookie,
  Cpu,
  CheckCircle2,
  AlertTriangle,
  Info,
  HelpCircle,
  ArrowRight,
  ChevronRight,
  Activity,
  Bell,
  Clock,
  BookOpen,
  Layers,
  Sparkles,
  Wrench,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { getSiteUrl, buildFaqPageJsonLd, buildSocialMetadata } from "@/lib/seo";
import { ToolScannerLauncher } from "@/components/tools/ToolScannerLauncher";
import {
  WebsiteSecurityFaqAccordion,
  WebsiteSecurityFaqItem,
} from "@/components/tools/website-security/WebsiteSecurityFaqAccordion";

export const metadata: Metadata = buildSocialMetadata({
  title: "Website Security Checker - Scan Your Website | SiteSecura",
  description:
    "Check your website security with SiteSecura. Review HTTPS, SSL/TLS certificates, security headers, cookies, SPF and DMARC records, and get practical fixes.",
  path: "/tools/website-security-checker",
  preset: "scanner",
  absoluteTitle: true,
  robots: {
    index: true,
    follow: true,
  },
  twitterDescription:
    "Check HTTPS, SSL/TLS certificates, HTTP security headers, cookies, and SPF/DMARC email records with SiteSecura.",
});

interface DetailedCheckSpec {
  id: string;
  title: string;
  categoryWeight: string;
  iconName: "https" | "ssl" | "headers" | "cookies" | "dns" | "tech";
  whatItMeans: string;
  whyCare: string;
  successResult: string;
  failedResult: string;
  nextSteps: string;
  relatedToolHref?: string;
  relatedToolLabel?: string;
}

const CHECK_SPECS: DetailedCheckSpec[] = [
  {
    id: "https-redirects",
    title: "HTTPS Availability & HTTP-to-HTTPS Redirects",
    categoryWeight: "Part of HTTPS & TLS (30 pts) and Server Hygiene (15 pts)",
    iconName: "https",
    whatItMeans:
      "SiteSecura checks whether your domain responds over encrypted HTTPS (port 443) and whether plain HTTP requests (port 80) automatically redirect visitors to HTTPS without loops or excessive hops.",
    whyCare:
      "If visitors type your domain without https:// or click an older http:// link, unencrypted traffic can be intercepted or modified on public Wi-Fi and untrusted networks, and browsers display 'Not Secure' warnings.",
    successResult:
      "HTTPS responds cleanly on port 443 and plain HTTP traffic automatically redirects to an https:// destination.",
    failedResult:
      "HTTPS is unreachable (-25 points), HTTP fails to redirect to HTTPS (-10 points), or redirects enter a loop (-15 points) or hit the redirect cap (-10 points).",
    nextSteps:
      "Install a valid TLS certificate and configure your web server or CDN to issue a permanent redirect from port 80 to port 443. You can verify the redirect path with our HTTP Status Checker.",
    relatedToolHref: "/tools/http-status-checker",
    relatedToolLabel: "Check HTTP redirects",
  },
  {
    id: "ssl-tls",
    title: "SSL/TLS Certificate Validity & Expiry",
    categoryWeight: "HTTPS & TLS (30 pts)",
    iconName: "ssl",
    whatItMeans:
      "Our scanner connects to port 443 using a pinned public IP and SNI hostname verification to inspect your X.509 certificate, issuing Certificate Authority (CA), Subject Alternative Names (SAN), days remaining before expiry, and negotiated TLS version and cipher.",
    whyCare:
      "An expired certificate or hostname mismatch immediately blocks visitors behind full-screen browser security warnings, breaking checkout flows, contact forms, and customer trust.",
    successResult:
      "The certificate is trusted by standard root CAs, matches your domain hostname, and has more than 14 days of validity remaining.",
    failedResult:
      "Certificate expired (-30 points), expiring within 14 days (-10 points), hostname or verification failure (-25 points), or TLS handshake failure/timeout (-15 to -20 points).",
    nextSteps:
      "Enable automated certificate renewal (such as ACME/Certbot or managed CDN SSL) and ensure both apex and www hostnames are covered in the certificate SAN list.",
    relatedToolHref: "/tools/ssl-checker",
    relatedToolLabel: "Inspect SSL/TLS details",
  },
  {
    id: "security-headers",
    title: "HTTP Security Headers",
    categoryWeight: "Security Headers (25 pts)",
    iconName: "headers",
    whatItMeans:
      "Evaluates the presence of five defensive response headers returned by your HTTPS endpoint: Strict-Transport-Security (HSTS), Content-Security-Policy (CSP), X-Frame-Options, X-Content-Type-Options, and Referrer-Policy.",
    whyCare:
      "These headers tell modern browsers how to protect your visitors against SSL stripping, Cross-Site Scripting (XSS), clickjacking inside hidden iframes, MIME-sniffing, and unintended referrer URL leakage.",
    successResult:
      "Defensive headers are present in server responses (Pass status with 0 point deductions).",
    failedResult:
      "Missing HSTS (-8 points), missing CSP (-8 points), missing X-Frame-Options (-4 points), missing X-Content-Type-Options (-3 points), or missing Referrer-Policy (-2 points).",
    nextSteps:
      "Add the missing headers in your web server (Nginx, Apache, Caddy), reverse proxy, or Next.js/CDN configuration. Test CSP policies carefully in Report-Only mode before enforcing.",
    relatedToolHref: "/tools/security-headers-checker",
    relatedToolLabel: "Audit security headers",
  },
  {
    id: "cookies",
    title: "Secure Cookie Configuration",
    categoryWeight: "Cookie Security (10 pts)",
    iconName: "cookies",
    whatItMeans:
      "Parses each Set-Cookie header returned on the initial HTTPS response individually to check for Secure, HttpOnly, and SameSite attributes. Static websites that do not set cookies are marked Not Applicable.",
    whyCare:
      "Session cookies missing Secure can leak over unencrypted HTTP; cookies missing HttpOnly can be read by injected JavaScript during an XSS attack; and cookies without SameSite are more exposed to Cross-Site Request Forgery (CSRF).",
    successResult:
      "All observed cookies include Secure, HttpOnly, and SameSite flags—or no cookies are set on the public landing response (Not Applicable, 0 deductions).",
    failedResult:
      "Observed cookies lack Secure (-5 points), HttpOnly (-3 points), or SameSite (-2 points), or cannot be parsed safely from attributes (-10 points).",
    nextSteps:
      "Update your application or framework cookie middleware to enforce Secure, HttpOnly, and SameSite=Lax (or Strict) on session and authentication cookies.",
  },
  {
    id: "dns-email",
    title: "SPF, DMARC & DNS Security Checks",
    categoryWeight: "DNS & Email Security (20 pts)",
    iconName: "dns",
    whatItMeans:
      "Queries public DNS records (A, AAAA, NS, MX, TXT, and DNSKEY) to verify whether your domain publishes an SPF record (v=spf1), a DMARC policy (_dmarc.<domain>), and cryptographic DNSSEC keys. DKIM is surfaced as an informational Unknown notice because passive scans cannot reliably guess provider-specific DKIM selectors.",
    whyCare:
      "Without SPF and DMARC, attackers can send phishing emails that appear to come from your domain, harming customers and hurting legitimate email deliverability to Gmail, Microsoft, and Yahoo inboxes.",
    successResult:
      "A valid v=spf1 TXT record and v=DMARC1 policy are published in DNS (and DNSKEY is detected if DNSSEC is enabled).",
    failedResult:
      "Missing SPF record (-7 points) or missing DMARC policy (-8 points) triggers a medium-severity warning. DNSSEC absence does not deduct points.",
    nextSteps:
      "Publish an SPF TXT record listing your authorized mail senders, create a _dmarc TXT record (starting with p=none for monitoring before moving to p=quarantine or p=reject), and verify DKIM in your email provider dashboard.",
    relatedToolHref: "/tools/email-security-checker",
    relatedToolLabel: "Check SPF & DMARC",
  },
  {
    id: "tech-hygiene",
    title: "Server Banner Disclosure & Technology Fingerprinting",
    categoryWeight: "Server Hygiene (15 pts)",
    iconName: "tech",
    whatItMeans:
      "Checks whether HTTP headers expose numeric software versions in the Server header or disclose backend frameworks via X-Powered-By. Also performs passive technology detection (identifying CDNs like Cloudflare or Vercel, web servers, CMS platforms like WordPress or Shopify, and frontend frameworks) from public headers and a bounded HTML sample.",
    whyCare:
      "Broadcasting exact server or PHP/framework version numbers makes automated reconnaissance easier for attackers searching for known vulnerabilities, while knowing your detected stack helps you keep plugins and runtimes patched.",
    successResult:
      "No numeric Server version or X-Powered-By header is disclosed. Passive technology detection appears strictly as an informational finding (0 score impact).",
    failedResult:
      "Server exposes version numbers or X-Powered-By is present (-3 points, Low severity warning).",
    nextSteps:
      "Configure ServerTokens Prod (Apache), server_tokens off; (Nginx), or disable X-Powered-By in your web framework, and keep detected CMS/framework components updated.",
  },
];

const SCORE_CATEGORIES = [
  {
    name: "HTTPS & TLS",
    key: "https_ssl",
    weight: 30,
    covers: "HTTPS availability on port 443, certificate trust/validity, expiration status, and TLS handshake.",
  },
  {
    name: "Security Headers",
    key: "security_headers",
    weight: 25,
    covers: "HSTS, Content-Security-Policy, X-Frame-Options, X-Content-Type-Options, and Referrer-Policy.",
  },
  {
    name: "DNS & Email Security",
    key: "dns_email",
    weight: 20,
    covers: "SPF record, DMARC policy, DNSSEC status, and informational DKIM guidance.",
  },
  {
    name: "Server Hygiene & Redirects",
    key: "server_hygiene",
    weight: 15,
    covers: "HTTP-to-HTTPS redirect behavior, redirect loops/limits, and server version header disclosure.",
  },
  {
    name: "Cookie Security",
    key: "cookie_security",
    weight: 10,
    covers: "Secure, HttpOnly, and SameSite flags on observed Set-Cookie headers.",
  },
];

const RISK_LEVELS = [
  {
    range: "90 – 100",
    label: "Excellent",
    badgeClass: "bg-emerald-50 text-emerald-700 border-emerald-200",
    meaning: "Strong perimeter hygiene across HTTPS, TLS, headers, cookies, and domain email authentication.",
  },
  {
    range: "75 – 89",
    label: "Good",
    badgeClass: "bg-sky-50 text-sky-700 border-sky-200",
    meaning: "Solid baseline encryption with a few missing headers, cookie attributes, or email policy improvements.",
  },
  {
    range: "60 – 74",
    label: "Medium Risk",
    badgeClass: "bg-amber-50 text-amber-700 border-amber-200",
    meaning: "Noticeable defensive gaps (such as missing HSTS, CSP, SPF, or DMARC) that should be prioritized.",
  },
  {
    range: "40 – 59",
    label: "High Risk",
    badgeClass: "bg-orange-50 text-orange-700 border-orange-200",
    meaning: "Significant perimeter exposure or multiple missing transport, header, and DNS safeguards.",
  },
  {
    range: "0 – 39",
    label: "Critical Risk",
    badgeClass: "bg-red-50 text-red-700 border-red-200",
    meaning: "Severe configuration failure such as unavailable HTTPS, expired/invalid SSL, or multiple major gaps.",
  },
];

const EXAMPLE_FINDINGS = [
  {
    title: "HTTPS Not Available or SSL Certificate Expired",
    severity: "Critical",
    impact: "-25 to -30 pts",
    badgeClass: "bg-red-50 text-red-700 border-red-200",
    summary:
      "Port 443 fails to establish a trusted TLS handshake, or the certificate's validity window has ended.",
    remediation:
      "Install or renew an SSL/TLS certificate via Let's Encrypt, your host, or your CDN and verify port 443 responds cleanly.",
  },
  {
    title: "Missing HSTS or Content-Security-Policy (CSP)",
    severity: "Medium",
    impact: "-8 pts each",
    badgeClass: "bg-amber-50 text-amber-700 border-amber-200",
    summary:
      "HTTPS responses omit Strict-Transport-Security or Content-Security-Policy headers.",
    remediation:
      "Add Strict-Transport-Security: max-age=31536000; includeSubDomains and roll out a CSP starting in Report-Only mode.",
  },
  {
    title: "Missing SPF or DMARC Record",
    severity: "Medium",
    impact: "-7 / -8 pts",
    badgeClass: "bg-amber-50 text-amber-700 border-amber-200",
    summary:
      "No v=spf1 TXT record at the root domain or no v=DMARC1 record at _dmarc.yourdomain.com.",
    remediation:
      "Add an SPF TXT record for your mail provider and publish a DMARC record starting with p=none and an aggregate rua address.",
  },
  {
    title: "Cookies Missing Secure, HttpOnly, or SameSite",
    severity: "Medium",
    impact: "Up to -10 pts",
    badgeClass: "bg-amber-50 text-amber-700 border-amber-200",
    summary:
      "One or more Set-Cookie headers omit Secure (-5), HttpOnly (-3), or SameSite (-2) attributes.",
    remediation:
      "Enable Secure, HttpOnly, and SameSite=Lax (or Strict) in your web framework or reverse proxy cookie configuration.",
  },
  {
    title: "Server Version Disclosed / Missing X-Frame-Options",
    severity: "Low",
    impact: "-3 / -4 pts",
    badgeClass: "bg-slate-100 text-slate-700 border-slate-200",
    summary:
      "Headers expose exact software versions (e.g. Server or X-Powered-By) or omit clickjacking protection.",
    remediation:
      "Hide version banners (server_tokens off in Nginx) and send X-Frame-Options: SAMEORIGIN alongside nosniff.",
  },
];

const FAQS: WebsiteSecurityFaqItem[] = [
  {
    question: "What does the SiteSecura Website Security Checker inspect?",
    answer:
      "It runs passive, non-intrusive checks against your public domain: HTTP-to-HTTPS redirection, HTTPS availability, SSL/TLS certificate validity and expiry, HTTP security headers (HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy), Set-Cookie security attributes, DNS records (A, AAAA, NS, MX, TXT, SPF, DMARC, DNSSEC), server version disclosure, and passive technology detection.",
  },
  {
    question: "How is the 0–100 security score calculated?",
    answer:
      "Your scan starts from a baseline of 100 points and subtracts deterministic deductions for each detected issue based on severity and impact (for example, -25 for missing HTTPS, -30 for an expired certificate, -8 for missing HSTS or CSP, -7/-8 for missing SPF/DMARC, and up to -10 for insecure cookies). Scores are clamped between 0 and 100 and mapped to Excellent (90–100), Good (75–89), Medium Risk (60–74), High Risk (40–59), or Critical Risk (0–39).",
  },
  {
    question: "Does a 100/100 score mean my website cannot be hacked?",
    answer:
      "No. A high score indicates strong public perimeter hygiene across transport encryption, browser security headers, cookies, and domain email authentication. It does not guarantee immunity against application logic bugs, SQL injection, weak admin passwords, vulnerable plugins, or zero-day flaws.",
  },
  {
    question: "Will scanning my website slow it down or trigger downtime?",
    answer:
      "No. SiteSecura performs lightweight, passive read-only requests similar to a standard browser visit plus a TLS handshake and DNS lookups. It does not run brute-force attacks, load testing, or intrusive exploit payloads.",
  },
  {
    question: "Why does DKIM show as Unknown or cookies show as Not Applicable?",
    answer:
      "DKIM records live at provider-specific DNS selectors (such as google._domainkey), which passive scanners cannot reliably guess without false positives, so DKIM is reported as an informational Unknown reminder with 0 point deduction. Similarly, if your homepage response does not set any cookies, cookie security is marked Not Applicable with 0 deduction.",
  },
  {
    question: "Can I scan localhost, staging IPs behind a VPN, or internal servers?",
    answer:
      "No. For safety and SSRF protection, SiteSecura blocks private RFC 1918 IP ranges, loopback addresses, link-local networks, and cloud metadata endpoints. The target must be a publicly resolvable domain name.",
  },
];

function getCheckIcon(iconName: DetailedCheckSpec["iconName"]) {
  switch (iconName) {
    case "https":
      return Shield;
    case "ssl":
      return Lock;
    case "headers":
      return FileCode;
    case "cookies":
      return Cookie;
    case "dns":
      return Mail;
    case "tech":
      return Cpu;
  }
}

export default function WebsiteSecurityCheckerPage() {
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
        name: "Website Security Checker",
        item: `${siteUrl}/tools/website-security-checker`,
      },
    ],
  };

  const softwareSchema = {
    "@context": "https://schema.org",
    "@type": "WebApplication",
    name: "SiteSecura Website Security Checker",
    url: `${siteUrl}/tools/website-security-checker`,
    applicationCategory: "SecurityApplication",
    operatingSystem: "All",
    browserRequirements: "Requires JavaScript. Requires HTML5.",
    description:
      "Passive website security checker inspecting HTTPS, SSL/TLS certificates, HTTP security headers, cookie flags, SPF/DMARC DNS records, and server disclosure.",
    featureList: [
      "HTTPS Availability & HTTP-to-HTTPS Redirect Verification",
      "SSL/TLS Certificate Validity, SAN Match & Expiry Inspection",
      "HTTP Security Headers Check (HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy)",
      "Cookie Security Attributes Check (Secure, HttpOnly, SameSite)",
      "DNS & Email Authentication Check (SPF, DMARC, DNSSEC, MX/A/AAAA/NS)",
      "Server Version Disclosure & Passive Technology Detection",
      "Deterministic 0-100 Security Score & Practical Recommendations",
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

  const faqSchema = buildFaqPageJsonLd(FAQS);

  const relatedTools = [
    {
      name: "SSL Certificate Checker",
      href: "/tools/ssl-checker",
      badge: "SSL / TLS",
      description: "Inspect certificate expiry countdown, issuer CA, SAN hostnames, and TLS support.",
      icon: Lock,
    },
    {
      name: "Security Headers Checker",
      href: "/tools/security-headers-checker",
      badge: "HTTP Headers",
      description: "Review HSTS, Content-Security-Policy, X-Frame-Options, and Referrer-Policy.",
      icon: FileCode,
    },
    {
      name: "HTTP Status Checker",
      href: "/tools/http-status-checker",
      badge: "Redirects",
      description: "Check HTTP status codes, trace redirect chains hop-by-hop, and spot HTTPS downgrades.",
      icon: Layers,
    },
    {
      name: "Email Security Checker",
      href: "/tools/email-security-checker",
      badge: "SPF & DMARC",
      description: "Audit SPF and DMARC DNS records to protect your domain against email spoofing.",
      icon: Mail,
    },
    {
      name: "DNS Checker",
      href: "/tools/dns-checker",
      badge: "DNS Lookup",
      description: "Query live A, AAAA, CNAME, MX, NS, TXT, SOA, and CAA records with TTLs.",
      icon: Globe,
    },
    {
      name: "All Security Tools",
      href: "/tools",
      badge: "Toolkit Hub",
      description: "Browse all nine free SiteSecura website diagnostic utilities in one place.",
      icon: Wrench,
    },
  ];

  const relatedGuides = [
    {
      title: "How to Check Your Website Security",
      href: "/blog/how-to-check-your-website-security",
      category: "Security Guide",
    },
    {
      title: "HTTPS vs SSL vs TLS: What's the Difference?",
      href: "/blog/https-vs-ssl-vs-tls-difference",
      category: "SSL & TLS",
    },
    {
      title: "What Are Security Headers and Why Do They Matter?",
      href: "/blog/what-are-security-headers-and-why-they-matter",
      category: "HTTP Headers",
    },
    {
      title: "What Is DMARC? A Practical Guide to Email Security",
      href: "/blog/what-is-dmarc-guide-to-email-security",
      category: "Email Security",
    },
    {
      title: "Understanding SiteSecura Security Scores & Severity Grades",
      href: "/docs/getting-started/understanding-security-scores",
      category: "Technical Docs",
    },
    {
      title: "SSL/TLS Certificate Validity & Expiration Guide",
      href: "/docs/security-checks/ssl-tls-certificates",
      category: "Technical Docs",
    },
  ];

  return (
    <div className="flex flex-col min-h-screen bg-[#F7F9FC] text-slate-900 selection:bg-sky-500 selection:text-white">
      <JsonLd data={breadcrumbSchema} />
      <JsonLd data={softwareSchema} />
      <JsonLd data={faqSchema} />

      <Navbar />

      <main className="flex-1">
        {/* 1. Breadcrumb Navigation */}
        <div className="border-b border-slate-200/80 bg-white">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-3.5">
            <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs text-slate-500">
              <Link href="/" className="hover:text-slate-900 transition-colors">
                Home
              </Link>
              <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
              <Link href="/tools" className="hover:text-slate-900 transition-colors">
                Tools
              </Link>
              <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
              <span className="font-semibold text-slate-800 truncate" aria-current="page">
                Website Security Checker
              </span>
            </nav>
          </div>
        </div>

        {/* 2-4. Hero: H1, Intro & Existing Checker Interface */}
        <section
          id="checker-top"
          className="relative overflow-hidden pt-10 pb-14 sm:pt-14 sm:pb-18 border-b border-slate-200/80 bg-gradient-to-b from-white via-white to-[#F7F9FC]"
        >
          <div className="absolute inset-0 bg-[radial-gradient(#087fe8_1px,transparent_1px)] [background-size:24px_24px] opacity-[0.03] pointer-events-none" />

          <div className="relative max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200/80 shadow-xs">
              <Sparkles className="w-3.5 h-3.5 text-sky-600" />
              <span>PASSIVE PERIMETER SECURITY CHECKER</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-black text-slate-950 tracking-tight leading-[1.15]">
              Website Security Checker
            </h1>

            <p className="max-w-2xl mx-auto text-base sm:text-lg text-slate-600 leading-relaxed">
              Scan your public website in under 60 seconds without installing agents or modifying your server. SiteSecura inspects HTTPS redirects, SSL/TLS certificates, security headers, cookies, and SPF/DMARC DNS records, then gives you a clear 0–100 score and practical fixes.
            </p>

            <div className="pt-2">
              <ToolScannerLauncher
                toolName="Website Security Checker"
                buttonLabel="Run Free Security Scan"
                placeholder="example.com"
                helperText="Safe, passive perimeter check. No sign-up required."
                autoFocus
                quickExamples={["example.com", "github.com", "wikipedia.org"]}
              />
            </div>

            <div className="pt-2 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-xs text-slate-500">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                HTTPS &amp; TLS certificate checks
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                5 defensive HTTP headers + cookies
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                SPF, DMARC &amp; DNSSEC lookup
              </span>
            </div>
          </div>
        </section>

        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-12 sm:py-16 space-y-16">
          {/* 5. What the Checker Checks */}
          <section aria-labelledby="what-checked-heading" className="space-y-8">
            <div className="max-w-3xl space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" />
                <span>Verified Scanner Modules</span>
              </div>
              <h2 id="what-checked-heading" className="text-2xl sm:text-3xl font-extrabold text-slate-950 tracking-tight">
                What the Website Security Checker Evaluates
              </h2>
              <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                Every scan runs six passive inspection modules against your public domain. Below is exactly what each check tests, why it matters for your business, and how to interpret pass or warning results.
              </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {CHECK_SPECS.map((spec) => {
                const Icon = getCheckIcon(spec.iconName);
                return (
                  <article
                    key={spec.id}
                    className="bg-white rounded-3xl p-6 sm:p-7 border border-slate-200/90 shadow-xs space-y-4 flex flex-col justify-between"
                  >
                    <div className="space-y-4">
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-center gap-3">
                          <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 border border-sky-100 flex items-center justify-center shrink-0">
                            <Icon className="w-5 h-5" />
                          </div>
                          <div>
                            <h3 className="text-base sm:text-lg font-bold text-slate-900">
                              {spec.title}
                            </h3>
                            <span className="text-[11px] font-semibold text-slate-500">
                              {spec.categoryWeight}
                            </span>
                          </div>
                        </div>
                      </div>

                      <div className="space-y-2.5 text-xs sm:text-sm text-slate-600 leading-relaxed">
                        <p>
                          <strong className="text-slate-900">What it means: </strong>
                          {spec.whatItMeans}
                        </p>
                        <p>
                          <strong className="text-slate-900">Why website owners should care: </strong>
                          {spec.whyCare}
                        </p>
                      </div>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
                        <div className="p-3.5 rounded-2xl bg-emerald-50/60 border border-emerald-200/70 space-y-1">
                          <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-800 block">
                            Successful Result
                          </span>
                          <p className="text-xs text-emerald-950/90 leading-relaxed">
                            {spec.successResult}
                          </p>
                        </div>
                        <div className="p-3.5 rounded-2xl bg-amber-50/60 border border-amber-200/70 space-y-1">
                          <span className="text-[11px] font-bold uppercase tracking-wider text-amber-800 block">
                            Failed / Warning Result
                          </span>
                          <p className="text-xs text-amber-950/90 leading-relaxed">
                            {spec.failedResult}
                          </p>
                        </div>
                      </div>

                      <div className="p-3.5 rounded-2xl bg-slate-50 border border-slate-200/70 text-xs text-slate-700 leading-relaxed">
                        <strong className="text-slate-900">Practical next steps: </strong>
                        {spec.nextSteps}
                      </div>
                    </div>

                    {spec.relatedToolHref && spec.relatedToolLabel && (
                      <div className="pt-2 border-t border-slate-100">
                        <Link
                          href={spec.relatedToolHref}
                          className="inline-flex items-center gap-1.5 text-xs font-bold text-sky-600 hover:text-sky-700 transition-colors"
                        >
                          <span>{spec.relatedToolLabel}</span>
                          <ArrowRight className="w-3.5 h-3.5" />
                        </Link>
                      </div>
                    )}
                  </article>
                );
              })}
            </div>
          </section>

          {/* 6. How the Security Check Works */}
          <section aria-labelledby="how-it-works-heading" className="space-y-8">
            <div className="max-w-3xl space-y-2">
              <h2 id="how-it-works-heading" className="text-2xl sm:text-3xl font-extrabold text-slate-950 tracking-tight">
                How the Website Security Check Works
              </h2>
              <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                SiteSecura runs a deterministic, read-only pipeline with strict Server-Side Request Forgery (SSRF) protections and bounded timeouts.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {[
                {
                  step: 1,
                  title: "Target & SSRF Validation",
                  desc: "Your domain is normalized and resolved through our safe DNS resolver, blocking private RFC 1918 networks, loopback addresses, and cloud metadata endpoints.",
                },
                {
                  step: 2,
                  title: "HTTP, TLS & DNS Checks",
                  desc: "Our worker tests HTTP port 80 redirection, connects to port 443 for TLS certificate verification using the pinned public IP, and queries A, AAAA, MX, NS, TXT, and DNSKEY records.",
                },
                {
                  step: 3,
                  title: "Headers, Cookies & Stack",
                  desc: "We inspect five core HTTP security headers, parse Set-Cookie flags individually, check for numeric Server or X-Powered-By leaks, and detect public web technologies.",
                },
                {
                  step: 4,
                  title: "Score & Actionable Report",
                  desc: "Findings are scored deterministically from 0 to 100 and presented with plain-English explanations, severity labels, and fix recommendations.",
                },
              ].map((item) => (
                <div
                  key={item.step}
                  className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-3"
                >
                  <div className="w-8 h-8 rounded-xl bg-sky-600 text-white font-bold text-sm flex items-center justify-center">
                    {item.step}
                  </div>
                  <h3 className="text-base font-bold text-slate-900">{item.title}</h3>
                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">{item.desc}</p>
                </div>
              ))}
            </div>

            <div className="bg-amber-50/70 rounded-3xl p-6 sm:p-8 border border-amber-200/80 space-y-3">
              <div className="flex items-center gap-2 text-amber-900">
                <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" />
                <h3 className="text-base sm:text-lg font-bold">
                  Scope &amp; Boundaries of Passive Perimeter Scanning
                </h3>
              </div>
              <p className="text-xs sm:text-sm text-amber-950/90 leading-relaxed">
                Because SiteSecura inspects only publicly observable responses and DNS records without running exploit payloads or logging into your site, it cannot detect SQL injection, broken access control inside authenticated portals, vulnerable third-party dependencies inside private repositories, or internal network misconfigurations.
              </p>
            </div>
          </section>

          {/* 7. Understanding the Security Score */}
          <section aria-labelledby="score-heading" className="space-y-8">
            <div className="max-w-3xl space-y-2">
              <h2 id="score-heading" className="text-2xl sm:text-3xl font-extrabold text-slate-950 tracking-tight">
                Understanding the 0–100 Security Score
              </h2>
              <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                Every SiteSecura scan starts from a baseline of <strong>100 points</strong> and subtracts deterministic deductions for failed or warning checks (clamped between 0 and 100). Informational checks and Not Applicable items (such as cookies on a static site or DKIM selector notices) subtract 0 points.
              </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Category Breakdown Weights */}
              <div className="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200/90 shadow-xs space-y-5">
                <div>
                  <h3 className="text-lg font-bold text-slate-900">
                    Score Category Weights (100 Points Total)
                  </h3>
                  <p className="text-xs sm:text-sm text-slate-600 mt-1">
                    Each finding maps to one of five weighted security categories so you can quickly see where deductions occurred.
                  </p>
                </div>
                <div className="space-y-3">
                  {SCORE_CATEGORIES.map((cat) => (
                    <div
                      key={cat.key}
                      className="p-3.5 rounded-2xl bg-slate-50 border border-slate-200/70 space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-sm text-slate-900">{cat.name}</span>
                        <span className="text-xs font-bold px-2.5 py-0.5 rounded-full bg-sky-50 text-sky-700 border border-sky-200">
                          Max {cat.weight} pts
                        </span>
                      </div>
                      <p className="text-xs text-slate-600 leading-relaxed">{cat.covers}</p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Risk Levels & Result Statuses */}
              <div className="bg-white rounded-3xl p-6 sm:p-8 border border-slate-200/90 shadow-xs space-y-5">
                <div>
                  <h3 className="text-lg font-bold text-slate-900">
                    Risk Levels &amp; Finding Statuses
                  </h3>
                  <p className="text-xs sm:text-sm text-slate-600 mt-1">
                    Your overall score maps to one of five risk classifications based on the SiteSecura scoring engine.
                  </p>
                </div>
                <div className="space-y-2.5">
                  {RISK_LEVELS.map((tier) => (
                    <div
                      key={tier.label}
                      className="flex flex-col sm:flex-row sm:items-center gap-2 sm:gap-4 p-3 rounded-2xl border border-slate-100 bg-slate-50/60"
                    >
                      <div className="flex items-center gap-2 shrink-0 sm:w-44">
                        <span className="font-mono text-xs font-bold text-slate-700">
                          {tier.range}
                        </span>
                        <span
                          className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full border ${tier.badgeClass}`}
                        >
                          {tier.label}
                        </span>
                      </div>
                      <p className="text-xs text-slate-600 leading-relaxed">{tier.meaning}</p>
                    </div>
                  ))}
                </div>
                <div className="p-4 rounded-2xl bg-slate-900 text-slate-100 text-xs leading-relaxed flex items-start gap-2.5">
                  <Info className="w-4 h-4 text-sky-400 shrink-0 mt-0.5" />
                  <span>
                    <strong>Important:</strong> A 90–100 score confirms strong public perimeter configuration, not absolute immunity from cyberattacks. Always combine perimeter checks with regular software updates, strong authentication, and secure coding practices.
                  </span>
                </div>
              </div>
            </div>
          </section>

          {/* 8. Example Security Findings */}
          <section aria-labelledby="examples-heading" className="space-y-6">
            <div className="max-w-3xl space-y-2">
              <h2 id="examples-heading" className="text-2xl sm:text-3xl font-extrabold text-slate-950 tracking-tight">
                Example Security Findings &amp; Point Impacts
              </h2>
              <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                Here are common findings SiteSecura surfaces for small business and SaaS websites, along with their exact score impact and recommended fixes.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              {EXAMPLE_FINDINGS.map((finding) => (
                <div
                  key={finding.title}
                  className="bg-white rounded-2xl p-5 sm:p-6 border border-slate-200/90 shadow-xs space-y-3 flex flex-col justify-between"
                >
                  <div className="space-y-2.5">
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full border ${finding.badgeClass}`}
                      >
                        {finding.severity}
                      </span>
                      <span className="font-mono text-xs font-bold text-slate-600">
                        {finding.impact}
                      </span>
                    </div>
                    <h3 className="text-base font-bold text-slate-900">{finding.title}</h3>
                    <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                      {finding.summary}
                    </p>
                  </div>
                  <div className="pt-3 border-t border-slate-100 text-xs text-slate-700 leading-relaxed">
                    <strong className="text-slate-900">Fix: </strong>
                    {finding.remediation}
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* 9. How to Improve Website Security */}
          <section
            aria-labelledby="improve-heading"
            className="bg-white rounded-3xl p-6 sm:p-8 lg:p-10 border border-slate-200/90 shadow-xs space-y-6"
          >
            <div className="max-w-3xl space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200">
                <FileCode className="w-3.5 h-3.5 text-sky-600" />
                <span>Prioritized Hardening Checklist</span>
              </div>
              <h2 id="improve-heading" className="text-2xl sm:text-3xl font-extrabold text-slate-950 tracking-tight">
                How to Improve Your Website Security
              </h2>
              <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                If your scan highlights gaps, tackle high-impact transport and authentication issues first before tuning secondary browser policies.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-2">
                <h3 className="font-bold text-slate-900 text-base">
                  1. Enforce HTTPS and Automate Certificate Renewal
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Redirect all plain HTTP requests (port 80) to HTTPS (port 443) with a permanent 301/308 redirect, and enable automated TLS certificate renewal through Let&apos;s Encrypt or your hosting/CDN provider.
                </p>
              </div>

              <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-2">
                <h3 className="font-bold text-slate-900 text-base">
                  2. Enable HSTS &amp; Core Security Headers
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Configure <code className="text-sky-700 bg-sky-50 px-1 py-0.5 rounded font-mono text-[11px]">Strict-Transport-Security: max-age=31536000; includeSubDomains</code>, <code className="text-sky-700 bg-sky-50 px-1 py-0.5 rounded font-mono text-[11px]">X-Frame-Options: SAMEORIGIN</code>, <code className="text-sky-700 bg-sky-50 px-1 py-0.5 rounded font-mono text-[11px]">X-Content-Type-Options: nosniff</code>, and a tailored <code className="text-sky-700 bg-sky-50 px-1 py-0.5 rounded font-mono text-[11px]">Content-Security-Policy</code>.
                </p>
              </div>

              <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-2">
                <h3 className="font-bold text-slate-900 text-base">
                  3. Publish SPF &amp; DMARC Records in DNS
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Authorize your legitimate mail senders with a <code className="text-sky-700 bg-sky-50 px-1 py-0.5 rounded font-mono text-[11px]">v=spf1</code> TXT record and add a <code className="text-sky-700 bg-sky-50 px-1 py-0.5 rounded font-mono text-[11px]">_dmarc</code> record (<code className="text-sky-700 bg-sky-50 px-1 py-0.5 rounded font-mono text-[11px]">v=DMARC1; p=quarantine</code>) to defend your brand against phishing spoofing.
                </p>
              </div>

              <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-2">
                <h3 className="font-bold text-slate-900 text-base">
                  4. Harden Cookies &amp; Reduce Server Banner Exposure
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Attach <code className="text-sky-700 bg-sky-50 px-1 py-0.5 rounded font-mono text-[11px]">Secure</code>, <code className="text-sky-700 bg-sky-50 px-1 py-0.5 rounded font-mono text-[11px]">HttpOnly</code>, and <code className="text-sky-700 bg-sky-50 px-1 py-0.5 rounded font-mono text-[11px]">SameSite=Lax</code> to session cookies, and disable verbose <code className="text-sky-700 bg-sky-50 px-1 py-0.5 rounded font-mono text-[11px]">Server</code> versions or <code className="text-sky-700 bg-sky-50 px-1 py-0.5 rounded font-mono text-[11px]">X-Powered-By</code> headers.
                </p>
              </div>
            </div>
          </section>

          {/* 10. Why Ongoing Monitoring Matters */}
          <section
            aria-labelledby="monitoring-heading"
            className="bg-gradient-to-br from-sky-50 via-white to-slate-50 rounded-3xl p-6 sm:p-8 lg:p-10 border border-sky-200/80 space-y-6"
          >
            <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-6">
              <div className="max-w-2xl space-y-3">
                <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-sky-100 text-sky-800 border border-sky-200">
                  <Activity className="w-3.5 h-3.5 text-sky-600" />
                  <span>Continuous Security Posture</span>
                </div>
                <h2 id="monitoring-heading" className="text-2xl sm:text-3xl font-extrabold text-slate-950 tracking-tight">
                  Why Ongoing Website Monitoring Matters
                </h2>
                <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                  A single passing scan today does not stay accurate forever. CDN rule edits, server migrations, plugin updates, and DNS changes frequently introduce configuration drift—or an SSL renewal job silently fails weeks later.
                </p>
              </div>
              <div className="flex flex-wrap gap-3 shrink-0">
                <Link
                  href="/features/automated-monitoring"
                  className="inline-flex items-center gap-2 px-5 py-3 rounded-xl font-bold text-sm text-white bg-sky-600 hover:bg-sky-500 shadow-sm transition-colors"
                >
                  <span>Explore Automated Monitoring</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
                <Link
                  href="/pricing"
                  className="inline-flex items-center gap-2 px-5 py-3 rounded-xl font-semibold text-sm text-slate-700 bg-white hover:bg-slate-50 border border-slate-200 transition-colors"
                >
                  <span>Compare Plans</span>
                </Link>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-white rounded-2xl p-5 border border-slate-200/80 space-y-2">
                <Clock className="w-5 h-5 text-sky-600" />
                <h3 className="text-sm font-bold text-slate-900">Catch Certificate Expiry Early</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Automated checks surface certificates approaching expiration before visitors see browser outage warnings.
                </p>
              </div>
              <div className="bg-white rounded-2xl p-5 border border-slate-200/80 space-y-2">
                <Bell className="w-5 h-5 text-sky-600" />
                <h3 className="text-sm font-bold text-slate-900">Detect Header &amp; DNS Drift</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Spot accidental removals of HSTS, CSP, SPF, or DMARC records right after hosting or proxy deployments.
                </p>
              </div>
              <div className="bg-white rounded-2xl p-5 border border-slate-200/80 space-y-2">
                <ShieldCheck className="w-5 h-5 text-sky-600" />
                <h3 className="text-sm font-bold text-slate-900">Track Security Score Trends</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Review historical scan comparisons and platform features across one or many domains on{" "}
                  <Link href="/features" className="text-sky-600 font-semibold hover:underline">
                    SiteSecura Features
                  </Link>
                  .
                </p>
              </div>
            </div>
          </section>

          {/* 11. Frequently Asked Questions */}
          <section aria-labelledby="faq-heading" className="space-y-6">
            <div className="max-w-2xl space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200">
                <HelpCircle className="w-3.5 h-3.5 text-sky-600" />
                <span>Common Questions</span>
              </div>
              <h2 id="faq-heading" className="text-2xl sm:text-3xl font-extrabold text-slate-950 tracking-tight">
                Website Security Checker FAQs
              </h2>
            </div>

            <WebsiteSecurityFaqAccordion faqs={FAQS} />
          </section>

          {/* 12. Related Tools and Guides */}
          <section aria-labelledby="related-heading" className="space-y-10">
            <div className="space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h2 id="related-heading" className="text-2xl font-extrabold text-slate-950 tracking-tight">
                    Related Security Tools &amp; Guides
                  </h2>
                  <p className="text-sm text-slate-600 mt-1">
                    Drill deeper into individual SSL, header, DNS, or HTTP redirect checks with our standalone utilities.
                  </p>
                </div>
                <Link
                  href="/tools"
                  className="inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700"
                >
                  <span>View all tools</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
                {relatedTools.map((tool) => {
                  const ToolIcon = tool.icon;
                  return (
                    <Link
                      key={tool.href}
                      href={tool.href}
                      className="group bg-white rounded-2xl p-5 border border-slate-200/90 shadow-xs hover:border-sky-300 hover:shadow-md transition-all flex flex-col justify-between space-y-3"
                    >
                      <div className="space-y-2.5">
                        <div className="flex items-center justify-between">
                          <span className="text-[11px] font-bold text-sky-700 bg-sky-50 px-2.5 py-0.5 rounded-full border border-sky-200/80">
                            {tool.badge}
                          </span>
                          <ToolIcon className="w-4 h-4 text-slate-400 group-hover:text-sky-600 transition-colors" />
                        </div>
                        <h3 className="text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                          {tool.name}
                        </h3>
                        <p className="text-xs text-slate-600 leading-relaxed">{tool.description}</p>
                      </div>
                      <div className="pt-2 border-t border-slate-100 flex items-center gap-1 text-xs font-bold text-sky-600">
                        <span>Open tool</span>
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
                    Recommended Security Articles &amp; Technical Docs
                  </h3>
                  <p className="text-xs sm:text-sm text-slate-600 mt-0.5">
                    Practical guides for website owners, small businesses, and developers.
                  </p>
                </div>
                <div className="flex items-center gap-4 text-xs font-bold">
                  <Link href="/blog" className="text-sky-600 hover:text-sky-700">
                    Security Blog &rarr;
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
                    className="group bg-white rounded-2xl p-5 border border-slate-200/90 shadow-xs hover:border-sky-300 hover:shadow-md transition-all flex flex-col justify-between space-y-3"
                  >
                    <div className="space-y-2">
                      <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-600 bg-slate-100 px-2 py-0.5 rounded-md">
                        <BookOpen className="w-3 h-3 text-slate-500" />
                        {guide.category}
                      </span>
                      <h4 className="text-sm font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                        {guide.title}
                      </h4>
                    </div>
                    <span className="text-xs font-semibold text-sky-600 inline-flex items-center gap-1">
                      Read guide <ArrowRight className="w-3.5 h-3.5" />
                    </span>
                  </Link>
                ))}
              </div>
            </div>

            <div className="bg-white rounded-2xl p-5 sm:p-6 border border-slate-200/90 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="space-y-1">
                <h3 className="text-sm sm:text-base font-bold text-slate-900">
                  Built for Website Owners, Developers &amp; Agencies
                </h3>
                <p className="text-xs text-slate-600">
                  Explore tailored workflows for{" "}
                  <Link href="/solutions/small-businesses" className="text-sky-600 font-semibold hover:underline">
                    small businesses
                  </Link>
                  ,{" "}
                  <Link href="/solutions/developers" className="text-sky-600 font-semibold hover:underline">
                    developers
                  </Link>
                  , and{" "}
                  <Link href="/solutions/agencies" className="text-sky-600 font-semibold hover:underline">
                    digital agencies
                  </Link>
                  , or review key terms in our{" "}
                  <Link href="/glossary" className="text-sky-600 font-semibold hover:underline">
                    security glossary
                  </Link>
                  .
                </p>
              </div>
              <Link
                href="/pricing"
                className="shrink-0 inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white text-xs font-bold transition-colors"
              >
                <span>View Pricing Plans</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </section>

          {/* 13. Relevant Call to Action */}
          <section className="rounded-3xl bg-gradient-to-br from-slate-900 via-slate-950 to-slate-900 text-white p-8 sm:p-12 shadow-xl relative overflow-hidden">
            <div className="absolute top-0 right-0 -mt-10 -mr-10 w-64 h-64 bg-sky-500/10 rounded-full blur-3xl pointer-events-none" />
            <div className="relative z-10 max-w-2xl space-y-4">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-sky-950/80 text-sky-400 border border-sky-800/80">
                <Shield className="w-3.5 h-3.5 text-sky-400" />
                <span>Free Scan &amp; Continuous Monitoring</span>
              </div>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
                Check Your Website Security Score Today
              </h2>
              <p className="text-sm sm:text-base text-slate-300 leading-relaxed">
                Start with a free one-time security scan above, or set up automated recurring checks and email drift alerts across your domains with SiteSecura.
              </p>
              <div className="pt-2 flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
                <a
                  href="#checker-top"
                  className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm bg-sky-600 hover:bg-sky-500 text-white shadow-lg shadow-sky-600/30 transition-all"
                >
                  <span>Scan Your Website Now</span>
                  <ArrowRight className="w-4 h-4" />
                </a>
                <Link
                  href="/features"
                  className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-semibold text-sm bg-white/10 hover:bg-white/15 text-white transition-colors"
                >
                  <span>Explore Platform Features</span>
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
