import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  Briefcase,
  Shield,
  Layers,
  Users,
  FileText,
  Clock,
  Sparkles,
  ArrowRight,
  CheckCircle2,
  AlertTriangle,
  Building,
  RefreshCw,
  ExternalLink,
  Lock,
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
    title: "Website Security Solutions for Digital Agencies | SiteSecura",
    description:
      "Scale client security management with SiteSecura. Monitor up to 100 client domains, automate perimeter audits, and deliver branded white-label PDF security reports.",
    path: "/solutions/agencies",
    preset: "agency",
    absoluteTitle: true,
  });
}

const AGENCY_PROBLEMS = [
  {
    title: "Unmanaged Client Security Blind Spots",
    description:
      "Clients often assume their web agency is actively monitoring security, but manual audits across dozens of sites are rarely performed until a breach, warning, or outage occurs.",
    icon: AlertTriangle,
  },
  {
    title: "Billable Hours Lost to Manual Checking",
    description:
      "Manually verifying SSL certificates, cipher suites, HTTP headers, and SPF/DMARC records for every client site consumes valuable senior developer hours each month.",
    icon: Clock,
  },
  {
    title: "Difficulty Communicating Technical Risk",
    description:
      "Explaining CSP directives, HSTS preload, or DNS records to non-technical stakeholders is frustrating and often fails to justify necessary security maintenance work.",
    icon: FileText,
  },
  {
    title: "Silent Posture Drift After Handoff",
    description:
      "Client marketing teams installing tags, third-party scripts, or DNS changes can silently degrade security headers or break email authentication without warning.",
    icon: RefreshCw,
  },
  {
    title: "Justifying Monthly Retainer Value",
    description:
      "Clients regularly question maintenance retainers when everything appears to be running smoothly. Proving ongoing value requires concrete, tangible security deliverables.",
    icon: Sparkles,
  },
  {
    title: "Multi-Domain Operational Chaos",
    description:
      "Tracking dozens of client websites across fragmented tools leads to missed certificate renewals, stale DNS records, and unmonitored configuration drift.",
    icon: Layers,
  },
];

const AGENCY_CAPABILITIES = [
  {
    title: "Central Multi-Site Portfolio Dashboard",
    description:
      "Manage up to 100 client websites from a single consolidated dashboard. Sort by security score, filter by critical findings, and spot regressions across your entire portfolio instantly.",
    badge: "Agency Plan",
    icon: Layers,
  },
  {
    title: "Automated Continuous Monitoring",
    description:
      "Schedule daily or weekly automated perimeter scans. Receive instant email alerts when SSL certificates near expiration or security headers are inadvertently removed.",
    badge: "Automated",
    icon: Clock,
  },
  {
    title: "Custom White-Label PDF Reports",
    description:
      "Export executive-grade security audit reports customized with your agency logo, primary brand color, and agency footer text. Deliver tangible value to clients every month.",
    badge: "Branded Deliverable",
    icon: FileText,
  },
  {
    title: "Team Collaboration & 15 Seats",
    description:
      "Equip your developers, account managers, and DevOps leads with individual accounts. Up to 15 team member seats on the Agency plan ensure smooth collaboration.",
    badge: "15 Team Seats",
    icon: Users,
  },
  {
    title: "Actionable Developer Remediation",
    description:
      "Each finding includes exact server configuration snippets for Nginx, Apache, Cloudflare, and Next.js, allowing your engineering team to resolve issues rapidly.",
    badge: "Zero Guesswork",
    icon: Shield,
  },
  {
    title: "Non-Intrusive External Scanning",
    description:
      "Audits test public endpoints, HTTP responses, TLS handshakes, and DNS records externally. No software, WordPress plugins, or server agents are required on client servers.",
    badge: "Safe & Zero-Install",
    icon: Lock,
  },
];

