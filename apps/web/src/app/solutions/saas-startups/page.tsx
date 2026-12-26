import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  Rocket,
  Shield,
  Layers,
  ArrowRight,
  CheckCircle2,
  AlertTriangle,
  Clock,
  Sparkles,
  ExternalLink,
  Cpu,
  Globe,
  Bell,
  Lock,
  FileText,
  Users,
  Compass,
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
    title: "Website Security Solutions for SaaS Startups | SiteSecura",
    description:
      "Defend your SaaS attack surface from launch to scale. Monitor app, docs, and API subdomains, detect posture drift, and prepare for enterprise vendor reviews.",
    path: "/solutions/saas-startups",
    preset: "monitoring",
    absoluteTitle: true,
  });
}

const SAAS_PROBLEMS = [
  {
    title: "Subdomain Attack Surface Sprawl",
    description:
      "Modern SaaS companies juggle multiple endpoints (app., api., docs., blog.) hosted across AWS, Vercel, and Cloudflare, creating inconsistent security postures.",
    icon: Globe,
  },
  {
    title: "Silent Posture Drift Between Deploys",
    description:
      "Continuous deployment pipelines can accidentally drop Content-Security-Policy headers or modify reverse proxy routing, introducing regressions without warning.",
    icon: Clock,
  },
  {
    title: "Enterprise Vendor Security Roadblocks",
    description:
      "Enterprise buyers mandate proof of TLS 1.3, strict HSTS, SPF/DMARC alignment, and secure cookie handling before approving procurement contracts.",
    icon: Shield,
  },
  {
    title: "Third-Party Script & SDK Vulnerabilities",
    description:
      "Marketing tags, customer analytics, and support widgets injected into customer applications create cross-site scripting risks if CSP directives are weak.",
    icon: Cpu,
  },
  {
    title: "Prohibitive Enterprise Scanner Costs",
    description:
      "Legacy vulnerability scanners demand $15,000+ annual contracts—draining valuable seed and Series A runway that should be spent on product velocity.",
    icon: Sparkles,
  },
  {
    title: "Catastrophic Customer Trust Loss",
    description:
      "A browser SSL warning or email spoofing incident can permanently damage brand credibility, spike customer churn, and derail ongoing fundraising rounds.",
    icon: AlertTriangle,
  },
];

const SAAS_CAPABILITIES = [
  {
    title: "Unified Multi-Subdomain Dashboard",
    description:
      "Monitor your marketing root, customer app, developer docs, and API endpoints from a single consolidated dashboard with domain grouping and sorting.",
    badge: "Multi-Domain",
    icon: Layers,
  },
  {
    title: "Continuous Posture Drift Detection",
    description:
      "Automated daily scans immediately alert engineering teams if security scores drop, certificates near expiration, or critical headers are modified.",
    badge: "Daily Monitoring",
    icon: Bell,
  },
  {
    title: "AI Security Advisor & Fix Plans",
    description:
      "Receive prioritized, context-aware remediation guidance and custom configuration snippets tailored specifically to your cloud and framework stack.",
    badge: "Pro Plan",
    icon: Sparkles,
  },
  {
    title: "Deep Scan F1–F8 Multi-Page Crawl",
    description:
      "Crawl up to 50 pages across your SaaS application to uncover broken headers, mixed content, or insecure cookie attributes deep inside sub-routes.",
    badge: "Deep Inspection",
    icon: Compass,
  },
  {
    title: "Audit & Procurement Ready Reports",
    description:
      "Export unredacted, executive-grade PDF security audits to satisfy vendor security assessments, SOC 2 compliance evidence, and insurance underwriters.",
    badge: "Audit Ready",
    icon: FileText,
  },
  {
    title: "Perimeter vs. AppSec Defense in Depth",
    description:
      "Non-intrusive external audits perfectly complement internal code scanners (SAST/DAST) by verifying edge enforcement, TLS, and public DNS hygiene.",
    badge: "Defense in Depth",
    icon: Lock,
  },
];

