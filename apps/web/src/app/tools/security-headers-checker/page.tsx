import React from "react";
import { Metadata } from "next";
import { ShieldCheck, Lock, Mail, FileCode } from "lucide-react";
import { getSiteUrl, buildFaqPageJsonLd } from "@/lib/seo";
import { JsonLd } from "@/components/JsonLd";
import {
  ToolLandingPageLayout,
  ToolCheckItem,
  SiblingToolItem,
  RelatedGuideItem,
  RelatedGlossaryItem,
  RelevantSolutionItem,
} from "@/components/tools/ToolLandingPageLayout";
import { ToolScannerLauncher } from "@/components/tools/ToolScannerLauncher";

export const metadata: Metadata = {
  title: {
    absolute: "HTTP Security Headers Checker & Scanner | SiteSecura",
  },
  description:
    "Audit HTTP security headers including HSTS, CSP, X-Frame-Options, and Referrer-Policy to harden browser defense against cross-site scripting and clickjacking.",
  alternates: {
    canonical: `${getSiteUrl()}/tools/security-headers-checker`,
  },
  openGraph: {
    title: "HTTP Security Headers Checker & Scanner | SiteSecura",
    description:
      "Audit HTTP security headers including HSTS, CSP, X-Frame-Options, and Referrer-Policy to harden browser defense against cross-site scripting and clickjacking.",
    url: `${getSiteUrl()}/tools/security-headers-checker`,
    siteName: "SiteSecura",
    locale: "en_US",
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "HTTP Security Headers Checker & Scanner | SiteSecura",
    description:
      "Analyze HSTS, Content-Security-Policy, X-Frame-Options, and defensive browser headers with SiteSecura.",
  },
};

