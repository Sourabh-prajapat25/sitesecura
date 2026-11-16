import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  Shield,
  Lock,
  Globe,
  FileCode,
  Mail,
  Cpu,
  Search,
  FileCheck,
  Layers,
  ArrowRight,
  CheckCircle2,
  ExternalLink,
  ChevronRight,
  Sparkles,
  HelpCircle,
  Activity,
  Terminal,
  BookOpen,
  Briefcase,
  Code2,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { getSiteUrl } from "@/lib/seo";

export function generateMetadata(): Metadata {
  const siteUrl = getSiteUrl();
  const title = "Free Website Security Tools | SSL, DNS & Header Checkers | SiteSecura";
  const description =
    "Check your website's security configuration with practical tools for SSL/TLS, DNS, security headers, email authentication and more.";
  const canonical = `${siteUrl}/tools`;

  return {
    title: {
      absolute: title,
    },
    description,
    alternates: {
      canonical,
    },
    openGraph: {
      title,
      description,
      url: canonical,
      siteName: "SiteSecura",
      locale: "en_US",
      type: "website",
    },
    twitter: {
      card: "summary_large_image",
      title,
      description,
    },
  };
}

interface ToolDefinition {
  id: string;
  name: string;
  href: string;
  description: string;
  category: "Perimeter & SSL" | "DNS & Email" | "Headers & Policy";
  icon: React.ElementType;
  badge?: string;
  highlights: string[];
}

const TOOLS_CATALOG: ToolDefinition[] = [
  {
    id: "website-security-checker",
    name: "Website Security Checker",
    href: "/tools/website-security-checker",
    description: "Run an instant comprehensive audit across SSL/TLS encryption, defensive HTTP headers, DNS records, and email authentication.",
    category: "Perimeter & SSL",
    icon: Shield,
    badge: "Flagship Scanner",
    highlights: ["0–100 Security Score", "Letter Grade Rating", "Remediation Checklist"],
  },
  {
    id: "ssl-checker",
    name: "SSL Certificate Checker",
    href: "/tools/ssl-checker",
    description: "Verify TLS certificate chain validity, cryptographic strength, expiration countdown, SAN hostnames, and revocation status.",
    category: "Perimeter & SSL",
    icon: Lock,
    badge: "Essential",
    highlights: ["Days Until Expiration", "Issuer & Root CA", "TLS Protocol Support"],
  },
  {
    id: "http-status-checker",
    name: "HTTP Status & Redirect Checker",
    href: "/tools/http-status-checker",
    description: "Trace multi-hop redirect chains, uncover intermediate SSL downgrades, and verify permanent 301/308 HTTPS enforcement.",
    category: "Perimeter & SSL",
    icon: Layers,
    highlights: ["Redirect Chain Tracer", "Latency Per Hop", "Downgrade Detection"],
  },
  {
    id: "dns-checker",
    name: "DNS Record & Propagation Checker",
    href: "/tools/dns-checker",
    description: "Inspect public nameserver resolution for A, AAAA, MX, TXT, NS, SOA, and CAA security records across global resolvers.",
    category: "DNS & Email",
    icon: Globe,
    highlights: ["CAA Record Validation", "IPv6 AAAA Verification", "Nameserver Health"],
  },
  {
    id: "email-security-checker",
    name: "Email Security Checker (SPF & DMARC)",
    href: "/tools/email-security-checker",
    description: "Audit email authentication records to prevent domain spoofing, phishing abuse, and verify strict DMARC policy enforcement.",
    category: "DNS & Email",
    icon: Mail,
    badge: "Anti-Spoofing",
    highlights: ["SPF Syntax Validation", "DMARC Policy Check", "DKIM Alignment Advice"],
  },
  {
    id: "security-txt-validator",
    name: "security.txt Validator",
    href: "/tools/security-txt-validator",
    description: "Validate compliance with RFC 9116 responsible disclosure standards, verifying Contact, Encryption, and Expires fields.",
    category: "DNS & Email",
    icon: FileCheck,
    highlights: ["RFC 9116 Compliant", "Expiration Timestamp", "Canonical Location"],
  },
  {
    id: "security-headers-checker",
    name: "Security Headers Checker",
    href: "/tools/security-headers-checker",
    description: "Analyze mandatory defensive HTTP response headers including HSTS, X-Frame-Options, X-Content-Type-Options, and Referrer-Policy.",
    category: "Headers & Policy",
    icon: FileCode,
    badge: "OWASP Hardening",
    highlights: ["HSTS Preload Status", "Clickjacking Protection", "MIME Sniffing Block"],
  },
  {
    id: "csp-policy-analyzer",
    name: "CSP Policy Analyzer",
    href: "/tools/csp-policy-analyzer",
    description: "Deep-scan Content-Security-Policy rules against W3C Level 3 benchmarks to detect XSS loopholes, unsafe inline scripts, and wildcards.",
    category: "Headers & Policy",
    icon: Cpu,
    highlights: ["W3C L3 Evaluation", "XSS Risk Detection", "Directive Breakdown"],
  },
  {
    id: "robots-sitemap-checker",
    name: "Robots.txt & Sitemap Checker",
    href: "/tools/robots-sitemap-checker",
    description: "Evaluate crawler directive syntax, detect accidental indexing blocks on public assets, and locate authoritative XML sitemaps.",
    category: "Headers & Policy",
    icon: Search,
    highlights: ["RFC 9309 Syntax", "Sitemap Discovery", "Asset Access Verification"],
  },
];