const AGENCY_STEPS = [
  {
    step: 1,
    title: "Onboard Client Domains",
    description:
      "Add client domains individually or upload entire rosters via CSV. Oversee your complete client portfolio from a unified dashboard.",
  },
  {
    step: 2,
    title: "Run Automated Perimeter Audits",
    description:
      "SiteSecura tests SSL/TLS certificates, security headers, DNS authentication, cookies, and server disclosures non-intrusively in seconds.",
  },
  {
    step: 3,
    title: "Prioritize & Resolve Findings",
    description:
      "Use deterministic scores and AI-assisted remediation recommendations to resolve critical vulnerabilities before deploying or during monthly maintenance.",
  },
  {
    step: 4,
    title: "Export & Share Branded Reports",
    description:
      "Download custom white-label PDF reports with your agency logo and primary colors to present to clients during reviews or retainer updates.",
  },
];

const AGENCY_AUDIENCES = [
  {
    title: "Web Design & Development Agencies",
    description: "Verify security baseline before launching client sites and deliver professional audit reports.",
    icon: Briefcase,
  },
  {
    title: "WordPress & CMS Specialists",
    description: "Monitor client sites for header regressions, plugin security leaks, and SSL renewals.",
    icon: Layers,
  },
  {
    title: "Managed Service Providers (MSPs)",
    description: "Offer continuous website security posture monitoring alongside IT infrastructure contracts.",
    icon: Building,
  },
  {
    title: "SEO & Digital Marketing Agencies",
    description: "Ensure HTTPS, canonical redirection, and security headers meet modern search engine benchmarks.",
    icon: Sparkles,
  },
  {
    title: "Freelance Developers & Consultants",
    description: "Deliver enterprise-grade security audits to clients without paying for complex enterprise scanners.",
    icon: Shield,
  },
  {
    title: "E-Commerce Support Teams",
    description: "Safeguard client online stores against clickjacking, expired certificates, and email spoofing.",
    icon: Lock,
  },
];

const AGENCY_FAQS = [
  {
    question: "Can I put my agency's logo and brand colors on the security reports?",
    answer:
      "Yes. The Agency plan includes full white-label report customization. You can upload your agency logo, set your primary brand hex color for accents and cover pages, customize the footer text, and display running headers on multi-page reports with zero SiteSecura branding.",
  },
  {
    question: "Does SiteSecura require installing plugins or agents on client websites?",
    answer:
      "No. SiteSecura performs external, non-intrusive perimeter audits by analyzing public HTTP response headers, TLS handshake parameters, DNS records, and server disclosures. There is zero code to install, no WordPress plugin required, and zero risk of breaking client websites or slowing down server performance.",
  },
  {
    question: "How many client websites can I manage under the Agency plan?",
    answer:
      "The Agency plan supports up to 100 websites and 3,000 scans per month. You can manage your entire domain roster from a unified dashboard, run bulk scans, and invite up to 15 team members to collaborate inside your agency workspace.",
  },
  {
    question: "Can I use SiteSecura security reports during sales pitches to win new clients?",
    answer:
      "Yes. Running an external audit on a prospective client's domain is one of the most effective ways for agencies to demonstrate expertise. The generated report clearly highlights security gaps—such as missing CSP, expired certificates, or exposed server tokens—making it easy to propose remediation retainers.",
  },
  {
    question: "How do automated monitoring and alerts work for client sites?",
    answer:
      "You can configure automated daily or weekly monitoring for client websites. If a security score drops significantly, an SSL certificate is within 30 days of expiration, or critical headers are modified, SiteSecura sends automated email notifications so your team can intervene immediately.",
  },
  {
    question: "What is the difference between SiteSecura and penetration testing tools?",
    answer:
      "SiteSecura is an external security posture and configuration auditor designed for ongoing hygiene, compliance benchmarks, and client reporting. It does not perform invasive vulnerability exploits, SQL injection attempts, or denial-of-service tests, making it 100% safe to run continuously across all client environments.",
  },
];