export default function SecurityHeadersCheckerPage() {
  const siteUrl = getSiteUrl();

  const checks: ToolCheckItem[] = [
    {
      name: "Strict-Transport-Security (HSTS)",
      description:
        "Instructs modern browsers to communicate strictly over encrypted HTTPS connections, preventing SSL stripping and downgrade attacks.",
      impact: "HTTPS Enforcement",
    },
    {
      name: "Content-Security-Policy (CSP)",
      description:
        "Restricts the origin domains from which scripts, styles, images, and fonts can load, mitigating Cross-Site Scripting (XSS) and data injection.",
      impact: "XSS Defense",
    },
    {
      name: "X-Frame-Options",
      description:
        "Controls whether the website can be rendered inside an <iframe> or <frame>, blocking UI redress and clickjacking attacks.",
      impact: "Clickjacking Protection",
    },
    {
      name: "X-Content-Type-Options",
      description:
        "Prevents browsers from MIME-type sniffing executable scripts disguised as user-uploaded images or text files (nosniff).",
      impact: "MIME-Sniffing Defense",
    },
    {
      name: "Referrer-Policy",
      description:
        "Governs how much sensitive referrer path data (including query parameters and session tokens) is leaked to external sites when navigating.",
      impact: "Data Privacy",
    },
    {
      name: "Permissions-Policy",
      description:
        "Explicitly disables browser hardware access (e.g. camera, microphone, geolocation) that your web application does not need.",
      impact: "Feature Governance",
    },
  ];

  const limitations = [
    "Evaluates response headers returned on the initial homepage URL; individual internal routes or API endpoints with custom headers require per-URL verification.",
    "Passive header inspection cannot detect runtime DOM XSS flaws originating inside client-side JavaScript execution.",
    "Does not simulate user sessions or authenticate into protected member areas to inspect post-login headers.",
    "Cannot confirm whether CSP report-uri or report-to violation endpoints are actively collected and monitored.",
    "Reverse proxy caches (e.g. CDNs) may occasionally serve stale header configurations during ongoing deployment rollouts.",
  ];

  const steps = [
    {
      step: 1,
      title: "Provide Public URL",
      description:
        "Enter your website address (e.g. app.mycompany.com). No authentication tokens or source code integrations required.",
    },
    {
      step: 2,
      title: "Inspect Server Response",
      description:
        "SiteSecura sends standard HTTP GET and HEAD requests, parsing every response header returned by your web server or CDN.",
    },
    {
      step: 3,
      title: "Copy Remediation Snippets",
      description:
        "Review missing headers with exact syntax recommendations ready to paste into Nginx, Apache, or Cloudflare.",
    },
  ];

  const resultInterpretation = [
    {
      status: "pass",
      label: "Active (Green)",
      description:
        "The header is configured with secure recommended directives (such as max-age >= 1 year for HSTS).",
      badgeClass: "bg-emerald-50 text-emerald-700 border border-emerald-200",
    },
    {
      status: "warning",
      label: "Needs Tuning (Amber)",
      description:
        "The header is present but contains weak directives (such as short max-age, missing includeSubDomains, or permissive CSP).",
      badgeClass: "bg-amber-50 text-amber-700 border border-amber-200",
    },
    {
      status: "fail",
      label: "Missing (Red)",
      description:
        "An essential defensive browser header is entirely absent from production HTTPS responses.",
      badgeClass: "bg-red-50 text-red-700 border border-red-200",
    },
    {
      status: "info",
      label: "Information (Blue)",
      description:
        "Observed server banners (such as Apache, Nginx, or Cloudflare) and optional privacy directives.",
      badgeClass: "bg-sky-50 text-sky-700 border border-sky-200",
    },
  ];

  const faqs = [
    {
      question: "Why are HTTP security headers important?",
      answer:
        "HTTP security headers provide a standardized way for your server to instruct visitors' web browsers on how to treat site content. They restrict malicious script execution (CSP), enforce transport encryption (HSTS), and block clickjacking (X-Frame-Options) without requiring complex client-side programming.",
    },
    {
      question: "Can enabling Content-Security-Policy (CSP) break my website?",
      answer:
        "Yes, if configured improperly. Strict CSP policies block inline scripts or third-party tracking tags that are not explicitly allowlisted. We recommend starting with `Content-Security-Policy-Report-Only` during development to observe violations before enforcing the policy in production.",
    },
    {
      question: "What is HSTS preload readiness?",
      answer:
        "HSTS preload requires `max-age=31536000`, `includeSubDomains`, and the `preload` directive. Once submitted to Google's HSTS preload list, major browsers hardcode HTTPS for your domain before making the first request, completely eliminating cleartext downgrade risks.",
    },
    {
      question: "What is the difference between X-Frame-Options and CSP frame-ancestors?",
      answer:
        "`X-Frame-Options` is a legacy header supported by older browsers. Modern browsers prioritize the `frame-ancestors` directive within `Content-Security-Policy`. For maximum compatibility, most websites provide both.",
    },
    {
      question: "Does having all security headers mean my site is safe from XSS?",
      answer:
        "Security headers provide strong defense-in-depth, but they do not eliminate the root causes of vulnerabilities. Proper input sanitization, context-aware output encoding, and secure coding practices remain essential.",
    },
  ];

  const siblingTools: SiblingToolItem[] = [
    {
      name: "Website Security Scanner",
      slug: "website-security-checker",
      badge: "Full Scan",
      description:
        "Run an integrated evaluation covering HTTPS, certificates, security headers, and domain email authentication.",
      iconName: "scanner",
    },
    {
      name: "SSL/TLS Certificate Checker",
      slug: "ssl-checker",
      badge: "SSL / TLS",
      description:
        "Inspect certificate expiration dates, CA issuer chain, SAN domain matching, and supported TLS protocol versions.",
      iconName: "ssl",
    },
    {
      name: "SPF, DKIM & DMARC Checker",
      slug: "email-security-checker",
      badge: "Email Security",
      description:
        "Audit DNS email-authentication records to stop domain spoofing and phishing.",
      iconName: "email",
    },
    {
      name: "CSP Policy Analyzer",
      slug: "csp-policy-analyzer",
      badge: "CSP Validator",
      description:
        "Deep-dive analysis of your Content-Security-Policy directives against W3C Level 3 security standards.",
      iconName: "headers",
    },
    {
      name: "DNS Checker",
      slug: "dns-checker",
      badge: "DNS Utility",
      description:
        "Inspect domain DNS records (A, AAAA, MX, NS, TXT, CNAME, CAA) with real-time resolution and record explanations.",
      iconName: "dns",
    },
  ];

  const relatedGuides: RelatedGuideItem[] = [
    {
      title: "Defensive HTTP Security Headers Configuration Guide",
      slug: "/docs/security-checks/http-security-headers",
      category: "Technical Docs",
      readingTimeMinutes: 8,
    },
    {
      title: "Content Security Policy (CSP) Guide for Developers",
      slug: "content-security-policy-csp-guide-for-developers",
      category: "Web Security",
      readingTimeMinutes: 8,
    },
    {
      title: "Interactive Security Config Generator (Nginx, Apache, Caddy)",
      slug: "/docs/tools/security-config-generator",
      category: "Interactive Tool",
      readingTimeMinutes: 3,
    },
  ];

  const relevantSolutions: RelevantSolutionItem[] = [
    {
      title: "Developers & DevOps",
      href: "/solutions/developers",
      badge: "Production Hardening",
      description:
        "Inspect HTTP response headers across deployment environments and test CSP rules before promoting to production.",
    },
    {
      title: "SaaS & High-Growth Startups",
      href: "/solutions/saas-startups",
      badge: "Compliance & SOC 2",
      description:
        "Satisfy vendor security audits and SOC 2 requirements with proven defensive HTTP headers and automated monitoring.",
    },
    {
      title: "Digital Agencies",
      href: "/solutions/agencies",
      badge: "Client Web Hardening",
      description:
        "Deliver hardened client deployments across WordPress, Shopify, and Next.js with verified security headers.",
    },
  ];

  const relatedGlossaryTerms: RelatedGlossaryItem[] = [
    {
      term: "HSTS (HTTP Strict Transport Security)",
      slug: "hsts",
      definition:
        "A header instructing web browsers to interact with a website exclusively over secure HTTPS connections.",
    },
    {
      term: "Content Security Policy (CSP)",
      slug: "content-security-policy",
      definition:
        "A defensive HTTP header that restricts resources browsers are allowed to load, mitigating XSS attacks.",
    },
    {
      term: "X-Frame-Options",
      slug: "x-frame-options",
      definition:
        "A legacy response header controlling whether a website can be rendered inside an iframe, preventing clickjacking.",
    },
    {
      term: "X-Content-Type-Options",
      slug: "x-content-type-options",
      definition:
        "A security header preventing browsers from MIME-sniffing a response away from the declared content-type.",
    },
    {
      term: "Referrer-Policy",
      slug: "referrer-policy",
      definition:
        "A header governing how much referrer information (URL paths and parameters) is sent with requests.",
    },
    {
      term: "Clickjacking",
      slug: "clickjacking",
      definition:
        "A malicious UI redress technique where an attacker tricks a user into clicking an invisible embedded button or form.",
    },
  ];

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
        name: "Resources",
        item: `${siteUrl}/resources`,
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
      "Inspect supported HTTP security headers including HSTS, CSP, X-Frame-Options, and Referrer-Policy with SiteSecura.",
    featureList: [
      "Strict-Transport-Security (HSTS) max-age & Preload Readiness",
      "Content-Security-Policy (CSP) Directives & Fallback Evaluation",
      "X-Frame-Options Clickjacking Defense (DENY / SAMEORIGIN)",
      "X-Content-Type-Options MIME-Sniffing Defense (nosniff)",
      "Referrer-Policy Information Leakage Governance",
      "Permissions-Policy Browser Hardware Feature Restriction",
      "Server & X-Powered-By Version Leakage Audit",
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

  const faqSchema = buildFaqPageJsonLd(faqs);

  const remediationOverview = (
    <div className="space-y-4">
      <p>
        Configuring defensive HTTP response headers is one of the quickest and highest-ROI security enhancements you can make. Here are production-ready baseline snippets:
      </p>

      <div className="space-y-4 not-prose pt-2">
        <div className="bg-slate-900 rounded-2xl p-5 text-slate-100 font-mono text-xs overflow-x-auto border border-slate-800">
          <div className="text-slate-400 font-sans text-xs font-semibold mb-2 flex items-center justify-between">
            <span>Nginx Configuration (nginx.conf)</span>
            <span className="text-[10px] text-sky-400 bg-sky-950/80 px-2 py-0.5 rounded border border-sky-800">Recommended</span>
          </div>
          <pre className="text-slate-200 leading-relaxed">
{`# 1. Enforce HTTPS strictly for 1 year including subdomains
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;

# 2. Prevent clickjacking
add_header X-Frame-Options "SAMEORIGIN" always;

# 3. Disable MIME-sniffing
add_header X-Content-Type-Options "nosniff" always;

# 4. Restrict Referrer leakage
add_header Referrer-Policy "strict-origin-when-cross-origin" always;

# 5. Disable unused hardware features
add_header Permissions-Policy "geolocation=(), microphone=(), camera=()" always;`}
          </pre>
        </div>

        <div className="bg-slate-900 rounded-2xl p-5 text-slate-100 font-mono text-xs overflow-x-auto border border-slate-800">
          <div className="text-slate-400 font-sans text-xs font-semibold mb-2">
            <span>Apache (.htaccess or httpd.conf)</span>
          </div>
          <pre className="text-slate-200 leading-relaxed">
{`<IfModule mod_headers.c>
  Header always set Strict-Transport-Security "max-age=31536000; includeSubDomains"
  Header always set X-Frame-Options "SAMEORIGIN"
  Header always set X-Content-Type-Options "nosniff"
  Header always set Referrer-Policy "strict-origin-when-cross-origin"
</IfModule>`}
          </pre>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <JsonLd data={breadcrumbSchema} />
      <JsonLd data={softwareSchema} />
      <JsonLd data={faqSchema} />
      <ToolLandingPageLayout
        toolName="HTTP Security Headers Checker"
        eyebrow="BROWSER DEFENSE POLICY INSPECTOR"
        heading="HTTP Security Headers Checker"
        description="Inspect supported HTTP security headers including HSTS, Content-Security-Policy, and X-Frame-Options to harden your website against browser-side vulnerabilities."
        launcherSlot={
          <ToolScannerLauncher
            toolName="HTTP Security Headers Checker"
            buttonLabel="Analyze Security Headers"
            placeholder="example.com"
            helperText="Inspects HTTP response headers returned by your web server."
            autoFocus
          />
        }
        checksHeading="Inspected HTTP Response Headers"
        checksDescription="SiteSecura checks whether your server returns defensive response headers and evaluates their directive configurations."
        checks={checks}
        limitations={limitations}
        steps={steps}
        resultInterpretation={resultInterpretation}
        remediationOverview={remediationOverview}
        faqs={faqs}
        siblingTools={siblingTools}
        relatedGuides={relatedGuides}
        relatedGlossaryTerms={relatedGlossaryTerms}
        relevantSolutions={relevantSolutions}
      />
    </>
  );
}