const TOOLS_FAQS = [
  {
    question: "Are SiteSecura's individual security tools completely free to use?",
    answer: "Yes. All nine individual security testing utilities are 100% free with no registration required. You can test public domains on demand to check encryption, response headers, DNS records, and email authentication.",
  },
  {
    question: "Do these tests perform invasive or disruptive penetration testing?",
    answer: "No. SiteSecura's security tools perform purely passive, non-intrusive perimeter inspections. They inspect public HTTP headers, TLS handshakes, DNS queries, and publicly published policy files without exploiting or stressing your web server.",
  },
  {
    question: "What is the difference between the individual tools and the Website Security Checker?",
    answer: "Individual tools provide deep, isolated diagnostic analysis for a specific technology (e.g., verifying SSL expiration or analyzing CSP syntax). The Website Security Checker runs all modular checks simultaneously in parallel, computing an aggregate 0–100 numeric score and letter grade.",
  },
  {
    question: "How do I automate these checks to run continuously?",
    answer: "While individual tools are ideal for point-in-time checks, SiteSecura plans (Basic, Pro, and Agency) provide continuous automated monitoring. We automatically re-scan your domains on a recurring schedule and alert you immediately via email when configurations drift or certificates approach expiration.",
  },
];

export default function ToolsDirectoryPage() {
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
        name: "Security Tools",
        item: `${siteUrl}/tools`,
      },
    ],
  };

  const itemListSchema = {
    "@context": "https://schema.org",
    "@type": "ItemList",
    name: "SiteSecura Free Website Security Tools",
    description:
      "A directory of free, non-intrusive cybersecurity testing utilities for SSL/TLS, DNS records, security response headers, and email authentication.",
    url: `${siteUrl}/tools`,
    numberOfItems: TOOLS_CATALOG.length,
    itemListElement: TOOLS_CATALOG.map((tool, idx) => ({
      "@type": "ListItem",
      position: idx + 1,
      name: tool.name,
      description: tool.description,
      url: `${siteUrl}${tool.href}`,
    })),
  };

  return (
    <div className="min-h-screen bg-[#070D18] text-slate-100 flex flex-col selection:bg-sky-500 selection:text-white">
      <Navbar />

      <JsonLd data={breadcrumbSchema} />
      <JsonLd data={itemListSchema} />

      <main className="flex-1">
        {/* HERO SECTION */}
        <section className="relative overflow-hidden pt-12 pb-16 sm:pt-20 sm:pb-24 border-b border-slate-800/80 bg-gradient-to-b from-[#091322] via-[#070D18] to-[#070D18]">
          <div className="absolute inset-0 bg-[radial-gradient(#087fe8_1px,transparent_1px)] [background-size:24px_24px] opacity-10 pointer-events-none" />

          <div className="relative max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
            {/* Breadcrumb */}
            <nav aria-label="Breadcrumb" className="flex items-center justify-center gap-2 text-xs font-medium text-slate-400">
              <Link href="/" className="hover:text-slate-200 transition-colors">
                Home
              </Link>
              <ChevronRight className="w-3.5 h-3.5 text-slate-600" />
              <span className="text-sky-400 font-semibold" aria-current="page">
                Tools
              </span>
            </nav>

            {/* Eyebrow badge */}
            <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full text-xs font-semibold bg-sky-500/10 text-sky-300 border border-sky-500/20 shadow-xs">
              <Sparkles className="w-3.5 h-3.5 text-sky-400" />
              <span>DEFENSIVE WEB SECURITY TOOLKIT</span>
            </div>

            {/* Title & Description per requirement */}
            <h1 className="text-3xl sm:text-5xl lg:text-6xl font-black text-white tracking-tight leading-tight max-w-3xl mx-auto">
              Free Website Security Tools
            </h1>

            <p className="max-w-2xl mx-auto text-base sm:text-lg text-slate-300 leading-relaxed">
              Check your website&apos;s security configuration with practical tools for SSL/TLS, DNS, security headers, email authentication and more.
            </p>

            {/* Primary CTA */}
            <div className="pt-4 flex flex-col sm:flex-row items-center justify-center gap-4 max-w-md mx-auto">
              <Link
                href="/#scan-hero"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-7 py-3.5 rounded-xl font-bold text-sm text-white bg-sky-600 hover:bg-sky-500 shadow-lg shadow-sky-600/30 transition-all"
              >
                <Shield className="w-4 h-4" />
                <span>Run a Free Website Security Scan</span>
              </Link>

              <Link
                href="/pricing"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-semibold text-sm text-slate-300 bg-slate-900/80 hover:bg-slate-800 border border-slate-700/80 transition-all"
              >
                <span>Automated Monitoring</span>
                <ArrowRight className="w-4 h-4 text-slate-400" />
              </Link>
            </div>
          </div>
        </section>

        {/* TOOLS DIRECTORY CATALOG */}
        <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-20 space-y-16">
          <div className="space-y-3 text-center max-w-3xl mx-auto">
            <h2 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
              Modular Security Checkers &amp; Analyzers
            </h2>
            <p className="text-sm sm:text-base text-slate-400 leading-relaxed">
              Choose an isolated diagnostic tool below to inspect specific encryption, DNS, or browser policy mechanisms, or run our full-perimeter audit.
            </p>
          </div>

          {/* Grid of 9 Tools */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {TOOLS_CATALOG.map((tool) => {
              const IconComponent = tool.icon;
              return (
                <div
                  key={tool.id}
                  className="group relative flex flex-col justify-between bg-slate-900/60 rounded-2xl p-6 border border-slate-800 hover:border-sky-500/50 hover:bg-slate-900/90 transition-all shadow-sm"
                >
                  <div className="space-y-4">
                    {/* Header: Icon & Badge */}
                    <div className="flex items-start justify-between gap-3">
                      <div className="w-12 h-12 rounded-xl bg-sky-500/10 text-sky-400 flex items-center justify-center border border-sky-500/20 group-hover:bg-sky-500/20 transition-colors">
                        <IconComponent className="w-6 h-6" />
                      </div>
                      <div className="flex items-center gap-2">
                        {tool.badge && (
                          <span className="text-[11px] font-bold text-sky-300 bg-sky-950/80 border border-sky-700/50 px-2.5 py-0.5 rounded-full">
                            {tool.badge}
                          </span>
                        )}
                        <span className="text-[10px] font-semibold text-slate-400 bg-slate-800/80 px-2 py-0.5 rounded-md">
                          {tool.category}
                        </span>
                      </div>
                    </div>

                    {/* Tool Name & Description */}
                    <div className="space-y-2">
                      <h3 className="text-lg font-bold text-white group-hover:text-sky-300 transition-colors">
                        {tool.name}
                      </h3>
                      <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
                        {tool.description}
                      </p>
                    </div>

                    {/* Highlights bullet points */}
                    <div className="pt-2">
                      <ul className="space-y-1.5 text-xs text-slate-400">
                        {tool.highlights.map((h, i) => (
                          <li key={i} className="flex items-center gap-2">
                            <CheckCircle2 className="w-3.5 h-3.5 text-sky-500 shrink-0" />
                            <span>{h}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>

                  {/* Action Link */}
                  <div className="pt-6 mt-6 border-t border-slate-800/80">
                    <Link
                      href={tool.href}
                      className="inline-flex items-center justify-between w-full text-xs sm:text-sm font-bold text-sky-400 hover:text-sky-300 transition-colors group-hover:translate-x-0.5"
                    >
                      <span>Open Tool</span>
                      <ArrowRight className="w-4 h-4 transition-transform group-hover:translate-x-1" />
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* SECTION: HOW THE TOOLS WORK & WHEN TO USE */}
        <section className="border-t border-slate-800/80 bg-slate-900/40 py-16 sm:py-20">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
            <div className="text-center space-y-3 max-w-2xl mx-auto">
              <h2 className="text-2xl sm:text-3xl font-extrabold text-white">
                How SiteSecura Tools Work
              </h2>
              <p className="text-sm text-slate-400">
                Non-intrusive perimeter diagnostics designed for developers, systems administrators, and agencies.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div className="p-6 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
                <div className="w-10 h-10 rounded-lg bg-sky-500/10 text-sky-400 flex items-center justify-center font-bold text-sm">
                  1
                </div>
                <h3 className="text-base font-bold text-white">Passive Handshake Analysis</h3>
                <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
                  Our diagnostic workers query standard public web ports (80 and 443) and public DNS nameservers. No intrusive penetration testing or internal network probes occur.
                </p>
              </div>

              <div className="p-6 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
                <div className="w-10 h-10 rounded-lg bg-sky-500/10 text-sky-400 flex items-center justify-center font-bold text-sm">
                  2
                </div>
                <h3 className="text-base font-bold text-white">Deterministic Scoring</h3>
                <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
                  Rather than producing arbitrary risk percentages, findings are evaluated against deterministic penalty deductions based on industry RFCs and OWASP guidelines.
                </p>
              </div>

              <div className="p-6 rounded-2xl bg-slate-900/80 border border-slate-800 space-y-3">
                <div className="w-10 h-10 rounded-lg bg-sky-500/10 text-sky-400 flex items-center justify-center font-bold text-sm">
                  3
                </div>
                <h3 className="text-base font-bold text-white">Copy-Paste Remediation</h3>
                <p className="text-xs sm:text-sm text-slate-400 leading-relaxed">
                  Every identified configuration issue includes plain-English guidance and copy-paste configuration snippets for Nginx, Apache, Cloudflare, and Caddy.
                </p>
              </div>
            </div>

            {/* When to use each category */}
            <div className="p-8 rounded-3xl bg-slate-900/90 border border-slate-800 space-y-6">
              <h3 className="text-lg font-bold text-white">
                When to Use Each Tool Category
              </h3>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-6 text-xs sm:text-sm text-slate-400">
                <div className="space-y-1.5">
                  <span className="font-bold text-slate-200">Perimeter &amp; SSL:</span>
                  <p className="leading-relaxed">
                    Use during certificate renewal cycles, domain migrations, or when troubleshooting browser certificate trust warnings.
                  </p>
                </div>
                <div className="space-y-1.5">
                  <span className="font-bold text-slate-200">DNS &amp; Email Authentication:</span>
                  <p className="leading-relaxed">
                    Use when configuring new corporate mailboxes, preventing sender domain spoofing, or setting up CAA record authority.
                  </p>
                </div>
                <div className="space-y-1.5">
                  <span className="font-bold text-slate-200">Headers &amp; Browser Policies:</span>
                  <p className="leading-relaxed">
                    Use when deploying web applications to verify clickjacking, MIME-sniffing, and XSS defensive protections before going live.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* SECTION: INTERNAL LINKING TO DOCS & FEATURES */}
        <section className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-16 space-y-8">
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-slate-800/80 pb-6">
            <div>
              <h2 className="text-xl sm:text-2xl font-bold text-white">
                Related Documentation &amp; Technical Solutions
              </h2>
              <p className="text-xs sm:text-sm text-slate-400 mt-1">
                Explore in-depth implementation tutorials and specialized workflows.
              </p>
            </div>
            <Link
              href="/docs"
              className="inline-flex items-center gap-1.5 text-xs font-bold text-sky-400 hover:text-sky-300 transition-colors"
            >
              <span>Browse All Documentation</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
            <Link
              href="/docs/security-checks/http-security-headers"
              className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 hover:border-slate-700 hover:bg-slate-900 transition-all space-y-1.5"
            >
              <div className="flex items-center gap-2 font-bold text-slate-200">
                <BookOpen className="w-4 h-4 text-sky-400" />
                <span>Security Headers Guide</span>
              </div>
              <p className="text-slate-400">Configure HSTS, CSP, and X-Frame-Options across reverse proxies.</p>
            </Link>

            <Link
              href="/docs/security-checks/ssl-tls-certificates"
              className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 hover:border-slate-700 hover:bg-slate-900 transition-all space-y-1.5"
            >
              <div className="flex items-center gap-2 font-bold text-slate-200">
                <Lock className="w-4 h-4 text-sky-400" />
                <span>SSL/TLS Best Practices</span>
              </div>
              <p className="text-slate-400">Understand certificate renewal thresholds and cipher negotiation.</p>
            </Link>

            <Link
              href="/solutions/agencies"
              className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 hover:border-slate-700 hover:bg-slate-900 transition-all space-y-1.5"
            >
              <div className="flex items-center gap-2 font-bold text-slate-200">
                <Briefcase className="w-4 h-4 text-sky-400" />
                <span>Agency Solutions</span>
              </div>
              <p className="text-slate-400">Automate security audits across multiple client portfolios.</p>
            </Link>

            <Link
              href="/solutions/developers"
              className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 hover:border-slate-700 hover:bg-slate-900 transition-all space-y-1.5"
            >
              <div className="flex items-center gap-2 font-bold text-slate-200">
                <Code2 className="w-4 h-4 text-sky-400" />
                <span>Developer Solutions</span>
              </div>
              <p className="text-slate-400">Integrate defensive posture audits into deployment staging.</p>
            </Link>
          </div>
        </section>

        {/* SECTION: FREQUENTLY ASKED QUESTIONS */}
        <section className="border-t border-slate-800/80 bg-slate-900/30 py-16 sm:py-20">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
            <div className="text-center space-y-3">
              <h2 className="text-2xl sm:text-3xl font-extrabold text-white">
                Frequently Asked Questions
              </h2>
              <p className="text-xs sm:text-sm text-slate-400">
                Common questions regarding our free testing tools and automated monitoring.
              </p>
            </div>

            <div className="space-y-4">
              {TOOLS_FAQS.map((faq, idx) => (
                <div
                  key={idx}
                  className="p-5 sm:p-6 rounded-2xl bg-slate-900/70 border border-slate-800 space-y-2 text-left"
                >
                  <h3 className="text-sm sm:text-base font-bold text-white flex items-start gap-2">
                    <HelpCircle className="w-4 h-4 text-sky-400 shrink-0 mt-0.5" />
                    <span>{faq.question}</span>
                  </h3>
                  <p className="text-xs sm:text-sm text-slate-300 leading-relaxed pl-6">
                    {faq.answer}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* BOTTOM FINAL CTA */}
        <section className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-24 text-center">
          <div className="relative overflow-hidden p-8 sm:p-12 rounded-3xl bg-gradient-to-r from-sky-950/60 via-slate-900 to-sky-950/60 border border-sky-500/20 shadow-xl space-y-6">
            <h2 className="text-2xl sm:text-4xl font-extrabold text-white tracking-tight">
              Ready to Inspect Your Website?
            </h2>
            <p className="max-w-xl mx-auto text-xs sm:text-base text-slate-300 leading-relaxed">
              Launch our comprehensive free security checker to evaluate SSL/TLS, defensive response headers, DNS records, and email authentication in seconds.
            </p>
            <div className="pt-2">
              <Link
                href="/#scan-hero"
                className="inline-flex items-center gap-2 px-8 py-4 rounded-xl font-bold text-sm text-white bg-sky-600 hover:bg-sky-500 shadow-lg shadow-sky-600/30 transition-all"
              >
                <Shield className="w-4 h-4" />
                <span>Run Free Website Scan</span>
              </Link>
            </div>
          </div>
        </section>
      </main>

      <Footer />
    </div>
  );
}