export default function AgencySolutionsPage() {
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
        item: `${siteUrl}/solutions/agencies`,
      },
      {
        "@type": "ListItem",
        position: 3,
        name: "Digital Agencies",
        item: `${siteUrl}/solutions/agencies`,
      },
    ],
  };

  const faqSchema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: AGENCY_FAQS.map((faq) => ({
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
            { name: "Solutions", href: "/solutions/agencies" },
            { name: "Digital Agencies", href: "/solutions/agencies" },
          ]}
        />

        {/* Hero Section */}
        <SolutionHero
          eyebrow="Solutions for Digital Agencies & Dev Shops"
          eyebrowIcon={Briefcase}
          heading="Deliver Continuous Website Security for All Your Client Sites"
          description="Manage up to 100 client domains from a single dashboard. Automate non-intrusive perimeter audits, track configuration drift, and deliver executive-grade white-label PDF reports branded with your agency logo and custom colors."
          primaryCtaLabel="Start Free Agency Assessment"
          primaryCtaHref="/register"
          secondaryCtaLabel="View White-Label Reports"
          secondaryCtaHref="/features/white-label-branding"
          trustPills={[
            "Up to 100 client sites",
            "Custom white-label branding",
            "Non-intrusive perimeter scans",
            "15 Team member seats",
          ]}
        >
          {/* Interactive Multi-Client Portfolio Preview (DEMO / SAMPLE DATA) */}
          <div className="max-w-4xl mx-auto rounded-2xl bg-white border border-slate-200 shadow-xl overflow-hidden text-left">
            <div className="px-5 py-4 bg-slate-900 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-3 h-3 rounded-full bg-rose-500" />
                <div className="w-3 h-3 rounded-full bg-amber-500" />
                <div className="w-3 h-3 rounded-full bg-emerald-500" />
                <span className="text-xs font-mono font-medium text-slate-300 ml-2">
                  portfolio.example.com — Multi-Client Overview
                </span>
              </div>
              <span className="text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-sky-500/20 text-sky-300 border border-sky-400/30">
                SAMPLE CLIENT PORTFOLIO — INTERACTIVE DEMO
              </span>
            </div>

            <div className="p-4 sm:p-6 overflow-x-auto">
              <table className="w-full text-left text-xs sm:text-sm">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500 text-[11px] uppercase tracking-wider">
                    <th className="pb-3 font-semibold">Client Domain</th>
                    <th className="pb-3 font-semibold">Security Score</th>
                    <th className="pb-3 font-semibold">Risk Level</th>
                    <th className="pb-3 font-semibold">Status / Alert</th>
                    <th className="pb-3 font-semibold text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-700">
                  <tr className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 font-bold text-slate-900 flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full bg-emerald-500 shrink-0" />
                      client-alpha.example.com
                    </td>
                    <td className="py-3">
                      <span className="font-bold text-emerald-700">94 / 100</span>
                    </td>
                    <td className="py-3">
                      <span className="px-2 py-0.5 rounded font-semibold text-xs bg-emerald-100 text-emerald-800">
                        Excellent
                      </span>
                    </td>
                    <td className="py-3 text-slate-500 text-xs">
                      All checks passing • TLS 1.3
                    </td>
                    <td className="py-3 text-right">
                      <span className="text-xs font-semibold text-sky-700 hover:text-sky-800 cursor-pointer">
                        Export PDF
                      </span>
                    </td>
                  </tr>

                  <tr className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 font-bold text-slate-900 flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full bg-amber-500 shrink-0" />
                      client-beta.example.org
                    </td>
                    <td className="py-3">
                      <span className="font-bold text-amber-700">72 / 100</span>
                    </td>
                    <td className="py-3">
                      <span className="px-2 py-0.5 rounded font-semibold text-xs bg-amber-100 text-amber-800">
                        Medium
                      </span>
                    </td>
                    <td className="py-3 text-amber-700 text-xs font-medium">
                      SSL Certificate expires in 8 days
                    </td>
                    <td className="py-3 text-right">
                      <span className="text-xs font-semibold text-sky-700 hover:text-sky-800 cursor-pointer">
                        Export PDF
                      </span>
                    </td>
                  </tr>

                  <tr className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 font-bold text-slate-900 flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full bg-sky-500 shrink-0" />
                      client-gamma.example.net
                    </td>
                    <td className="py-3">
                      <span className="font-bold text-sky-700">88 / 100</span>
                    </td>
                    <td className="py-3">
                      <span className="px-2 py-0.5 rounded font-semibold text-xs bg-sky-100 text-sky-800">
                        Good
                      </span>
                    </td>
                    <td className="py-3 text-slate-500 text-xs">
                      Missing Content-Security-Policy
                    </td>
                    <td className="py-3 text-right">
                      <span className="text-xs font-semibold text-sky-700 hover:text-sky-800 cursor-pointer">
                        Export PDF
                      </span>
                    </td>
                  </tr>

                  <tr className="hover:bg-slate-50/70 transition-colors">
                    <td className="py-3 font-bold text-slate-900 flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full bg-rose-500 shrink-0" />
                      client-delta.example.com
                    </td>
                    <td className="py-3">
                      <span className="font-bold text-rose-700">61 / 100</span>
                    </td>
                    <td className="py-3">
                      <span className="px-2 py-0.5 rounded font-semibold text-xs bg-rose-100 text-rose-800">
                        Medium Risk
                      </span>
                    </td>
                    <td className="py-3 text-rose-700 text-xs font-medium">
                      DMARC policy p=none & X-Frame-Options missing
                    </td>
                    <td className="py-3 text-right">
                      <span className="text-xs font-semibold text-sky-700 hover:text-sky-800 cursor-pointer">
                        Export PDF
                      </span>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div className="px-5 py-3 bg-slate-50 border-t border-slate-200 flex flex-wrap items-center justify-between text-xs text-slate-500">
              <span>Showing 4 of 28 monitored client domains</span>
              <Link
                href="/features/white-label-branding"
                className="font-bold text-sky-700 hover:text-sky-800 inline-flex items-center gap-1"
              >
                Learn more about custom white-label reports <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>
        </SolutionHero>

        {/* Problem Section */}
        <SolutionProblemSection
          eyebrow="THE AGENCY CHALLENGE"
          heading="Why Managing Client Website Security is Broken"
          description="Web agencies are expected to ensure client sites stay secure, yet manual audits don't scale and technical explanations rarely resonate with business clients."
          problems={AGENCY_PROBLEMS}
        />

        {/* Verified Capabilities */}
        <SolutionCapabilityGrid
          eyebrow="VERIFIED AGENCY CAPABILITIES"
          heading="Everything Your Agency Needs to Protect Client Portfolios"
          description="Built specifically for digital agencies, MSPs, and development studios managing multiple web applications."
          capabilities={AGENCY_CAPABILITIES}
        />

        {/* Workflow */}
        <SolutionWorkflow
          eyebrow="THE AGENCY WORKFLOW"
          heading="From Onboarding to Monthly Branded Retainer Reports"
          description="A streamlined four-step process that turns website security auditing into an automated revenue-generating service."
          steps={AGENCY_STEPS}
        />

        {/* Cross-Link Callout to White-Label Feature */}
        <section className="py-12 bg-white border-b border-slate-200">
          <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="p-6 sm:p-8 rounded-2xl bg-gradient-to-br from-sky-50 via-white to-indigo-50/40 border border-sky-200/80 shadow-sm flex flex-col md:flex-row items-center justify-between gap-6">
              <div className="space-y-2 text-left">
                <span className="text-xs font-bold uppercase tracking-wider text-sky-700 bg-sky-100 px-3 py-1 rounded-full">
                  Agency Exclusive Feature
                </span>
                <h3 className="text-xl sm:text-2xl font-extrabold text-slate-900">
                  Ready to Deliver Custom White-Label PDF Reports?
                </h3>
                <p className="text-sm text-slate-600 max-w-xl leading-relaxed">
                  Upload your agency logo, set your primary brand colors, and configure running headers.
                  Provide clients with professional security deliverables that showcase your ongoing value.
                </p>
              </div>
              <div className="shrink-0">
                <Link
                  href="/features/white-label-branding"
                  className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-bold text-sm text-white bg-sky-700 hover:bg-sky-600 shadow-md shadow-sky-600/20 transition-all"
                >
                  <span>Explore White-Label Feature</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* Audience Section */}
        <SolutionAudienceSection
          eyebrow="WHO WE SERVE"
          heading="Built for Modern Web Agencies & Technical Consultancies"
          description="Whether you run a boutique design shop, an enterprise development agency, or an IT managed service firm."
          audiences={AGENCY_AUDIENCES}
        />

        {/* Plan Recommendation Spotlight */}
        <section className="py-14 sm:py-20 bg-white border-b border-slate-200">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
            <span className="text-xs font-bold uppercase tracking-wider text-sky-700 bg-sky-100 px-3 py-1 rounded-full">
              Recommended Plan for Agencies
            </span>
            <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
              The SiteSecura Agency Plan
            </h2>
            <p className="text-sm sm:text-base text-slate-600 max-w-2xl mx-auto leading-relaxed">
              Designed specifically for multi-client workflows with high scan volumes, team member seats, and complete white-label branding.
            </p>

            <div className="p-8 rounded-2xl bg-gradient-to-b from-slate-900 to-slate-950 text-white shadow-xl text-left max-w-2xl mx-auto border border-slate-800 space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h3 className="text-2xl font-extrabold text-white">Agency Plan</h3>
                  <p className="text-xs text-slate-400 mt-1">For web agencies, dev shops, and MSPs</p>
                </div>
                <div className="text-right">
                  <div className="text-3xl font-black text-sky-400">$99<span className="text-sm font-normal text-slate-400"> /month</span></div>
                  <div className="text-[11px] text-slate-400">or ₹7,999 /mo • $990 billed annually</div>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-4 border-t border-slate-800 text-xs sm:text-sm text-slate-200">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Up to 100 Websites</strong> monitored</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>3,000 Scans</strong> per month</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>15 Team Member Seats</strong></span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Full White-Label PDF Reports</strong></span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Multi-Domain Portfolio Dashboard</strong></span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>365-Day History Retention</strong></span>
                </div>
              </div>

              <div className="pt-4 flex flex-col sm:flex-row items-center justify-between gap-4">
                <Link
                  href="/pricing"
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-bold text-sm text-white bg-sky-700 hover:bg-sky-600 shadow-md shadow-sky-600/30 transition-all"
                >
                  <span>Select Agency Plan</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
                <Link
                  href="/features/white-label-branding"
                  className="text-xs text-sky-400 hover:text-sky-300 font-semibold inline-flex items-center gap-1"
                >
                  Review White-Label PDF features <ExternalLink className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* FAQs */}
        <SolutionFaqAccordion
          eyebrow="AGENCY FREQUENTLY ASKED QUESTIONS"
          heading="Everything Agencies Need to Know About SiteSecura"
          faqs={AGENCY_FAQS}
        />

        {/* Related Agency Capabilities & Docs */}
        <SolutionRelatedResources
          heading="Agency Portfolio & Client Reporting Capabilities"
          description="Scale multi-client onboarding, organized folder grouping, branded PDF audits, and scheduled monitoring."
          items={[
            {
              category: "Feature",
              title: "Client Grouping & Portfolio Folders",
              description: "Isolate scan histories and status tracking cleanly per retainer client.",
              href: "/features/client-portfolio-management",
            },
            {
              category: "Feature",
              title: "CSV Bulk Website Import",
              description: "Onboard lists of client domains together instead of adding domains one by one.",
              href: "/features/bulk-website-import",
            },
            {
              category: "Feature",
              title: "Bulk CSV Export",
              description: "Export multi-domain posture findings and numerical scores into spreadsheets.",
              href: "/features/bulk-csv-export",
            },
            {
              category: "Feature",
              title: "Executive PDF Security Reports",
              description: "Generate structured audit reports ready for client review.",
              href: "/features/pdf-security-reports",
            },
            {
              category: "Feature",
              title: "Dedicated Agency Support",
              description: "Direct agency onboarding and team role setup assistance.",
              href: "/features/agency-support",
            },
            {
              category: "Documentation",
              title: "Agency White-Labeling & Roles Docs",
              description: "Configure custom logos, brand colors, and team seat permissions.",
              href: "/docs/agency/team-roles-and-whitelabeling",
            },
          ]}
        />

        {/* Final CTA */}
        <SolutionFinalCta
          heading="Start Protecting Your Client Portfolio Today"
          description="Join web agencies and dev shops who rely on SiteSecura for automated external security auditing and branded client reporting."
          buttonLabel="Start Free Assessment"
          buttonHref="/register"
          secondaryLabel="Compare All Plans"
          secondaryHref="/pricing"
        />
      </main>

      <Footer />
    </div>
  );
}
