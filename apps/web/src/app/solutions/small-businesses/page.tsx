import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  Building2,
  Shield,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  ExternalLink,
  Lock,
  Globe,
  Bell,
  Sparkles,
  HelpCircle,
  FileText,
  BadgeCheck,
  HeartHandshake,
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
    title: "Website Security Solutions for Small Businesses | SiteSecura",
    description:
      "Simple, automated website security for small business owners. Check your security score, avoid 'Not Secure' browser warnings, and get plain-English fix guidance.",
    path: "/solutions/small-businesses",
    preset: "default",
    absoluteTitle: true,
  });
}

const SMALL_BIZ_PROBLEMS = [
  {
    title: "Terrifying 'Not Secure' Browser Warnings",
    description:
      "When SSL certificates lapse or HTTPS is misconfigured, modern browsers display prominent security warnings that erode visitor confidence and interrupt enquiries.",
    icon: AlertTriangle,
  },
  {
    title: "Overwhelming Technical Cybersecurity Jargon",
    description:
      "Small business owners are bombarded with confusing acronyms like CSP, HSTS, DMARC, and DKIM without understanding what they actually mean or how to fix them.",
    icon: HelpCircle,
  },
  {
    title: "Email Spoofing & Phishing Impersonation",
    description:
      "Without proper domain email authentication (SPF & DMARC), scammers can forge your business domain to send fraudulent invoices directly to your clients.",
    icon: Globe,
  },
  {
    title: "Sudden Unexpected Website Outages",
    description:
      "Hosting providers and registrars don't always notify you in time when security certificates or DNS records expire, causing emergency downtime during business hours.",
    icon: Bell,
  },
  {
    title: "Expensive Cybersecurity Consultant Rates",
    description:
      "Traditional cybersecurity audits cost thousands of dollars—far outside the budget of most independent businesses, local service providers, and solo founders.",
    icon: HeartHandshake,
  },
  {
    title: "Search Engine Ranking Penalties",
    description:
      "Major search engines explicitly penalize websites with outdated SSL certificates, broken HTTPS redirections, and insecure security configurations.",
    icon: Sparkles,
  },
];

const SMALL_BIZ_CAPABILITIES = [
  {
    title: "Simple 0–100 Security Health Score",
    description:
      "Understand your website's security status in seconds. An intuitive 0–100 numerical score and clear risk status show exactly where your site stands.",
    badge: "Easy to Read",
    icon: Shield,
  },
  {
    title: "Plain-English Action Items",
    description:
      "No confusing technical jargon. We translate complex security checks into simple steps you or your web designer can follow in WordPress, Squarespace, or cPanel.",
    badge: "Jargon-Free",
    icon: FileText,
  },
  {
    title: "Proactive SSL Expiration Alerts",
    description:
      "Receive automatic email warnings 30, 14, and 7 days before your SSL certificate expires so you have ample time to renew before your website goes down.",
    badge: "Prevent Outages",
    icon: Bell,
  },
  {
    title: "Email Spoofing Defense Check",
    description:
      "Ensure your domain has active SPF and DMARC records so scammers cannot impersonate your business email or trick your customers with fake invoices.",
    badge: "Email Safety",
    icon: Globe,
  },
  {
    title: "SiteSecura Verified Trust Badge",
    description:
      "Showcase an official SiteSecura Verified trust badge on your website footer or checkout page to demonstrate your commitment to visitor safety.",
    badge: "Customer Trust",
    icon: BadgeCheck,
  },
  {
    title: "Affordable Basic Plan at $9/Month",
    description:
      "Get automated weekly monitoring, instant email alerts, and full downloadable reports for up to 2 business websites for less than the cost of a lunch.",
    badge: "From $9/mo",
    icon: Sparkles,
  },
];

const SMALL_BIZ_STEPS = [
  {
    step: 1,
    title: "Enter Your Website URL",
    description:
      "Type in your website address. There are zero software plugins to install, no passwords required, and no technical setup needed.",
  },
  {
    step: 2,
    title: "Get Your Instant Security Score",
    description:
      "In less than 15 seconds, SiteSecura checks your SSL certificate, email authentication, security headers, and browser safety configurations.",
  },
  {
    step: 3,
    title: "Review Plain-English Recommendations",
    description:
      "Follow step-by-step guidance to fix any issues yourself or forward the clean PDF checklist directly to your web developer or hosting support.",
  },
  {
    step: 4,
    title: "Turn On Automatic Monitoring",
    description:
      "Activate weekly automated scans so SiteSecura continually watches your website and notifies you immediately if anything needs attention.",
  },
];

