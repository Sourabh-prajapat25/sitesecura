import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  Code2,
  Terminal,
  Shield,
  Lock,
  Layers,
  FileCode2,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  ExternalLink,
  Cpu,
  Globe,
  Sliders,
  Check,
  Server,
  KeyRound,
  FileCheck,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { getSiteUrl, buildSocialMetadata } from "@/lib/seo";
import {
  SolutionBreadcrumb,
  SolutionHero,
  SolutionProblemSection,
  SolutionCapabilityGrid,
  SolutionWorkflow,
  SolutionAudienceSection,
  SolutionFaqAccordion,
  SolutionRelatedResources,
  SolutionFinalCta,
} from "@/components/solutions/SolutionSharedComponents";

export function generateMetadata(): Metadata {
  return buildSocialMetadata({
    title: "Website Security Solutions for Developers & DevOps | SiteSecura",
    description:
      "Audit HTTP security headers, TLS configurations, and DNS hygiene without agent installs. Get actionable remediation snippets for Nginx, Cloudflare, and Next.js.",
    path: "/solutions/developers",
    preset: "scanner",
    absoluteTitle: true,
  });
}

const DEVELOPER_PROBLEMS = [
  {
    title: "Security Headers Forgotten in Rapid Deployments",
    description:
      "Modern CD pipelines deploy code fast, but headers like Content-Security-Policy, HSTS, and Permissions-Policy are frequently forgotten or omitted during framework upgrades.",
    icon: AlertTriangle,
  },
  {
    title: "Certificate Expiration Outages",
    description:
      "Automated ACME / Let's Encrypt renewal webhooks occasionally fail due to reverse-proxy misconfigurations, causing sudden site outages and dreaded browser security warnings.",
    icon: Lock,
  },
  {
    title: "DNS & Email Authentication Gaps",
    description:
      "Missing or misconfigured SPF records, DKIM selectors, and DMARC enforcement policies leave domains open to spoofing, phishing, and spam folder penalization.",
    icon: Globe,
  },
  {
    title: "Server Information Disclosure",
    description:
      "Default framework headers like X-Powered-By: Express or Server: Apache/2.4 leak exact software versions to malicious reconnaissance scanners.",
    icon: Server,
  },
  {
    title: "Insecure Cookie Attributes",
    description:
      "Session and auth cookies deployed without Secure, HttpOnly, and SameSite directives expose web applications to cross-site scripting (XSS) and CSRF attacks.",
    icon: KeyRound,
  },
  {
    title: "Heavyweight Scanners Slowing Pipelines",
    description:
      "Traditional enterprise vulnerability scanners take hours to run, produce dozens of false positives, and often destabilize staging environments with aggressive payloads.",
    icon: Cpu,
  },
];

const DEVELOPER_CAPABILITIES = [
  {
    title: "HTTP Security Header Analysis",
    description:
      "Inspect CSP, HSTS, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, and Permissions-Policy with exact missing directive recommendations.",
    badge: "Headers",
    icon: FileCode2,
  },
  {
    title: "SSL/TLS & Cryptography Verification",
    description:
      "Evaluate TLS 1.2 and TLS 1.3 protocol negotiation, cipher suite security, SAN certificate coverage, and proactive expiration countdown warnings.",
    badge: "TLS / SSL",
    icon: Lock,
  },
  {
    title: "DNS & Email Security Hygiene",
    description:
      "Validate SPF syntax, verify DKIM selectors, check DMARC p=reject enforcement, examine CAA records, and verify MX routing.",
    badge: "DNS & DMARC",
    icon: Globe,
  },
  {
    title: "Cookie Directive Audits",
    description:
      "Inspect Set-Cookie headers for Secure flags, HttpOnly restrictions, and SameSite (Strict/Lax) configurations to eliminate credential leakage.",
    badge: "Cookies",
    icon: KeyRound,
  },
  {
    title: "Server Fingerprint Reduction",
    description:
      "Detect exposed technology stack headers (X-Powered-By, Server banners) and get one-line server configuration instructions to strip them.",
    badge: "Hardening",
    icon: Server,
  },
  {
    title: "Drop-in Remediation Snippets",
    description:
      "Copy tested server configuration snippets formatted specifically for Nginx, Apache, Caddy, Cloudflare Workers, and Next.js middleware.",
    badge: "Ready-to-Use",
    icon: Terminal,
  },
];

