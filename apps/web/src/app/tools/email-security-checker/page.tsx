import React from "react";
import { Metadata } from "next";
import Link from "next/link";
import {
  Shield,
  Mail,
  CheckCircle2,
  AlertTriangle,
  HelpCircle,
  ArrowRight,
  ChevronRight,
  BookOpen,
  Sparkles,
  Wrench,
  Globe,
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
  title: "Email Security Checker - Check SPF & DMARC DNS Records | SiteSecura",
  description:
    "Inspect live domain SPF (v=spf1) and DMARC (_dmarc) TXT records, MX routing, and DNSSEC status with transparent DKIM selector guidance from SiteSecura.",
  path: "/tools/email-security-checker",
  preset: "scanner",
  absoluteTitle: true,
  robots: {
    index: true,
    follow: true,
  },
  twitterDescription:
    "Check public SPF and DMARC DNS records, DMARC policy level, MX records, and DNSSEC status.",
});

const EMAIL_CHECKS = [
  {
    name: "SPF Record Presence (v=spf1)",
    statusLabel: "Pass (0) or Warning (-7 pts)",
    description:
      "Queries your apex domain TXT records for an active v=spf1 record and displays the raw SPF string found (Pass if detected, -7 warning if missing).",
  },
  {
    name: "DMARC Record & Policy Mode (_dmarc)",
    statusLabel: "Pass (0) or Warning (-8 pts)",
    description:
      "Queries _dmarc.<domain> TXT records for v=DMARC1, extracts the declared p= policy (none, quarantine, or reject), and flags missing DMARC records (-8 warning).",
  },
  {
    name: "DKIM Selector Guidance (Informational)",
    statusLabel: "Status: UNKNOWN (0 pts)",
    description:
      "Passive external scans cannot guess arbitrary private provider selectors (e.g. google._domainkey, selector1._domainkey). SiteSecura marks DKIM UNKNOWN honestly instead of reporting false failures.",
  },
  {
    name: "DNS Records & DNSSEC (A, AAAA, MX, NS, TXT, DNSKEY)",
    statusLabel: "Infrastructure + Pass if DNSKEY Present",
    description:
      "Retrieves public MX mail hosts, nameservers, address records, TXT records, and checks whether cryptographic DNSKEY records indicate active DNSSEC.",
  },
];

const DMARC_MODES = [
  {
    mode: "p=none",
    meaning: "Monitor & collect aggregate XML reports (rua=) without blocking mail.",
    bestUse: "Initial 2–4 week discovery phase to inventory Google Workspace, Microsoft 365, and third-party ESPs.",
  },
  {
    mode: "p=quarantine",
    meaning: "Instructs receivers to place unauthenticated/unaligned messages in spam/junk.",
    bestUse: "Transitional enforcement once legitimate senders pass SPF/DKIM alignment cleanly.",
  },
  {
    mode: "p=reject",
    meaning: "Instructs receivers to reject failing messages outright before inbox delivery.",
    bestUse: "Target spoofing protection for active domains—and immediate baseline for non-sending domains.",
  },
];

const EMAIL_FAQS: ToolFaqAccordionItem[] = [
  {
    question: "What does SiteSecura's Email Security Checker inspect in live scans?",
    answer:
      "Verified against our DNS check module (dns_check.py), SiteSecura queries public DNS for A, AAAA, MX, NS, TXT, and DNSKEY records, checks whether an apex v=spf1 SPF record is published, inspects _dmarc.<domain> for v=DMARC1 and extracts its p= policy mode, and surfaces informational DKIM selector guidance.",
  },
  {
    question: "Why does the scanner show UNKNOWN for DKIM instead of Pass or Fail?",
    answer:
      "DKIM public keys live on provider- or admin-chosen selector subdomains (<selector>._domainkey.yourdomain.com). Because passive scanners cannot reliably guess custom selectors without seeing a signed email, SiteSecura marks DKIM as UNKNOWN and guides you to verify keys inside your DNS host and email provider console rather than firing false-negative errors.",
  },
  {
    question: "Does this tool count nested SPF DNS lookups or inspect message alignment?",
    answer:
      "No. The current DNS module verifies SPF (v=spf1) record presence and displays observed TXT evidence; it does not recursively walk nested include: chains to compute the RFC 7208 10-DNS-lookup limit or inspect live signed email From: / Return-Path alignment headers.",
  },
  {
    question: "Does configuring SPF, DKIM, and DMARC guarantee inbox placement?",
    answer:
      "No. Valid DNS email authentication helps stop domain spoofing and helps satisfy bulk-sender requirements from major mailbox providers, which supports deliverability—but no DNS record alone guarantees inbox delivery. Sender reputation, bounce rates, user complaints, and email content also determine placement.",
  },
  {
    question: "Why does forwarding break SPF while DMARC still passes via DKIM?",
    answer:
      "SPF verifies the connecting IP address of the sending server, so when an intermediate mailbox forwards a message to another provider, the forwarder's IP fails the original sender's SPF rule. DKIM embeds a cryptographic signature inside email headers, allowing aligned DKIM to survive simple forwarding (unless a mailing list alters the body).",
  },
  {
    question: "Which DMARC policy should small businesses start with?",
    answer:
      "Start safely with p=none and an aggregate reporting address (rua=mailto:...) so you can verify every authorized newsletter, CRM, and billing sender before progressing to p=quarantine and p=reject.",
  },
];