const SAAS_STEPS = [
  {
    step: 1,
    title: "Map Your SaaS Subdomains",
    description:
      "Add your marketing domain (example.com), customer portal (app.example.com), documentation (docs.example.com), and API gateway into SiteSecura.",
  },
  {
    step: 2,
    title: "Audit Baseline Hygiene",
    description:
      "Review automated scan results to ensure strict HSTS, valid TLS certificates, secure cookie attributes, and DMARC enforcement across all endpoints.",
  },
  {
    step: 3,
    title: "Automate Daily Monitoring",
    description:
      "Enable daily automated scans with email notifications. If a deployment introduces a header regression or score drop, our worker emails you right after the scheduled scan finishes.",
  },
  {
    step: 4,
    title: "Share Security Verification",
    description:
      "Export unredacted technical PDF reports or embed our verified security trust badge to accelerate enterprise sales cycles and demonstrate compliance.",
  },
];

const SAAS_AUDIENCES = [
  {
    title: "Seed & Series A SaaS Companies",
    description: "Build a solid security baseline early without hiring a dedicated security engineer.",
    icon: Rocket,
  },
  {
    title: "B2B Enterprise Software",
    description: "Satisfy rigorous enterprise customer vendor security questionnaires with ease.",
    icon: Shield,
  },
  {
    title: "API-First & Developer Platforms",
    description: "Verify TLS negotiation, CORS headers, and edge performance across developer endpoints.",
    icon: Cpu,
  },
  {
    title: "FinTech & HealthTech SaaS",
    description: "Maintain continuous perimeter hygiene required by SOC 2, HIPAA, and PCI benchmarks.",
    icon: Lock,
  },
  {
    title: "Product-Led Growth (PLG) Apps",
    description: "Ensure customer-facing web apps load securely with zero browser warnings.",
    icon: Sparkles,
  },
  {
    title: "Fast-Paced Micro-SaaS Founders",
    description: "Automate website security checks so you can focus 100% on product development.",
    icon: Layers,
  },
];

const SAAS_FAQS = [
  {
    question: "Can SiteSecura monitor separate subdomains like app.company.com and api.company.com?",
    answer:
      "Yes. In SiteSecura, each distinct subdomain is treated as an individual endpoint. On our Pro plan, you can monitor up to 10 subdomains (e.g., example.com, app.example.com, docs.example.com, api.example.com), and up to 100 on the Agency plan.",
  },
  {
    question: "Does SiteSecura help with SOC 2 or ISO 27001 readiness?",
    answer:
      "Yes. Auditors reviewing SOC 2 (Security Criteria CC6.6 and CC6.7) and ISO 27001 expect organizations to demonstrate continuous boundary monitoring, encryption enforcement (TLS 1.2/1.3), and external vulnerability management. SiteSecura's historical scan logs and downloadable PDF reports provide verifiable evidence for your compliance binders.",
  },
  {
    question: "How does posture drift detection work for SaaS teams?",
    answer:
      "SiteSecura establishes a baseline score for each monitored subdomain. During scheduled daily scans, if a change in DNS, TLS certificates, or security headers causes a score drop or introduces a vulnerability, SiteSecura alerts your team immediately via email with exact regression details.",
  },
  {
    question: "Can SiteSecura scan authenticated pages behind our login screen?",
    answer:
      "SiteSecura focuses on external perimeter security—evaluating public HTTP/HTTPS endpoints, login portal headers, TLS certificates, and DNS records. It does not store user credentials or bypass authentication gates, ensuring zero risk of accidental data mutation or account lockouts in production.",
  },
  {
    question: "How does SiteSecura complement our existing code scanners (SAST)?",
    answer:
      "Code scanners (like Snyk or Dependabot) check for vulnerable dependencies and syntax bugs in your Git repository. SiteSecura validates the running, public perimeter—verifying that edge CDNs, reverse proxies, and hosting platforms correctly enforce TLS cipher suites, HSTS preload, Content Security Policies, and SPF/DMARC records.",
  },
  {
    question: "What capabilities does the AI Security Advisor provide on the Pro plan?",
    answer:
      "The AI Security Advisor analyzes the specific findings on your SaaS endpoints and creates an engineered, prioritized remediation roadmap. It provides drop-in server configuration snippets for your specific cloud infrastructure (e.g., Vercel, AWS CloudFront, Cloudflare Workers, Next.js) to resolve findings in minutes.",
  },
];