const SMALL_BIZ_AUDIENCES = [
  {
    title: "Local Professional Services",
    description: "Law firms, accounting practices, medical clinics, and financial consultants.",
    icon: Building2,
  },
  {
    title: "Independent Retail & Storefronts",
    description: "Local boutiques, restaurants, specialty shops, and service contractors.",
    icon: HeartHandshake,
  },
  {
    title: "Freelancers & Solo Consultants",
    description: "Independent designers, marketing consultants, architects, and coaches.",
    icon: Sparkles,
  },
  {
    title: "Nonprofits & Community Organizations",
    description: "Charities, religious institutions, associations, and civic organizations.",
    icon: Shield,
  },
  {
    title: "Real Estate & Property Agencies",
    description: "Brokers, property management firms, and residential listing websites.",
    icon: Globe,
  },
  {
    title: "Early-Stage Solo Founders",
    description: "Entrepreneurs launching initial websites on WordPress, Webflow, or Squarespace.",
    icon: Lock,
  },
];

const SMALL_BIZ_FAQS = [
  {
    question: "Do I need coding or cybersecurity skills to use SiteSecura?",
    answer:
      "Not at all. SiteSecura was specifically designed to be accessible to business owners without technical backgrounds. All findings are presented with clear 0–100 scores, green/amber/red indicators, and plain-English explanations that tell you exactly what is wrong and how to fix it.",
  },
  {
    question: "Why does my website need security if I do not sell products online?",
    answer:
      "Even non-transactional websites need security. Without proper SSL encryption, modern browsers flag your site as 'Not Secure', scaring away potential clients. Furthermore, without SPF and DMARC email authentication, criminals can forge your domain name to send phishing emails impersonating your business.",
  },
  {
    question: "Does SiteSecura slow down my website or affect visitors?",
    answer:
      "No. SiteSecura performs an external inspection of your public website headers and certificates. It does not install any code, plugins, or scripts on your server and has zero impact on your website loading speed or visitor experience.",
  },
  {
    question: "What is the difference between my web hosting security and SiteSecura?",
    answer:
      "Web hosts manage server hardware and basic infrastructure, but they rarely configure your domain's HTTP security headers, monitor your SSL certificate expiration dates proactively, or verify your email authentication records. SiteSecura monitors your complete external security posture from the visitor's perspective.",
  },
  {
    question: "Can I show a security badge on my website to build customer trust?",
    answer:
      "Yes. Basic, Pro, and Agency plan subscribers can display an official SiteSecura Verified trust badge on their website. The badge signals to prospective customers and clients that your site is actively monitored for encryption and hygiene.",
  },
  {
    question: "How do I fix issues that SiteSecura finds?",
    answer:
      "Every finding in SiteSecura comes with actionable fix steps. For common platforms like WordPress, Shopify, Squarespace, and Wix, we explain which settings to toggle or which DNS records to add. If you have a webmaster, you can simply export a clean PDF report and hand it to them.",
  },
];