export default function EmailSecurityCheckerPage() {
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
        name: "Email Security Checker",
        item: `${siteUrl}/tools/email-security-checker`,
      },
    ],
  };

  const softwareSchema = {
    "@context": "https://schema.org",
    "@type": "WebApplication",
    name: "SiteSecura Email Security Checker (SPF & DMARC)",
    url: `${siteUrl}/tools/email-security-checker`,
    applicationCategory: "SecurityApplication",
    operatingSystem: "All",
    browserRequirements: "Requires JavaScript. Requires HTML5.",
    description:
      "Check live domain SPF (v=spf1) and DMARC (_dmarc) DNS records, DMARC policy mode, MX hosts, and DNSKEY records with transparent DKIM selector guidance.",
    featureList: [
      "SPF (v=spf1) TXT Record Presence Check",
      "DMARC (_dmarc.<domain>) Presence & p= Policy Extraction",
      "A, AAAA, MX, NS, TXT & DNSKEY (DNSSEC) DNS Queries",
      "Transparent Selector-Dependent DKIM Guidance (UNKNOWN Status)",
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

  const faqSchema = buildFaqPageJsonLd(EMAIL_FAQS);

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
                Email Security Checker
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
              <span>Domain Email Authentication Audit</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-black text-slate-950 tracking-tight leading-tight">
              Email Security Checker (SPF &amp; DMARC)
            </h1>

            <p className="max-w-2xl mx-auto text-base sm:text-lg text-slate-600 leading-relaxed">
              Check your domain&apos;s public DNS records for SPF (<code>v=spf1</code>), DMARC (<code>_dmarc</code>) policy mode, MX mail routing, and DNSSEC—with honest guidance on DKIM selector verification to help prevent domain spoofing.
            </p>

            <div className="pt-2">
              <ToolScannerLauncher
                toolName="Email Security Checker"
                toolSlug="email-security-checker"
                buttonLabel="Check Email Security"
                placeholder="example.com"
                helperText="Queries public DNS for SPF, DMARC, MX, and DNSKEY records."
                quickExamples={["example.com", "github.com", "cloudflare.com"]}
              />
            </div>
          </div>
        </section>

        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-12 sm:py-16 space-y-16">
          {/* 1. What Domain Email Authentication Means */}
          <section aria-labelledby="email-auth-intro-heading" className="space-y-6">
            <div className="max-w-3xl space-y-3">
              <h2 id="email-auth-intro-heading" className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                What Email Domain Authentication Means (and Why Spoofing Happens)
              </h2>
              <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                Standard internet email (SMTP) contains no native proof confirming that the visible <code>From:</code> address truly belongs to the sending server. Without public DNS authentication records, attackers can send phishing emails forged as <code>billing@yourdomain.com</code> even if your server was never breached.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2">
                <h3 className="text-base font-bold text-slate-900">SPF (Authorized Senders)</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  An apex <code>TXT</code> record (<code>v=spf1 ...</code>) listing which IPs and providers may transmit outbound mail for your domain. Covers the <code>Return-Path</code> envelope domain, not the visible <code>From:</code> address.
                </p>
              </div>
              <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2">
                <h3 className="text-base font-bold text-slate-900">DKIM (Cryptographic Signing)</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Adds a signature header verified against a public key stored at <code>&lt;selector&gt;._domainkey.&lt;domain&gt;</code>. Survives standard email forwarding when body/signed headers remain intact.
                </p>
              </div>
              <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2">
                <h3 className="text-base font-bold text-slate-900">DMARC (Alignment &amp; Policy)</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Published at <code>_dmarc.&lt;domain&gt;</code>, DMARC requires SPF or DKIM to align with the visible <code>From:</code> domain (relaxed or strict) and tells receivers how to treat failures.
                </p>
              </div>
            </div>
          </section>

          {/* 2. Verified Live DNS Checks & Results */}
          <section aria-labelledby="email-checks-heading" className="space-y-6">
            <div className="max-w-3xl space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" aria-hidden="true" />
                <span>Verified Live DNS Inspection (<code>dns_check.py</code>)</span>
              </div>
              <h2 id="email-checks-heading" className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                What SiteSecura Checks &amp; How Results Work
              </h2>
              <p className="text-sm text-slate-600">
                Understand exact pass/warning/unknown outputs returned by SiteSecura&apos;s DNS module.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {EMAIL_CHECKS.map((item) => (
                <div
                  key={item.name}
                  className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                      <Mail className="w-4 h-4 text-sky-600 shrink-0" aria-hidden="true" />
                      <span>{item.name}</span>
                    </h3>
                    <span className="text-[11px] font-semibold text-slate-600 bg-slate-100 px-2.5 py-0.5 rounded-md">
                      {item.statusLabel}
                    </span>
                  </div>
                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                    {item.description}
                  </p>
                </div>
              ))}
            </div>
          </section>

          {/* 3. DMARC Policy Modes & Forwarding/Alignment Guidance */}
          <section aria-labelledby="dmarc-modes-heading" className="bg-white rounded-3xl p-6 sm:p-8 lg:p-10 border border-slate-200/90 shadow-xs space-y-8">
            <div className="max-w-3xl space-y-2">
              <h2 id="dmarc-modes-heading" className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
                DMARC Policy Modes, Alignment &amp; Forwarding Considerations
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed">
                SiteSecura extracts your active <code>p=</code> tag from <code>_dmarc.&lt;domain&gt;</code> and reports <code>v=DMARC1</code> presence as configured. Reviewing the policy level itself helps ensure you progress safely beyond monitoring-only mode (<code>p=none</code>).
              </p>
            </div>

            <div className="bg-slate-50 rounded-2xl border border-slate-200/90 overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs sm:text-sm">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-100/80 text-slate-900 font-bold">
                    <th className="py-3 px-4">DMARC Mode</th>
                    <th className="py-3 px-4">Receiver Action</th>
                    <th className="py-3 px-4">When to Use</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200/80 text-slate-600">
                  {DMARC_MODES.map((row) => (
                    <tr key={row.mode}>
                      <td className="py-3 px-4 font-mono text-xs text-slate-900 whitespace-nowrap">
                        {row.mode}
                      </td>
                      <td className="py-3 px-4">{row.meaning}</td>
                      <td className="py-3 px-4 text-slate-700">{row.bestUse}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="bg-amber-50/70 rounded-2xl p-6 border border-amber-200/80 space-y-3">
              <div className="flex items-center gap-2 text-amber-900">
                <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" aria-hidden="true" />
                <h3 className="text-base font-bold">Honest Scope &amp; Technical Limitations</h3>
              </div>
              <ul className="grid grid-cols-1 md:grid-cols-2 gap-2.5 text-xs sm:text-sm text-amber-900/90">
                <li>• <strong>DKIM selectors:</strong> Passive domain checks mark DKIM as <code>UNKNOWN</code> because arbitrary private selectors cannot be guessed without false failures. Verify DKIM inside your mail provider console.</li>
                <li>• <strong>SPF lookup depth &amp; alignment:</strong> SiteSecura checks <code>v=spf1</code> existence and shows TXT evidence; it does not recursively walk <code>include:</code> trees for the RFC 7208 10-lookup cap or evaluate live message alignment headers.</li>
                <li>• <strong>Forwarding behavior:</strong> Email forwarding frequently breaks raw SPF checks while aligned DKIM survives—making DKIM setup alongside DMARC essential.</li>
                <li>• <strong>No delivery guarantees:</strong> Authentication reduces spoofing risk and helps meet bulk-sender guidelines, but does not by itself guarantee inbox placement.</li>
              </ul>
            </div>
          </section>

          {/* 4. Related Tools & Documentation */}
          <section aria-labelledby="email-related-heading" className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 id="email-related-heading" className="text-2xl font-bold text-slate-900 tracking-tight">
                  Related Tools &amp; Email Security Guides
                </h2>
                <p className="text-sm text-slate-600 mt-1">
                  Inspect deeper DNS records or walk through SPF vs DKIM vs DMARC alignment step by step.
                </p>
              </div>
              <Link href="/tools" className="inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700">
                <span>All Free Tools</span>
                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
              </Link>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <Link
                href="/tools/dns-checker"
                className="group bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs hover:border-sky-300 transition-all flex flex-col justify-between space-y-3"
              >
                <div className="space-y-2">
                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-sky-700 bg-sky-50 px-2.5 py-0.5 rounded-full">
                    <Globe className="w-3 h-3" aria-hidden="true" />
                    DNS Lookup
                  </span>
                  <h3 className="text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                    DNS &amp; DNSSEC Checker
                  </h3>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    Inspect live A, AAAA, MX, NS, TXT, CNAME, and CAA DNS records across public resolvers.
                  </p>
                </div>
                <span className="text-xs font-bold text-sky-600 inline-flex items-center gap-1">
                  Open DNS Checker <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </span>
              </Link>

              <Link
                href="/tools/website-security-checker"
                className="group bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs hover:border-sky-300 transition-all flex flex-col justify-between space-y-3"
              >
                <div className="space-y-2">
                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-sky-700 bg-sky-50 px-2.5 py-0.5 rounded-full">
                    <Wrench className="w-3 h-3" aria-hidden="true" />
                    Full Scan
                  </span>
                  <h3 className="text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                    Website Security Checker
                  </h3>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    Verify email authentication records together with HTTPS, SSL certificates, headers, and cookie flags.
                  </p>
                </div>
                <span className="text-xs font-bold text-sky-600 inline-flex items-center gap-1">
                  Open Website Security Checker <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </span>
              </Link>

              <Link
                href="/blog/spf-vs-dkim-vs-dmarc-comparison-and-alignment-guide"
                className="group bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs hover:border-sky-300 transition-all flex flex-col justify-between space-y-3"
              >
                <div className="space-y-2">
                  <span className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-700 bg-emerald-50 px-2.5 py-0.5 rounded-full">
                    <BookOpen className="w-3 h-3" aria-hidden="true" />
                    Comparison Guide
                  </span>
                  <h3 className="text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                    SPF vs DKIM vs DMARC Alignment Guide
                  </h3>
                  <p className="text-xs text-slate-600 leading-relaxed">
                    Side-by-side protocol comparison, identifier alignment, forwarding behavior, and staged rollout steps.
                  </p>
                </div>
                <span className="text-xs font-bold text-sky-600 inline-flex items-center gap-1">
                  Read Alignment Guide <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </span>
              </Link>
            </div>

            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600 bg-white rounded-2xl border border-slate-200/80 px-5 py-3.5">
              <span className="font-bold text-slate-800">More Resources:</span>
              <Link href="/blog/what-is-dmarc-guide-to-email-security" className="text-sky-600 hover:underline font-medium">
                What Is DMARC? Beginner&apos;s Guide
              </Link>
              <Link href="/docs/security-checks/dns-and-email-security" className="text-sky-600 hover:underline font-medium">
                DNS &amp; Email Security Docs
              </Link>
              <Link href="/glossary" className="text-sky-600 hover:underline font-medium">
                Email Security Glossary
              </Link>
            </div>
          </section>

          {/* 5. Frequently Asked Questions */}
          <section aria-labelledby="email-faq-heading" className="space-y-6">
            <div className="max-w-2xl space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200">
                <HelpCircle className="w-3.5 h-3.5 text-sky-600" aria-hidden="true" />
                <span>Common Email Security Questions</span>
              </div>
              <h2 id="email-faq-heading" className="text-2xl font-bold text-slate-900 tracking-tight">
                Frequently Asked Questions
              </h2>
            </div>

            <ToolFaqAccordion faqs={EMAIL_FAQS} idPrefix="email-faq" />
          </section>

          {/* 6. Monitoring CTA */}
          <section className="rounded-3xl bg-gradient-to-br from-slate-900 via-slate-950 to-slate-900 text-white p-8 sm:p-12 shadow-xl relative overflow-hidden">
            <div className="relative z-10 max-w-2xl space-y-4">
              <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-sky-950/80 text-sky-400 border border-sky-800/80">
                <Info className="w-3.5 h-3.5 text-sky-400" aria-hidden="true" />
                <span>Protect Your Domain DNS Baseline</span>
              </div>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
                Alert on Accidental SPF or DMARC Changes
              </h2>
              <p className="text-sm text-slate-300 leading-relaxed">
                DNS edits made by marketing teams or hosting migrations can drop SPF or DMARC records unnoticed. Monitor your domain continuously to detect DNS security drift quickly.
              </p>
              <div className="flex flex-wrap gap-3 pt-2">
                <Link
                  href="/tools/website-security-checker"
                  className="inline-flex items-center gap-2 px-6 py-3 rounded-xl font-bold text-sm bg-sky-600 hover:bg-sky-500 text-white transition-all"
                >
                  <span>Run Full Website Assessment</span>
                  <ArrowRight className="w-4 h-4" aria-hidden="true" />
                </Link>
                <Link
                  href="/features/automated-monitoring"
                  className="inline-flex items-center gap-2 px-5 py-3 rounded-xl font-bold text-sm bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700 transition-all"
                >
                  <span>Automated Monitoring</span>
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
