import React from "react";
import { Metadata } from "next";
import Link from "next/link";
import {
  Globe,
  Layers,
  Sparkles,
  ChevronRight,
  Shield,
  Lock,
  FileCode,
  Mail,
  ArrowRight,
  CheckCircle2,
  AlertTriangle,
  HelpCircle,
  Server,
  Network,
  Cpu,
  Key,
  RefreshCw,
  FileCheck,
  BookOpen,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { getSiteUrl } from "@/lib/seo";
import { JsonLd } from "@/components/JsonLd";
import { DnsLookupApp } from "@/components/tools/dns/DnsLookupApp";
import { DnsFaqAccordion } from "@/components/tools/dns/DnsFaqAccordion";
import { DNS_TOOL_FAQS } from "@/components/tools/dns/faqData";

export const metadata: Metadata = {
  title: {
    absolute: "DNS Checker — Real-Time DNS Record Lookup | SiteSecura",
  },
  description:
    "Look up DNS records for any domain with SiteSecura. Inspect A, AAAA, CNAME, MX, NS, TXT, SOA, and CAA records with real-time resolution and TTL details.",
  alternates: {
    canonical: `${getSiteUrl()}/tools/dns-checker`,
  },
  openGraph: {
    title: "DNS Checker — Real-Time DNS Record Lookup | SiteSecura",
    description:
      "Look up DNS records for any domain with SiteSecura. Inspect A, AAAA, CNAME, MX, NS, TXT, SOA, and CAA records with real-time resolution and TTL details.",
    url: `${getSiteUrl()}/tools/dns-checker`,
    siteName: "SiteSecura",
    locale: "en_US",
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "DNS Checker — Real-Time DNS Record Lookup | SiteSecura",
    description:
      "Inspect domain DNS records (A, AAAA, MX, NS, TXT, CNAME, SOA, CAA) with real-time resolution and TTL details.",
  },
};

export default function DnsCheckerPage() {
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
        name: "Resources",
        item: `${siteUrl}/resources`,
      },
      {
        "@type": "ListItem",
        position: 3,
        name: "DNS Checker",
        item: `${siteUrl}/tools/dns-checker`,
      },
    ],
  };

  const webAppSchema = {
    "@context": "https://schema.org",
    "@type": "WebApplication",
    name: "SiteSecura DNS Checker",
    description:
      "Free standalone DNS diagnostic utility for inspecting A, AAAA, CNAME, MX, NS, TXT, SOA, and CAA records without requiring full security scan execution.",
    url: `${siteUrl}/tools/dns-checker`,
    applicationCategory: "SecurityApplication",
    operatingSystem: "All",
    browserRequirements: "Requires JavaScript. Requires HTML5.",
    featureList: [
      "Asynchronous Parallel DNS Resolution across 8 Record Types",
      "Resilient Public Resolvers (Cloudflare 1.1.1.1, Google 8.8.8.8, Quad9 9.9.9.9)",
      "A & AAAA IPv4/IPv6 Address Pointer Resolution",
      "Mail Exchanger (MX) Priority and Host Routing",
      "TXT Record Mechanism Concatenation (SPF, DKIM, Verification)",
      "Certification Authority Authorization (CAA) Restriction Audit",
      "Start of Authority (SOA) Timers and Serial Number Extraction",
      "One-Click Individual and Bulk Clipboard Export",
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

  const faqSchema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: DNS_TOOL_FAQS.map((faq) => ({
      "@type": "Question",
      name: faq.question,
      acceptedAnswer: {
        "@type": "Answer",
        text: faq.answer,
      },
    })),
  };

  const recordTypesInfo = [
    {
      type: "A",
      name: "Address Record",
      description:
        "Maps a hostname to an IPv4 32-bit address (e.g. 93.184.216.34). Essential for directing web browsers and clients to your IPv4 web server.",
      useCase: "Website hosting, API endpoints, IPv4 routing",
      icon: Server,
    },
    {
      type: "AAAA",
      name: "IPv6 Address Record",
      description:
        "Maps a hostname to a 128-bit IPv6 address (e.g. 2606:2800:220:1:248:1863:25c8:1946). Required for seamless connectivity on modern IPv6 mobile networks.",
      useCase: "IPv6 website hosting, next-generation internet routing",
      icon: Network,
    },
    {
      type: "CNAME",
      name: "Canonical Name",
      description:
        "Aliases one domain name to another canonical hostname. Often used for subdomains pointing to CDNs, SaaS services, or cloud load balancers.",
      useCase: "CDNs, Cloudflare, AWS CloudFront, platform subdomains",
      icon: Globe,
    },
    {
      type: "MX",
      name: "Mail Exchanger",
      description:
        "Directs incoming email messages to authoritative mail servers, each paired with a priority number. Lower numbers designate primary mail servers.",
      useCase: "Google Workspace, Microsoft 365, ProtonMail routing",
      icon: Mail,
    },
    {
      type: "NS",
      name: "Name Server",
      description:
        "Delegates a DNS zone to authoritative nameservers. Identifies which DNS provider or server hosts the authoritative records for the domain.",
      useCase: "DNS provider delegation (Cloudflare, Route 53, Namecheap)",
      icon: Cpu,
    },
    {
      type: "TXT",
      name: "Text Record",
      description:
        "Holds arbitrary human or machine-readable text. Extensively used for domain ownership verification, SPF policies, DKIM keys, and DMARC rules.",
      useCase: "SPF records, Google/Search Console verification, DKIM",
      icon: FileCode,
    },
    {
      type: "SOA",
      name: "Start of Authority",
      description:
        "Specifies core administrative information about the DNS zone, including the primary nameserver, admin email, zone serial number, and refresh timers.",
      useCase: "DNS zone synchronization, secondary nameserver updates",
      icon: Layers,
    },
    {
      type: "CAA",
      name: "Certification Authority Authorization",
      description:
        "Defines which Certificate Authorities (CAs) are permitted to issue SSL/TLS certificates for the domain, mitigating rogue certificate issuance.",
      useCase: "Preventing unauthorized SSL certificate issuance (e.g. Let's Encrypt only)",
      icon: Key,
    },
  ];

  const steps = [
    {
      step: 1,
      title: "Enter Your Domain",
      description:
        "Type your domain or subdomain (e.g. example.com). No URL schemes (https://), slashes, or account sign-in required.",
    },
    {
      step: 2,
      title: "Select Record Types",
      description:
        "Choose any combination of A, AAAA, CNAME, MX, NS, TXT, SOA, or CAA records, or use one-click Default / Select All.",
    },
    {
      step: 3,
      title: "Execute Real-Time Query",
      description:
        "Click 'Look Up DNS Records' to trigger parallel queries against authoritative DNS resolvers with a bounded 2-second timeout.",
    },
    {
      step: 4,
      title: "Inspect Values & TTLs",
      description:
        "Review returned IP addresses, mail exchange priorities, and TTL caching durations in an organized, responsive table.",
    },
    {
      step: 5,
      title: "Copy & Troubleshoot",
      description:
        "Copy individual record values or copy the complete structured text report to share with developers or hosting support.",
    },
  ];

  const relatedGuides = [
    {
      title: "DNS Email Authentication: SPF Records & DMARC Enforcement",
      href: "/docs/security-checks/dns-and-email-security",
      category: "Technical Docs",
    },
    {
      title: "SPF vs DKIM vs DMARC Comparison & Alignment Guide",
      href: "/blog/spf-vs-dkim-vs-dmarc-comparison-and-alignment-guide",
      category: "DNS & Email Security",
    },
    {
      title: "Understanding SiteSecura Security Scores & Severity Grades",
      href: "/docs/getting-started/understanding-security-scores",
      category: "Technical Docs",
    },
  ];

  const relevantSolutions = [
    {
      title: "Developers & DevOps",
      href: "/solutions/developers",
      badge: "DNS Zone Verification",
      description:
        "Verify DNS record propagation and CNAME flattening during cloud migrations and automated infrastructure rollouts.",
    },
    {
      title: "Digital Agencies",
      href: "/solutions/agencies",
      badge: "Client Domain Auditing",
      description:
        "Audit nameserver delegations, MX records, and verification TXT strings across all client web properties under management.",
    },
    {
      title: "Small Businesses",
      href: "/solutions/small-businesses",
      badge: "Domain Setup Verification",
      description:
        "Check that your website, domain email, and CDN pointers are active without navigating complicated registrar portals.",
    },
  ];

  const relatedGlossaryTerms = [
    {
      term: "DNS (Domain Name System)",
      slug: "dns",
      definition:
        "The hierarchical naming system that translates human-readable hostnames into numeric IP addresses.",
    },
    {
      term: "A Record",
      slug: "a-record",
      definition:
        "A DNS record mapping a domain name directly to a 32-bit IPv4 address.",
    },
    {
      term: "AAAA Record",
      slug: "aaaa-record",
      definition:
        "A DNS record mapping a domain name to a 128-bit IPv6 address for modern network routing.",
    },
    {
      term: "CNAME Record",
      slug: "cname-record",
      definition:
        "A Canonical Name record aliasing one domain or subdomain to another external hostname.",
    },
    {
      term: "MX Record",
      slug: "mx-record",
      definition:
        "A Mail Exchanger record specifying responsible mail servers and priority for receiving domain email.",
    },
    {
      term: "CAA Record",
      slug: "caa-record",
      definition:
        "A Certification Authority Authorization record declaring which CAs are allowed to issue SSL certificates for the domain.",
    },
  ];

  const siblingTools = [
    {
      name: "Website Security Scanner",
      slug: "website-security-checker",
      badge: "Full Assessment",
      description:
        "Run an automated passive inspection across HTTPS, certificates, security headers, and domain security posture.",
      iconName: "scanner" as const,
    },
    {
      name: "SSL/TLS Certificate Checker",
      slug: "ssl-checker",
      badge: "SSL / TLS",
      description:
        "Inspect certificate expiration dates, CA issuer chains, SAN domains, and weak TLS protocol ciphers.",
      iconName: "ssl" as const,
    },
    {
      name: "HTTP Security Headers Checker",
      slug: "security-headers-checker",
      badge: "HTTP Headers",
      description:
        "Audit HSTS preload readiness, Content-Security-Policy (CSP), X-Frame-Options, and referrer policies.",
      iconName: "headers" as const,
    },
    {
      name: "SPF, DKIM & DMARC Checker",
      slug: "email-security-checker",
      badge: "Email Security",
      description:
        "Review email authentication records in DNS to protect domain reputation and prevent spoofing attacks.",
      iconName: "email" as const,
    },
    {
      name: "HTTP Status & Redirect Checker",
      slug: "http-status-checker",
      badge: "HTTP Utility",
      description:
        "Inspect HTTP response status codes and trace redirect chains hop-by-hop with safe header audits.",
      iconName: "http" as const,
    },
    {
      name: "security.txt Validator",
      slug: "security-txt-validator",
      badge: "Compliance Utility",
      description:
        "Validate vulnerability disclosure files against RFC 9116 syntax, mandatory Contact and Expires directives.",
      iconName: "security-txt" as const,
    },
  ];

  return (
    <div className="flex flex-col min-h-screen bg-[#F7F9FC] text-slate-900 selection:bg-sky-500 selection:text-white">
      <JsonLd data={breadcrumbsSchema} />
      <JsonLd data={webAppSchema} />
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
              <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
              <Link href="/resources" className="hover:text-slate-900 transition-colors">
                Resources
              </Link>
              <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
              <span className="font-semibold text-slate-800 truncate" aria-current="page">
                DNS Checker
              </span>
            </nav>
          </div>
        </div>

        {/* Hero Section */}
        <section className="relative overflow-hidden pt-12 pb-16 sm:pt-16 sm:pb-20 border-b border-slate-200/80 bg-gradient-to-b from-white via-white to-[#F7F9FC]">
          <div className="absolute inset-0 bg-[radial-gradient(#087fe8_1px,transparent_1px)] [background-size:24px_24px] opacity-[0.03] pointer-events-none" />

          <div className="relative max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200/80 shadow-xs">
              <Sparkles className="w-3.5 h-3.5 text-sky-600" />
              <span>FREE DNS DIAGNOSTIC TOOL</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-black text-slate-950 tracking-tight leading-tight">
              DNS Checker
            </h1>

            <p className="max-w-2xl mx-auto text-base sm:text-lg text-slate-600 leading-relaxed">
              Inspect your domain&apos;s DNS records, understand what they mean, and troubleshoot common website,
              nameserver, and email configuration issues in real time.
            </p>

            {/* Interactive Tool Card */}
            <div className="pt-4">
              <DnsLookupApp />
            </div>
          </div>
        </section>

        {/* Informational & Educational Content Sections */}
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-12 sm:py-16 space-y-16 text-left">
          {/* Section 1: Supported DNS Record Types */}
          <section aria-labelledby="records-heading" className="space-y-6">
            <div className="max-w-2xl space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200">
                <Layers className="w-3.5 h-3.5 text-sky-600" />
                <span>DNS Protocol Reference</span>
              </div>
              <h2 id="records-heading" className="text-2xl font-bold text-slate-900 tracking-tight">
                Supported DNS Record Types
              </h2>
              <p className="text-sm text-slate-600">
                The Domain Name System uses dedicated resource record types to map internet hostnames to IP
                addresses, email servers, and operational verification metadata.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 sm:gap-6">
              {recordTypesInfo.map((info) => {
                const Icon = info.icon;
                return (
                  <div
                    key={info.type}
                    className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs hover:border-slate-300 transition-colors flex flex-col justify-between space-y-4"
                  >
                    <div className="space-y-3">
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-black text-sm px-2.5 py-1 rounded-lg bg-sky-100 text-sky-800 border border-sky-200/60">
                          {info.type}
                        </span>
                        <Icon className="w-4 h-4 text-slate-400" />
                      </div>
                      <h3 className="text-base font-bold text-slate-900">{info.name}</h3>
                      <p className="text-xs text-slate-600 leading-relaxed">{info.description}</p>
                    </div>

                    <div className="pt-3 border-t border-slate-100">
                      <span className="text-[11px] text-slate-500 font-medium">
                        <strong className="text-slate-700">Common Use:</strong> {info.useCase}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          {/* Section 2: How to Use the DNS Checker */}
          <section aria-labelledby="steps-heading" className="space-y-6">
            <div className="max-w-2xl space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                <span>Workflow Guide</span>
              </div>
              <h2 id="steps-heading" className="text-2xl font-bold text-slate-900 tracking-tight">
                How to Use the DNS Checker
              </h2>
              <p className="text-sm text-slate-600">
                Execute bounded queries and inspect real-time DNS zone data in five easy steps.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
              {steps.map((item) => (
                <div
                  key={item.step}
                  className="bg-white rounded-2xl p-5 border border-slate-200/90 shadow-xs flex flex-col justify-between space-y-3"
                >
                  <div className="space-y-2.5">
                    <div className="w-7 h-7 rounded-lg bg-sky-100 text-sky-700 font-bold text-xs flex items-center justify-center">
                      {item.step}
                    </div>
                    <h3 className="text-sm font-bold text-slate-900">{item.title}</h3>
                    <p className="text-xs text-slate-600 leading-relaxed">{item.description}</p>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Section 3: Troubleshooting Common DNS Issues */}
          <section aria-labelledby="troubleshooting-heading" className="bg-white rounded-3xl p-6 sm:p-8 lg:p-10 border border-slate-200/90 shadow-xs space-y-6">
            <div className="space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200">
                <HelpCircle className="w-3.5 h-3.5 text-sky-600" />
                <span>Diagnostic Runbook</span>
              </div>
              <h2 id="troubleshooting-heading" className="text-2xl font-bold text-slate-900 tracking-tight">
                Troubleshooting Common DNS Issues
              </h2>
              <p className="text-sm text-slate-600">
                Frequent configuration oversights and caching quirks encountered when auditing domain records.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2">
              <div className="space-y-2 p-5 rounded-2xl bg-slate-50 border border-slate-200/80">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-amber-500" />
                  <span>DNS Propagation &amp; TTL Delays</span>
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  When you update DNS records at your domain registrar or DNS hosting provider, upstream recursive
                  resolvers continue to cache previous values for the duration of the Time-To-Live (TTL) header. If
                  your TTL is set to 86400 (24 hours), changes may take up to a full day to reflect globally.
                </p>
              </div>

              <div className="space-y-2 p-5 rounded-2xl bg-slate-50 border border-slate-200/80">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-rose-500" />
                  <span>Missing or Misconfigured MX Records</span>
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  If sending mail servers cannot resolve valid MX records for your domain, inbound email will bounce.
                  Ensure all mail exchanger hostnames point directly to A or AAAA records, rather than CNAME aliases,
                  to comply with RFC 2181.
                </p>
              </div>

              <div className="space-y-2 p-5 rounded-2xl bg-slate-50 border border-slate-200/80">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-sky-500" />
                  <span>TXT Record Segmentation &amp; Quotation</span>
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Long TXT entries (such as 2048-bit DKIM public keys) that exceed 255 characters must be split into
                  multiple concatenated character-strings within the same DNS resource record. Our tool correctly
                  reassembles string segments into their full cryptographic representation.
                </p>
              </div>

              <div className="space-y-2 p-5 rounded-2xl bg-slate-50 border border-slate-200/80">
                <h3 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-indigo-500" />
                  <span>CNAME Flattening at Zone Apex</span>
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  RFC 1034 prohibits publishing a CNAME record at the zone apex (e.g. root <span className="font-mono text-slate-800">example.com</span>)
                  because it conflicts with SOA and NS records. Modern DNS providers resolve this using CNAME
                  flattening or ALIAS records that dynamically resolve to A/AAAA records.
                </p>
              </div>
            </div>
          </section>

          {/* Section 4: Limitations of DNS Lookup */}
          <section aria-labelledby="limitations-heading" className="space-y-6">
            <div className="max-w-2xl space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-amber-50 text-amber-700 border border-amber-200">
                <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                <span>Scope &amp; Realistic Limitations</span>
              </div>
              <h2 id="limitations-heading" className="text-2xl font-bold text-slate-900 tracking-tight">
                Limitations of DNS Checkers
              </h2>
              <p className="text-sm text-slate-600">
                Understanding what a DNS lookup tool can and cannot determine about domain health and security.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 sm:gap-6">
              <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2">
                <h3 className="text-base font-bold text-slate-900">Single Resolver Vantage Point</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  DNS results reflect the answers returned to our server-configured resolver at the exact moment of the
                  query. Because recursive DNS servers cache records according to TTL, queries from different locations
                  or ISPs may observe cached variations during active propagation.
                </p>
              </div>

              <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2">
                <h3 className="text-base font-bold text-slate-900">Record Presence ≠ Security Score</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  Publishing valid DNS records does not guarantee that a website is hardened against attack. A DNS
                  lookup reports zone pointers, but does not test SSL/TLS certificate chains, evaluate HTTP security
                  headers, or detect web application vulnerabilities.
                </p>
              </div>

              <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2">
                <h3 className="text-base font-bold text-slate-900">DNSSEC Existence vs Cryptographic Validation</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  While DNS queries can verify whether DNSSEC keys and signatures exist, client lookup utilities do not
                  execute end-to-end cryptographic trust chain verification.
                </p>
              </div>

              <div className="bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs space-y-2">
                <h3 className="text-base font-bold text-slate-900">No Deep Subdomain Enumeration</h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  This tool inspects the exact hostname or domain you provide. It does not perform invasive brute-force
                  subdomain brute-forcing, zone transfers (AXFR), or unauthorized network reconnaissance.
                </p>
              </div>
            </div>
          </section>

          {/* Section 4b: Relevant Solutions */}
          <section aria-labelledby="solutions-heading" className="space-y-6">
            <div className="flex items-center justify-between">
              <div>
                <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200">
                  <Layers className="w-3.5 h-3.5 text-sky-600" />
                  <span>Tailored Solutions</span>
                </div>
                <h2 id="solutions-heading" className="text-2xl font-bold text-slate-900 tracking-tight mt-1">
                  DNS Management Solutions for Your Team
                </h2>
                <p className="text-sm text-slate-600 mt-1">
                  Connect DNS diagnostic lookups with automated monitoring and security workflows.
                </p>
              </div>
              <Link
                href="/solutions/developers"
                className="hidden sm:inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700"
              >
                <span>View all solutions</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {relevantSolutions.map((sol, idx) => (
                <Link
                  key={idx}
                  href={sol.href}
                  className="group bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs hover:border-sky-300 hover:shadow-md transition-all flex flex-col justify-between space-y-4"
                >
                  <div className="space-y-3">
                    <span className="text-[11px] font-bold text-sky-700 bg-sky-50 px-2.5 py-0.5 rounded-full border border-sky-200/80">
                      {sol.badge}
                    </span>
                    <h3 className="text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                      {sol.title}
                    </h3>
                    <p className="text-xs text-slate-600 leading-relaxed">
                      {sol.description}
                    </p>
                  </div>
                  <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-xs font-semibold text-sky-600 group-hover:text-sky-700">
                    <span>Explore Solution</span>
                    <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
                  </div>
                </Link>
              ))}
            </div>
          </section>

          {/* Section 4c: Related Technical Guides */}
          <section aria-labelledby="guides-heading" className="space-y-6">
            <div className="flex items-center justify-between">
              <div>
                <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200">
                  <FileCode className="w-3.5 h-3.5 text-sky-600" />
                  <span>Technical Documentation</span>
                </div>
                <h2 id="guides-heading" className="text-2xl font-bold text-slate-900 tracking-tight mt-1">
                  Recommended DNS &amp; Security Guides
                </h2>
                <p className="text-sm text-slate-600 mt-1">
                  Learn DNS record mechanics, anti-spoofing protocols, and security grading methodologies.
                </p>
              </div>
              <Link
                href="/blog"
                className="hidden sm:inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700"
              >
                <span>View all articles</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {relatedGuides.map((guide, idx) => (
                <Link
                  key={idx}
                  href={guide.href}
                  className="group bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs hover:border-sky-300 hover:shadow-md transition-all flex flex-col justify-between space-y-4"
                >
                  <div className="space-y-2">
                    <span className="text-[11px] font-semibold text-slate-500 bg-slate-100 px-2 py-0.5 rounded-md">
                      {guide.category}
                    </span>
                    <h3 className="text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors line-clamp-2">
                      {guide.title}
                    </h3>
                  </div>
                  <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-xs font-semibold text-sky-600 group-hover:text-sky-700">
                    <span>Read Guide</span>
                    <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
                  </div>
                </Link>
              ))}
            </div>
          </section>

          {/* Section 4d: Related Cybersecurity Glossary Concepts */}
          <section aria-labelledby="glossary-heading" className="space-y-6">
            <div className="flex items-center justify-between">
              <div>
                <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                  <BookOpen className="w-3.5 h-3.5 text-emerald-600" />
                  <span>DNS &amp; Domain Terminology</span>
                </div>
                <h2 id="glossary-heading" className="text-2xl font-bold text-slate-900 tracking-tight mt-1">
                  Related Cybersecurity Glossary Definitions
                </h2>
                <p className="text-sm text-slate-600 mt-1">
                  Clear explanations of DNS zone records and routing concepts.
                </p>
              </div>
              <Link
                href="/glossary"
                className="hidden sm:inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700"
              >
                <span>Browse glossary</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
              {relatedGlossaryTerms.map((g, idx) => (
                <Link
                  key={idx}
                  href={`/glossary#${g.slug}`}
                  className="group bg-white rounded-2xl p-5 border border-slate-200/90 shadow-xs hover:border-sky-300 hover:shadow-md transition-all flex flex-col justify-between space-y-3"
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between">
                      <h3 className="text-sm font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                        {g.term}
                      </h3>
                      <ArrowRight className="w-3.5 h-3.5 text-slate-400 group-hover:text-sky-600 transition-colors" />
                    </div>
                    <p className="text-xs text-slate-600 leading-relaxed line-clamp-3">
                      {g.definition}
                    </p>
                  </div>
                  <div className="pt-2 text-[11px] font-semibold text-sky-600 group-hover:text-sky-700">
                    Read full definition &rarr;
                  </div>
                </Link>
              ))}
            </div>
          </section>

          {/* Section 5: Frequently Asked Questions */}
          <section aria-labelledby="faq-heading" className="space-y-6">
            <div className="max-w-2xl space-y-2">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-sky-50 text-sky-700 border border-sky-200">
                <HelpCircle className="w-3.5 h-3.5 text-sky-600" />
                <span>Common Questions</span>
              </div>
              <h2 id="faq-heading" className="text-2xl font-bold text-slate-900 tracking-tight">
                Frequently Asked Questions
              </h2>
            </div>

            <DnsFaqAccordion />
          </section>

          {/* Section 6: Sibling Security Tools */}
          <section aria-labelledby="sibling-tools-heading" className="space-y-6">
            <div>
              <h2 id="sibling-tools-heading" className="text-2xl font-bold text-slate-900 tracking-tight">
                Related Security Utilities
              </h2>
              <p className="text-sm text-slate-600 mt-1">
                Explore dedicated perimeter verification tools in the SiteSecura defensive security toolkit.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
              {siblingTools.map((sibling, idx) => {
                const getSiblingIcon = (iconName: string) => {
                  switch (iconName) {
                    case "ssl":
                      return Lock;
                    case "headers":
                      return FileCode;
                    case "email":
                      return Mail;
                    case "http":
                      return RefreshCw;
                    case "security-txt":
                      return FileCheck;
                    default:
                      return Shield;
                  }
                };
                const Icon = getSiblingIcon(sibling.iconName);
                return (
                  <Link
                    key={idx}
                    href={`/tools/${sibling.slug}`}
                    className="group bg-white rounded-2xl p-6 border border-slate-200/90 shadow-xs hover:border-sky-300 hover:shadow-md transition-all flex flex-col justify-between space-y-4"
                  >
                    <div className="space-y-3">
                      <div className="flex items-center justify-between">
                        <span className="text-[11px] font-bold text-sky-700 bg-sky-50 px-2.5 py-0.5 rounded-full border border-sky-200/80">
                          {sibling.badge}
                        </span>
                        <Icon className="w-4 h-4 text-slate-400 group-hover:text-sky-600 transition-colors" />
                      </div>
                      <h3 className="text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors">
                        {sibling.name}
                      </h3>
                      <p className="text-xs text-slate-600 leading-relaxed line-clamp-3">
                        {sibling.description}
                      </p>
                    </div>
                    <div className="pt-3 border-t border-slate-100 flex items-center gap-1.5 text-xs font-bold text-sky-600 group-hover:text-sky-700">
                      <span>Launch Tool</span>
                      <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
                    </div>
                  </Link>
                );
              })}
            </div>
          </section>

          {/* Section 7: Contextual Full Scanner Conversion Banner */}
          <section className="rounded-3xl bg-gradient-to-br from-slate-900 via-slate-950 to-slate-900 text-white p-8 sm:p-12 shadow-xl relative overflow-hidden">
            <div className="absolute -right-16 -top-16 w-64 h-64 bg-sky-500/10 rounded-full blur-3xl pointer-events-none" />
            <div className="absolute -left-16 -bottom-16 w-64 h-64 bg-cyan-500/10 rounded-full blur-3xl pointer-events-none" />

            <div className="relative max-w-3xl space-y-6">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-sky-500/10 text-sky-400 border border-sky-500/20">
                <Shield className="w-3.5 h-3.5" />
                <span>Comprehensive Perimeter Assessment</span>
              </div>

              <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white leading-tight">
                Want to check your entire website security posture?
              </h2>

              <p className="text-sm sm:text-base text-slate-300 leading-relaxed">
                A DNS lookup only checks domain record pointers. Run SiteSecura&apos;s full automated perimeter scan to
                evaluate SSL/TLS certificates, HTTP security headers, SPF &amp; DMARC authentication, and server
                fingerprints in under 30 seconds.
              </p>

              <div className="pt-2 flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
                <Link
                  href="/tools/website-security-checker"
                  className="px-6 py-3.5 rounded-2xl bg-[#087FE8] hover:bg-sky-500 text-white font-bold text-sm shadow-lg shadow-sky-500/25 transition-all text-center inline-flex items-center justify-center gap-2"
                >
                  <span>Run Full Security Scan</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
                <Link
                  href="/resources"
                  className="px-6 py-3.5 rounded-2xl bg-slate-800 hover:bg-slate-700 text-slate-200 font-semibold text-sm border border-slate-700 transition-colors text-center"
                >
                  Explore All Resources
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