const DEVELOPER_STEPS = [
  {
    step: 1,
    title: "Scan Staging or Production",
    description:
      "Enter any publicly accessible domain or staging URL. SiteSecura performs an instant, non-intrusive perimeter audit without requiring software agents or SDK dependencies.",
  },
  {
    step: 2,
    title: "Inspect Header & TLS Scores",
    description:
      "Review deterministic scores across SSL/TLS, Security Headers, DNS, Cookies, and Information Disclosure with clear pass/fail status and severity ratings.",
  },
  {
    step: 3,
    title: "Copy Drop-In Server Configs",
    description:
      "Select your web server or edge framework (Nginx, Apache, Cloudflare, Next.js) and copy pre-built configuration directives directly into your deployment repository.",
  },
  {
    step: 4,
    title: "Verify Fixes with On-Demand Rescan",
    description:
      "Deploy your changes and immediately trigger a rescan to confirm headers and certificates are passing with an updated A+ score.",
  },
];

const DEVELOPER_AUDIENCES = [
  {
    title: "Full-Stack Developers",
    description: "Verify production security headers and cookie flags before code launches.",
    icon: Code2,
  },
  {
    title: "DevOps & SRE Engineers",
    description: "Automate perimeter audits to catch SSL renewals and reverse proxy misconfigurations.",
    icon: Cpu,
  },
  {
    title: "Platform & Infrastructure Leads",
    description: "Establish baseline security hygiene standards across all microservices and domains.",
    icon: Server,
  },
  {
    title: "Security Champions",
    description: "Provide developers with actionable remediation guidance instead of vague PDF reports.",
    icon: Shield,
  },
  {
    title: "Cloud & Edge Architects",
    description: "Verify edge routing, Cloudflare Workers header injection, and HTTPS redirection.",
    icon: Globe,
  },
  {
    title: "Technical Founders & CTOs",
    description: "Maintain a clean public security posture to pass enterprise vendor risk questionnaires.",
    icon: Layers,
  },
];

const DEVELOPER_FAQS = [
  {
    question: "How does SiteSecura inspect my application without an agent?",
    answer:
      "SiteSecura conducts non-intrusive external audits by issuing standard HTTP/HTTPS requests to your public endpoints. It analyzes response headers, TLS handshake parameters (protocols, cipher suites, certificate validity), DNS records (SPF, DKIM, DMARC, CAA), cookie attributes, and information disclosure banners. No code, agent, or dependency is installed on your server.",
  },
  {
    question: "Can I test pre-production, staging, or preview environments?",
    answer:
      "Yes, as long as the staging or preview URL is publicly resolvable over the internet. If your staging environment is protected by HTTP Basic Authentication, you can still test DNS and TLS parameters.",
  },
  {
    question: "What web servers and frameworks are supported for remediation snippets?",
    answer:
      "SiteSecura provides pre-formatted remediation configuration snippets for Nginx (nginx.conf), Apache (.htaccess / httpd.conf), Caddy (Caddyfile), Cloudflare (Transform Rules / Workers), and Next.js (next.config.js / middleware.ts).",
  },
  {
    question: "How does SiteSecura differ from SAST and DAST scanners?",
    answer:
      "Static Application Security Testing (SAST) analyzes source code repositories for syntax-level vulnerabilities, while Dynamic Application Security Testing (DAST) attempts invasive exploit payloads against running endpoints. SiteSecura focuses on external security posture and perimeter hygiene—testing TLS configuration, HTTP headers, DNS authentication, and cookie security. It is fast, safe, non-destructive, and complementary to code-level scanners.",
  },
  {
    question: "Does SiteSecura check Content-Security-Policy (CSP) directives?",
    answer:
      "Yes. SiteSecura performs in-depth analysis of your Content-Security-Policy headers, checking for missing script-src, object-src, and default-src directives, unsafe-inline or unsafe-eval flags, missing nonces, and report-uri / report-to endpoints. You can also test raw policies using our dedicated CSP Policy Analyzer tool.",
  },
  {
    question: "Is there an API available for automated programmatic scans?",
    answer:
      "SiteSecura provides documented REST API endpoints for initiating scans, polling results, and querying domain posture metrics. You can integrate SiteSecura into CI/CD deployment pipelines or Slack alerting workflows.",
  },
];