export default function SaasStartupsSolutionsPage() {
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
        item: `${siteUrl}/solutions/saas-startups`,
      },
      {
        "@type": "ListItem",
        position: 3,
        name: "SaaS Startups",
        item: `${siteUrl}/solutions/saas-startups`,
      },
    ],
  };

  const faqSchema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: SAAS_FAQS.map((faq) => ({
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
            { name: "Solutions", href: "/solutions/saas-startups" },
            { name: "SaaS Startups", href: "/solutions/saas-startups" },
          ]}
        />

        {/* Hero Section */}
        <SolutionHero
          eyebrow="Solutions for SaaS Startups"
          eyebrowIcon={Rocket}
          heading="Defend Your SaaS Attack Surface from Launch to Scale"
          description="Monitor your app, marketing, documentation, and API domains in one place. Prevent security regressions between releases, detect posture drift, and prepare for enterprise vendor security reviews."
          primaryCtaLabel="Start Free SaaS Audit"
          primaryCtaHref="/register"
          secondaryCtaLabel="View Pro Features"
          secondaryCtaHref="/pricing"
          trustPills={[
            "Multi-domain coverage (app, api, docs)",
            "Continuous drift detection",
            "AI-guided remediation",
            "SOC 2 & enterprise baseline ready",
          ]}
        >
          {/* Visual Posture Drift Timeline (DEMO / SAMPLE DATA) */}
          <div className="max-w-4xl mx-auto rounded-2xl bg-white border border-slate-200 shadow-xl overflow-hidden text-left">
            <div className="px-5 py-3.5 bg-slate-900 border-b border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Rocket className="w-4 h-4 text-sky-400" />
                <span className="text-xs font-semibold text-slate-200">
                  Posture Drift & Release Timeline — app.saas.example.com
                </span>
              </div>
              <span className="text-[11px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-sky-500/20 text-sky-300 border border-sky-400/30">
                SAMPLE POSTURE TIMELINE
              </span>
            </div>

            <div className="p-6 space-y-5">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-500">Release v2.4</span>
                    <span className="text-xs font-bold text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                      Score: 94/100
                    </span>
                  </div>
                  <div className="text-xs text-slate-700">Oct 12 — Scheduled Baseline</div>
                  <p className="text-[11px] text-slate-500">All security headers and TLS 1.3 enforced. Zero drift detected.</p>
                </div>

                <div className="p-4 rounded-xl bg-amber-50/80 border border-amber-200 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-amber-800">Edge Proxy Update</span>
                    <span className="text-xs font-bold text-amber-700 bg-amber-100 px-2 py-0.5 rounded border border-amber-300">
                      Score: 71/100
                    </span>
                  </div>
                  <div className="text-xs font-semibold text-amber-900">Oct 18 — Drift Alert Triggered</div>
                  <p className="text-[11px] text-amber-800">
                    Content-Security-Policy header stripped during Cloudflare Worker deployment.
                  </p>
                </div>

                <div className="p-4 rounded-xl bg-emerald-50/80 border border-emerald-200 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-500">Remediated & Verified</span>
                    <span className="text-xs font-bold text-emerald-600 bg-emerald-100 px-2 py-0.5 rounded border border-emerald-300">
                      Score: 96/100
                    </span>
                  </div>
                  <div className="text-xs text-slate-700">Oct 19 — Rescan Passed</div>
                  <p className="text-[11px] text-slate-500">CSP restored with script nonces. Security posture restored to Excellent (Score: 96/100).</p>
                </div>
              </div>

              <div className="p-3.5 rounded-xl bg-sky-50 border border-sky-200 flex items-center justify-between text-xs text-sky-900">
                <span className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-sky-600" />
                  <strong>SiteSecura Daily Monitoring</strong> automatically caught this regression before it affected enterprise customers.
                </span>
                <Link href="/pricing" className="font-bold text-sky-700 hover:text-sky-800 underline">
                  Explore Pro Plan
                </Link>
              </div>
            </div>
          </div>
        </SolutionHero>

        {/* Problem Section */}
        <SolutionProblemSection
          eyebrow="GROWTH VULNERABILITIES"
          heading="Why Fast-Moving SaaS Teams Suffer Attack Surface Gaps"
          description="Between shipping features, managing multi-cloud deployments, and scaling customer subdomains, security hygiene often slips."
          problems={SAAS_PROBLEMS}
        />

        {/* Verified Capabilities */}
        <SolutionCapabilityGrid
          eyebrow="BUILT FOR SOFTWARE TEAMS"
          heading="Everything You Need to Safeguard Your SaaS Infrastructure"
          description="Designed to fit seamlessly into modern agile workflows with automated drift detection and instant security feedback."
          capabilities={SAAS_CAPABILITIES}
        />

        {/* Workflow */}
        <SolutionWorkflow
          eyebrow="THE SAAS SECURITY WORKFLOW"
          heading="Four Steps to Robust Attack Surface Protection"
          description="From subdomain mapping to ongoing compliance reporting."
          steps={SAAS_STEPS}
        />

        {/* Audience Section */}
        <SolutionAudienceSection
          eyebrow="SAAS CATEGORIES"
          heading="Trusted by SaaS Builders Across Stages"
          description="From pre-revenue builders to growth-stage companies closing enterprise accounts."
          audiences={SAAS_AUDIENCES}
        />

        {/* Plan Recommendation Spotlight */}
        <section className="py-14 sm:py-20 bg-white border-b border-slate-200">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
            <span className="text-xs font-bold uppercase tracking-wider text-sky-700 bg-sky-100 px-3 py-1 rounded-full">
              Recommended Plan for SaaS Teams
            </span>
            <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
              The SiteSecura Pro Plan
            </h2>
            <p className="text-sm sm:text-base text-slate-600 max-w-2xl mx-auto leading-relaxed">
              Equip your startup with continuous daily monitoring for up to 10 subdomains, Deep Scan F1–F8, and AI-powered fix roadmaps.
            </p>

            <div className="p-8 rounded-2xl bg-gradient-to-b from-slate-900 to-slate-950 text-white shadow-xl text-left max-w-2xl mx-auto border border-slate-800 space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h3 className="text-2xl font-extrabold text-white">Pro Plan</h3>
                  <p className="text-xs text-slate-400 mt-1">Recommended for growing SaaS products and tech teams</p>
                </div>
                <div className="text-right">
                  <div className="text-2xl sm:text-3xl font-black text-sky-400">
                    $49 <span className="text-xs sm:text-sm font-normal text-slate-400">/mo or ₹3,999 /mo</span>
                  </div>
                  <div className="text-[11px] text-emerald-400 font-semibold">Annual discount: $490/yr or ₹39,990/yr</div>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-4 border-t border-slate-800 text-xs sm:text-sm text-slate-200">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Up to 10 Subdomains</strong> monitored</span>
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
                  <span><strong>AI Security Advisor</strong> fix roadmaps</span>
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
                  <span>Select Pro Plan</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
                <Link
                  href="/pricing"
                  className="text-xs text-sky-400 hover:text-sky-300 font-semibold inline-flex items-center gap-1"
                >
                  Compare plan tiers <ExternalLink className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* FAQs */}
        <SolutionFaqAccordion
          eyebrow="SAAS SECURITY FAQS"
          heading="Frequently Asked Questions by SaaS Founders & CTOs"
          faqs={SAAS_FAQS}
        />

        {/* Related Tools, Features & Guides */}
        <SolutionRelatedResources
          heading="AppSec Tools, Features & Guides for SaaS Teams"
          description="Standardize browser protections, detect post-deploy regressions, and document passive security posture across domains."
          items={[
            {
              category: "Tool",
              title: "Website Security Checker",
              description: "Audit production marketing and application domains across SSL, headers, cookies, and DNS.",
              href: "/tools/website-security-checker",
            },
            {
              category: "Tool",
              title: "CSP Policy Analyzer",
              description: "Validate Content-Security-Policy rules against W3C Level 3 checks safely.",
              href: "/tools/csp-policy-analyzer",
            },
            {
              category: "Feature",
              title: "Instant Change Notifications",
              description: "Catch accidental header drops or DNS modifications immediately after deployments.",
              href: "/features/change-notifications",
            },
            {
              category: "Feature",
              title: "AI Security Advisor",
              description: "Generate prioritized remediation context for findings identified on public endpoints.",
              href: "/features/ai-security-advisor",
            },
            {
              category: "Documentation",
              title: "Content Security Policy (CSP) Docs",
              description: "Detailed technical reference on CSP directives and injection mitigation.",
              href: "/docs/security-checks/content-security-policy",
            },
            {
              category: "Guide",
              title: "SiteSecura Security & Methodology",
              description: "Review how passive external inspection works without affecting customer traffic.",
              href: "/security",
            },
          ]}
        />

        {/* Final CTA */}
        <SolutionFinalCta
          heading="Protect Your SaaS Attack Surface Today"
          description="Start monitoring your application and API subdomains with SiteSecura's automated perimeter scanner."
          buttonLabel="Start Free SaaS Audit"
          buttonHref="/register"
          secondaryLabel="Compare Plans"
          secondaryHref="/pricing"
        />
      </main>

      <Footer />
    </div>
  );
}