export default function SmallBusinessSolutionsPage() {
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
        item: `${siteUrl}/solutions/small-businesses`,
      },
      {
        "@type": "ListItem",
        position: 3,
        name: "Small Businesses",
        item: `${siteUrl}/solutions/small-businesses`,
      },
    ],
  };

  const faqSchema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: SMALL_BIZ_FAQS.map((faq) => ({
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
            { name: "Solutions", href: "/solutions/small-businesses" },
            { name: "Small Businesses", href: "/solutions/small-businesses" },
          ]}
        />

        {/* Hero Section */}
        <SolutionHero
          eyebrow="Solutions for Small Businesses"
          eyebrowIcon={Building2}
          heading="Simple, Reliable Website Security for Small Business Owners"
          description="Protect your business website, build customer trust, and avoid browser warnings without hiring expensive security consultants. SiteSecura scans your site automatically and explains every fix in plain English."
          primaryCtaLabel="Scan Your Website Free"
          primaryCtaHref="/"
          secondaryCtaLabel="Explore Basic Plan"
          secondaryCtaHref="/pricing"
          trustPills={[
            "No technical expertise required",
            "Free instant scan",
            "Plain-English explanations",
            "No credit card needed",
          ]}
        >
          {/* Visual Score Preview (DEMO / SAMPLE DATA) */}
          <div className="max-w-3xl mx-auto rounded-2xl bg-white border border-slate-200 shadow-xl overflow-hidden text-left">
            <div className="px-5 py-3.5 bg-slate-900 border-b border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Shield className="w-4 h-4 text-emerald-400" />
                <span className="text-xs font-semibold text-slate-200">
                  Sample Business Audit — business.example.com
                </span>
              </div>
              <span className="text-[11px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-400/30">
                SAMPLE HEALTH SCORECARD
              </span>
            </div>

            <div className="p-6 sm:p-8 space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-6 pb-6 border-b border-slate-100">
                <div className="flex items-center gap-5">
                  <div className="w-20 h-20 rounded-2xl bg-emerald-50 border-2 border-emerald-500/30 flex flex-col items-center justify-center text-center">
                    <span className="text-2xl font-black text-emerald-600">84</span>
                    <span className="text-[10px] font-bold text-emerald-700 uppercase">Good (84/100)</span>
                  </div>
                  <div>
                    <h2 className="text-lg font-bold text-slate-900">Good Website Security Posture</h2>
                    <p className="text-xs text-slate-500 mt-0.5">
                      SSL encryption active • HTTPS enforced • 2 recommendations
                    </p>
                  </div>
                </div>

                <div className="flex sm:flex-col items-center sm:items-end justify-between sm:justify-center text-xs text-slate-500">
                  <span>SSL Expiry: <strong>142 days remaining</strong></span>
                  <span className="text-emerald-600 font-semibold mt-1">Status: Protected</span>
                </div>
              </div>

              {/* Actionable plain english items */}
              <div className="space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Plain-English Action Checklist
                </h3>

                <div className="p-3.5 rounded-xl bg-emerald-50/60 border border-emerald-200/60 flex items-start gap-3">
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 shrink-0 mt-0.5" />
                  <div>
                    <div className="text-xs sm:text-sm font-bold text-slate-900">
                      SSL Certificate is Active & Trusted
                    </div>
                    <div className="text-xs text-slate-600 mt-0.5">
                      Your website uses modern TLS 1.3 encryption. Browsers show the secure padlock icon to all visitors.
                    </div>
                  </div>
                </div>

                <div className="p-3.5 rounded-xl bg-amber-50/70 border border-amber-200/70 flex items-start gap-3">
                  <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
                  <div>
                    <div className="text-xs sm:text-sm font-bold text-slate-900">
                      Email Spoofing Protection (DMARC) is Missing
                    </div>
                    <div className="text-xs text-slate-600 mt-0.5">
                      Without a DMARC policy, scammers can send emails pretending to come from your domain. Adding one TXT record in your domain manager fixes this.
                    </div>
                  </div>
                </div>

                <div className="p-3.5 rounded-xl bg-sky-50/60 border border-sky-200/60 flex items-start gap-3">
                  <CheckCircle2 className="w-5 h-5 text-sky-600 shrink-0 mt-0.5" />
                  <div>
                    <div className="text-xs sm:text-sm font-bold text-slate-900">
                      Clickjacking Protection (X-Frame-Options) Enabled
                    </div>
                    <div className="text-xs text-slate-600 mt-0.5">
                      Third-party websites cannot invisibly embed your appointment booking form to hijack user clicks.
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </SolutionHero>

        {/* Problem Section */}
        <SolutionProblemSection
          eyebrow="WHY IT MATTERS"
          heading="The Real Risks Small Businesses Face Online"
          description="You don't need to be a Fortune 500 company to be targeted. Small business websites are frequent victims of certificate expirations and email impersonation."
          problems={SMALL_BIZ_PROBLEMS}
        />

        {/* Verified Capabilities */}
        <SolutionCapabilityGrid
          eyebrow="SECURITY MADE SIMPLE"
          heading="Everything You Need to Keep Your Website Safe"
          description="Powerful security monitoring packaged into a clean, easy-to-use tool built for everyday business owners."
          capabilities={SMALL_BIZ_CAPABILITIES}
        />

        {/* Workflow */}
        <SolutionWorkflow
          eyebrow="HOW IT WORKS"
          heading="Get Protected in Four Easy Steps"
          description="No coding required. Go from unmonitored to completely covered in under five minutes."
          steps={SMALL_BIZ_STEPS}
        />

        {/* Audience Section */}
        <SolutionAudienceSection
          eyebrow="WHO WE HELP"
          heading="Tailored for Every Type of Small Business"
          description="From solo practitioners to local storefronts, SiteSecura protects businesses across all industries."
          audiences={SMALL_BIZ_AUDIENCES}
        />

        {/* Plan Recommendation Spotlight */}
        <section className="py-14 sm:py-20 bg-white border-b border-slate-200">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6">
            <span className="text-xs font-bold uppercase tracking-wider text-sky-700 bg-sky-100 px-3 py-1 rounded-full">
              Recommended Plan for Small Business
            </span>
            <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
              The SiteSecura Basic Plan
            </h2>
            <p className="text-sm sm:text-base text-slate-600 max-w-2xl mx-auto leading-relaxed">
              Automate weekly monitoring for up to 2 websites with timely alerts and full PDF reporting for just $9/month.
            </p>

            <div className="p-8 rounded-2xl bg-gradient-to-b from-slate-900 to-slate-950 text-white shadow-xl text-left max-w-2xl mx-auto border border-slate-800 space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h3 className="text-2xl font-extrabold text-white">Basic Plan</h3>
                  <p className="text-xs text-slate-400 mt-1">Ideal for small businesses and website owners</p>
                </div>
                <div className="text-right">
                  <div className="text-3xl font-black text-sky-400">$9<span className="text-sm font-normal text-slate-400"> /month</span></div>
                  <div className="text-[11px] text-slate-400">or ₹799 /mo • $90 billed annually</div>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-4 border-t border-slate-800 text-xs sm:text-sm text-slate-200">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Up to 2 Websites</strong> monitored</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>100 Scans</strong> per month</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Weekly automated monitoring</strong></span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Email alerts</strong> for SSL & score drops</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Full unredacted PDF</strong> report exports</span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>SiteSecura Verified</strong> trust badge</span>
                </div>
              </div>

              <div className="pt-4 flex flex-col sm:flex-row items-center justify-between gap-4">
                <Link
                  href="/pricing"
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-bold text-sm text-white bg-sky-600 hover:bg-sky-500 shadow-md shadow-sky-600/30 transition-all"
                >
                  <span>Get Started with Basic</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
                <Link
                  href="/pricing"
                  className="text-xs text-sky-400 hover:text-sky-300 font-semibold inline-flex items-center gap-1"
                >
                  Compare all plan features <ExternalLink className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* FAQs */}
        <SolutionFaqAccordion
          eyebrow="SMALL BUSINESS FAQ"
          heading="Frequently Asked Questions by Website Owners"
          faqs={SMALL_BIZ_FAQS}
        />

        {/* Related Tools, Features & Guides */}
        <SolutionRelatedResources
          heading="Practical Tools & Guides for Small Business Websites"
          description="Check your current configuration for free or learn how automated monitoring helps protect your domain without technical maintenance."
          items={[
            {
              category: "Tool",
              title: "Free Website Security Checker",
              description: "Check SSL/TLS, HTTPS redirects, headers, cookies, and email authentication in one scan.",
              href: "/tools/website-security-checker",
            },
            {
              category: "Tool",
              title: "SSL Certificate & Expiry Checker",
              description: "Inspect certificate validity and expiration windows before visitors hit browser warnings.",
              href: "/tools/ssl-checker",
            },
            {
              category: "Tool",
              title: "Email Security Checker (SPF & DMARC)",
              description: "Check whether your domain publishes SPF and DMARC protections against spoofing.",
              href: "/tools/email-security-checker",
            },
            {
              category: "Feature",
              title: "Automated Background Monitoring",
              description: "Run scheduled checks with email notifications when certificates or headers drift.",
              href: "/features/automated-monitoring",
            },
            {
              category: "Feature",
              title: "SiteSecura Verified Trust Badge",
              description: "Display a live security seal on your business website once checks pass.",
              href: "/features/verified-badge",
            },
            {
              category: "Guide",
              title: "What Is Website Security? Beginner's Guide",
              description: "Plain-English overview of HTTPS, headers, cookies, and DNS fundamentals.",
              href: "/blog/what-is-website-security-beginners-guide",
            },
          ]}
        />

        {/* Final CTA */}
        <SolutionFinalCta
          heading="Check Your Business Website Security Right Now"
          description="It takes less than 15 seconds. Enter your website address and see your security health score for free."
          buttonLabel="Run Free Website Scan"
          buttonHref="/"
          secondaryLabel="View Pricing Plans"
          secondaryHref="/pricing"
        />
      </main>

      <Footer />
    </div>
  );
}