export default function DevelopersSolutionsPage() {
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
        name: "Solutions",
        item: `${siteUrl}/solutions/developers`,
      },
      {
        "@type": "ListItem",
        position: 3,
        name: "Developers & DevOps",
        item: `${siteUrl}/solutions/developers`,
      },
    ],
  };

  const faqSchema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: DEVELOPER_FAQS.map((faq) => ({
      "@type": "Question",
      name: faq.question,
      acceptedAnswer: {
        "@type": "Answer",
        text: faq.answer,
      },
    })),
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-between">
      <JsonLd data={breadcrumbSchema} />
      <JsonLd data={faqSchema} />
      <Navbar />

      <main className="flex-1">
        {/* Breadcrumb */}
        <SolutionBreadcrumb
          items={[
            { name: "Solutions", href: "/solutions/developers" },
            { name: "Developers & DevOps", href: "/solutions/developers" },
          ]}
        />

        {/* Hero Section */}
        <SolutionHero
          eyebrow="Solutions for Developers & DevOps"
          eyebrowIcon={Code2}
          heading="Automated External Security Audits for Modern Web Stacks"
          description="Audit HTTP security headers, TLS configurations, DNS authentication, and cookie directives without installing agents or slowing down deployment pipelines. Get exact configuration snippets for Nginx, Apache, Cloudflare, and Next.js."
          primaryCtaLabel="Run Free Developer Audit"
          primaryCtaHref="/"
          secondaryCtaLabel="Analyze CSP Headers"
          secondaryCtaHref="/tools/csp-policy-analyzer"
          trustPills={[
            "Zero npm packages to install",
            "Non-intrusive HTTP/TLS inspection",
            "Exact server configuration snippets",
            "Deterministic scoring methodology",
          ]}
        >
          {/* Visual Terminal / Security Inspection Snippet (DEMO / SAMPLE DATA) */}
          <div className="max-w-4xl mx-auto rounded-2xl bg-slate-950 border border-slate-800 shadow-2xl overflow-hidden text-left font-mono text-xs sm:text-sm">
            <div className="px-5 py-3 bg-slate-900 border-b border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="w-3 h-3 rounded-full bg-rose-500" />
                <div className="w-3 h-3 rounded-full bg-amber-500" />
                <div className="w-3 h-3 rounded-full bg-emerald-500" />
                <span className="text-slate-400 text-xs ml-2">terminal — sitesecura posture inspection</span>
              </div>
              <span className="text-[11px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
                SAMPLE AUDIT OUTPUT
              </span>
            </div>

            <div className="p-5 sm:p-6 space-y-4 text-slate-300">
              <div className="flex items-center gap-2 text-sky-400 font-semibold">
                <span className="text-slate-500">$</span>
                <span>curl -I https://api.production.example.com</span>
              </div>

              <div className="pl-4 space-y-1 text-slate-400 text-xs border-l-2 border-slate-800">
                <div>HTTP/2 200 OK</div>
                <div>server: cloudflare</div>
                <div>strict-transport-security: max-age=31536000; includeSubDomains; preload</div>
                <div className="text-amber-400 font-bold">content-security-policy: [MISSING] — Score deducted (-10 pts)</div>
                <div>x-content-type-options: nosniff</div>
                <div>x-frame-options: DENY</div>
                <div>referrer-policy: strict-origin-when-cross-origin</div>
                <div className="text-rose-400 font-bold">x-powered-by: Express — Token exposed</div>
              </div>

              <div className="pt-3 border-t border-slate-800 space-y-2">
                <div className="text-emerald-400 font-bold text-xs uppercase tracking-wider flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  SiteSecura Recommended Fix Snippet (nginx.conf):
                </div>
                <pre className="p-3 rounded-xl bg-slate-900 text-slate-200 text-xs overflow-x-auto border border-slate-800">
{`# Remove exposed framework token
more_clear_headers 'X-Powered-By';

# Enforce secure Content-Security-Policy
add_header Content-Security-Policy "default-src 'self'; script-src 'self'; object-src 'none'; frame-ancestors 'none';" always;`}
                </pre>
              </div>
            </div>
          </div>
        </SolutionHero>

        {/* Problem Section */}
        <SolutionProblemSection
          eyebrow="THE DEV CHALLENGE"
          heading="Where Modern Web Stacks Suffer Hidden Security Gaps"
          description="High-velocity development cycles often prioritize feature delivery over perimeter hygiene, leading to subtle configuration regressions."
          problems={DEVELOPER_PROBLEMS}
        />

        {/* Technical Security Checks Breakdown */}
        <SolutionCapabilityGrid
          eyebrow="TECHNICAL AUDIT CAPABILITIES"
          heading="Comprehensive External Checks for Technical Teams"
          description="Every check evaluates specific RFC standards, security headers, and cryptographic specifications with zero ambiguous scoring."
          capabilities={DEVELOPER_CAPABILITIES}
        />

        {/* Workflow */}
        <SolutionWorkflow
          eyebrow="THE DEVELOPER WORKFLOW"
          heading="Fast, Actionable Security Feedback in Four Steps"
          description="From running a scan to pasting tested configuration directives into your infrastructure repository."
          steps={DEVELOPER_STEPS}
        />

        {/* Defensive Distinction Notice */}
        <section className="py-12 bg-white border-b border-slate-200">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="p-6 rounded-2xl bg-slate-50 border border-slate-200/90 shadow-sm space-y-3">
              <div className="flex items-center gap-2 text-slate-900 font-bold text-base">
                <Shield className="w-5 h-5 text-sky-600" />
                <span>Non-Destructive Perimeter Auditing vs. Penetration Testing</span>
              </div>
              <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                SiteSecura is an <strong>external security posture and configuration auditor</strong>. It evaluates publicly visible headers, SSL/TLS certificates, DNS records, and server disclosures. It <strong>does not</strong> inject malicious payloads, brute-force credentials, execute SQL injection attacks, or perform destructive vulnerability exploits. This ensures it is 100% safe to run continuously against both staging and high-traffic production systems without risk of downtime.
              </p>
            </div>
          </div>
        </section>

        {/* Developer Free Tools Directory */}
        <section className="py-14 sm:py-20 bg-[#F7F9FC] border-b border-slate-200">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center max-w-2xl mx-auto space-y-3 mb-10">
              <span className="text-xs font-bold uppercase tracking-wider text-sky-700 bg-sky-100 px-3 py-1 rounded-full">
                Developer Toolkit
              </span>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
                Explore Free Developer Security Tools
              </h2>
              <p className="text-sm text-slate-600">
                Test isolated components of your web stack with our dedicated standalone diagnostic tools.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
              <Link
                href="/tools/csp-policy-analyzer"
                className="p-5 rounded-2xl bg-white border border-slate-200 hover:border-sky-400 shadow-sm hover:shadow-md transition-all group space-y-3"
              >
                <div className="w-10 h-10 rounded-xl bg-sky-100 text-sky-600 flex items-center justify-center group-hover:bg-sky-600 group-hover:text-white transition-colors">
                  <FileCode2 className="w-5 h-5" />
                </div>
                <h3 className="font-bold text-slate-900 group-hover:text-sky-600 transition-colors flex items-center justify-between">
                  <span>CSP Policy Analyzer</span>
                  <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-sky-600 group-hover:translate-x-1 transition-all" />
                </h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Parse and evaluate Content-Security-Policy directives for unsafe-inline, script injection risks, and missing fallbacks.
                </p>
              </Link>

              <Link
                href="/tools/ssl-checker"
                className="p-5 rounded-2xl bg-white border border-slate-200 hover:border-sky-400 shadow-sm hover:shadow-md transition-all group space-y-3"
              >
                <div className="w-10 h-10 rounded-xl bg-sky-100 text-sky-600 flex items-center justify-center group-hover:bg-sky-600 group-hover:text-white transition-colors">
                  <Lock className="w-5 h-5" />
                </div>
                <h3 className="font-bold text-slate-900 group-hover:text-sky-600 transition-colors flex items-center justify-between">
                  <span>SSL/TLS Checker</span>
                  <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-sky-600 group-hover:translate-x-1 transition-all" />
                </h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Verify certificate chains, SAN coverage, expiration dates, OCSP stapling, and supported TLS 1.2/1.3 cipher suites.
                </p>
              </Link>

              <Link
                href="/tools/dns-checker"
                className="p-5 rounded-2xl bg-white border border-slate-200 hover:border-sky-400 shadow-sm hover:shadow-md transition-all group space-y-3"
              >
                <div className="w-10 h-10 rounded-xl bg-sky-100 text-sky-600 flex items-center justify-center group-hover:bg-sky-600 group-hover:text-white transition-colors">
                  <Globe className="w-5 h-5" />
                </div>
                <h3 className="font-bold text-slate-900 group-hover:text-sky-600 transition-colors flex items-center justify-between">
                  <span>DNS & DMARC Checker</span>
                  <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-sky-600 group-hover:translate-x-1 transition-all" />
                </h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Inspect A, AAAA, MX, TXT, CAA records, and validate SPF syntax and DMARC enforcement policies.
                </p>
              </Link>
            </div>
          </div>
        </section>

        {/* Audience Section */}
        <SolutionAudienceSection
          eyebrow="ENGINEERING ROLES"
          heading="Engineered for Developers, DevOps & Platform Teams"
          description="Designed to fit into developer workflows without friction, bloated UI, or ambiguous vulnerability scores."
          audiences={DEVELOPER_AUDIENCES}
        />

        {/* Plan Recommendation Spotlight */}
        <section className="py-14 sm:py-20 bg-white border-b border-slate-200">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
            <span className="text-xs font-bold uppercase tracking-wider text-sky-700 bg-sky-100 px-3 py-1 rounded-full">
              Recommended Plan for Developers
            </span>
            <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
              The SiteSecura Pro Plan
            </h2>
            <p className="text-sm sm:text-base text-slate-600 max-w-2xl mx-auto leading-relaxed">
              Equip your development and DevOps team with continuous daily monitoring, deep scans up to 50 pages, and AI-assisted remediation.
            </p>

            <div className="p-8 rounded-2xl bg-gradient-to-b from-slate-900 to-slate-950 text-white shadow-xl text-left max-w-2xl mx-auto border border-slate-800 space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h3 className="text-2xl font-extrabold text-white">Pro Plan</h3>
                  <p className="text-xs text-slate-400 mt-1">For growing engineering teams and active developers</p>
                </div>
                <div className="text-right">
                  <div className="text-3xl font-black text-sky-400">$49<span className="text-sm font-normal text-slate-400"> /month</span></div>
                  <div className="text-[11px] text-slate-400">or ₹3,999 /mo • $490 billed annually</div>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-4 border-t border-slate-800 text-xs sm:text-sm text-slate-200">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Up to 10 Websites</strong> monitored</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>500 Scans</strong> per month</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Daily automated monitoring</strong></span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Deep Scan F1–F8</strong> (up to 50 pages)</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>AI Security Advisor</strong> fix plans</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>3 Team Member Seats</strong></span>
                </div>
              </div>

              <div className="pt-4 flex flex-col sm:flex-row items-center justify-between gap-4">
                <Link
                  href="/pricing"
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-bold text-sm text-white bg-sky-600 hover:bg-sky-500 shadow-md shadow-sky-600/30 transition-all"
                >
                  <span>Get Started with Pro</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
                <Link
                  href="/docs"
                  className="text-xs text-sky-400 hover:text-sky-300 font-semibold inline-flex items-center gap-1"
                >
                  Explore Developer Documentation <ExternalLink className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* FAQs */}
        <SolutionFaqAccordion
          eyebrow="DEVELOPER FREQUENTLY ASKED QUESTIONS"
          heading="Technical Answers for Engineering Teams"
          faqs={DEVELOPER_FAQS}
        />

        {/* Engineering Utilities, Features & Guides */}
        <SolutionRelatedResources
          heading="Developer Utilities, Remediation Features & Guides"
          description="Generate server header configs, trace HTTP redirect hops, validate RFC 9116 policies, and compare scans across releases."
          items={[
            {
              category: "Documentation",
              title: "Security Header Config Generator",
              description: "Copy-ready HSTS, CSP, X-Frame-Options, and Referrer-Policy blocks for Nginx, Apache, Caddy, and Cloudflare.",
              href: "/docs/tools/security-config-generator",
            },
            {
              category: "Tool",
              title: "HTTP Status & Redirect Checker",
              description: "Inspect multi-hop redirect chains, response codes, and TLS downgrades.",
              href: "/tools/http-status-checker",
            },
            {
              category: "Tool",
              title: "security.txt Validator (RFC 9116)",
              description: "Verify Contact, Expires, and OpenPGP disclosure fields cleanly.",
              href: "/tools/security-txt-validator",
            },
            {
              category: "Feature",
              title: "Compare Previous Scans",
              description: "Diff headers, scores, and TLS findings cleanly before and after deploys.",
              href: "/features/scan-comparison",
            },
            {
              category: "Guide",
              title: "Content Security Policy (CSP) Guide",
              description: "Practical script-src, nonce, and Report-Only patterns for production web apps.",
              href: "/blog/content-security-policy-csp-guide-for-developers",
            },
            {
              category: "Guide",
              title: "Fix HTTP Not Redirecting to HTTPS",
              description: "Prevent Cloudflare and reverse-proxy X-Forwarded-Proto redirect loops cleanly.",
              href: "/blog/how-to-fix-http-not-redirecting-to-https",
            },
          ]}
        />

        {/* Final CTA */}
        <SolutionFinalCta
          heading="Audit Your Application Posture in Seconds"
          description="Test your production or staging headers, certificates, and DNS settings right now with SiteSecura's free perimeter auditor."
          buttonLabel="Run Free Audit"
          buttonHref="/"
          secondaryLabel="View Developer Docs"
          secondaryHref="/docs"
        />
      </main>

      <Footer />
    </div>
  );
}
