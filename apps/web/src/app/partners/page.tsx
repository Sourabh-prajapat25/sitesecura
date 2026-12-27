import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Building2,
  ChartNoAxesCombined,
  CheckCircle2,
  ChevronRight,
  Coins,
  Cookie,
  FileCheck2,
  Gauge,
  Handshake,
  Home,
  Laptop,
  Layers,
  LayoutDashboard,
  Lock,
  Mail,
  PlayCircle,
  RefreshCw,
  Send,
  Shield,
  ShieldCheck,
  UserCheck,
  UsersRound,
  Wallet,
  Wrench,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { buildSocialMetadata, getSiteUrl } from "@/lib/seo";
import "@/components/partners/partners.css";
import {
  CLIENT_BENEFIT_FEATURES,
  PARTNER_ELIGIBLE_PROFILES,
  PARTNER_FAQS,
  PARTNER_PROGRAM_BENEFITS,
  PARTNER_STEPS,
  type ClientBenefitFeature,
  type PartnerEligibleProfile,
  type PartnerProgramBenefit,
} from "@/components/partners/partnerData";
import { PartnerHeroVisual } from "@/components/partners/PartnerHeroVisual";
import { PartnerCommissionCalculator } from "@/components/partners/PartnerCommissionCalculator";
import { PartnerFaqAccordion } from "@/components/partners/PartnerFaqAccordion";
import { PartnerScrollReveal } from "@/components/partners/PartnerScrollReveal";

export function generateMetadata(): Metadata {
  return buildSocialMetadata({
    title: "SiteSecura Agency Partner Program | Earn Recurring Revenue",
    description:
      "Earn 50% commission on first eligible payments and 20% recurring lifetime commission by offering SiteSecura website security monitoring to your agency clients.",
    path: "/partners",
    preset: "partners",
    absoluteTitle: true,
    keywords: [
      "website security partner program",
      "agency security partner",
      "recurring SaaS commission",
      "website monitoring agency partner",
      "SiteSecura partners",
    ],
  });
}

function StepIcon({ index }: { index: number }) {
  const cls = "w-5 h-5 text-[#1264E8]";
  switch (index) {
    case 0:
      return <FileCheck2 className={cls} aria-hidden="true" />;
    case 1:
      return <UserCheck className={cls} aria-hidden="true" />;
    case 2:
      return <Send className={cls} aria-hidden="true" />;
    default:
      return <Wallet className={cls} aria-hidden="true" />;
  }
}

function BenefitIcon({ iconKey }: { iconKey: PartnerProgramBenefit["iconKey"] }) {
  const cls = "w-5 h-5 text-[#1264E8]";
  switch (iconKey) {
    case "layers":
      return <Layers className={cls} aria-hidden="true" />;
    case "refresh":
      return <RefreshCw className={cls} aria-hidden="true" />;
    case "handshake":
      return <Handshake className={cls} aria-hidden="true" />;
    case "dashboard":
      return <LayoutDashboard className={cls} aria-hidden="true" />;
    case "shield":
      return <ShieldCheck className={cls} aria-hidden="true" />;
    case "chart":
      return <ChartNoAxesCombined className={cls} aria-hidden="true" />;
  }
}

function ToolFeatureIcon({ iconKey }: { iconKey: ClientBenefitFeature["iconKey"] }) {
  const cls = "w-5 h-5 text-[#1264E8]";
  switch (iconKey) {
    case "lock":
      return <Lock className={cls} aria-hidden="true" />;
    case "shield":
      return <Shield className={cls} aria-hidden="true" />;
    case "cookie":
      return <Cookie className={cls} aria-hidden="true" />;
    case "mail":
      return <Mail className={cls} aria-hidden="true" />;
    case "gauge":
      return <Gauge className={cls} aria-hidden="true" />;
    case "activity":
      return <Activity className={cls} aria-hidden="true" />;
  }
}

function ProfileIcon({ iconKey }: { iconKey: PartnerEligibleProfile["iconKey"] }) {
  const cls = "w-5 h-5 text-[#1264E8]";
  switch (iconKey) {
    case "building":
      return <Building2 className={cls} aria-hidden="true" />;
    case "laptop":
      return <Laptop className={cls} aria-hidden="true" />;
    case "wrench":
      return <Wrench className={cls} aria-hidden="true" />;
  }
}

export default function AgencyPartnerProgramPage() {
  const siteUrl = getSiteUrl();
  const pageUrl = `${siteUrl}/partners`;

  const webPageSchema = {
    "@context": "https://schema.org",
    "@type": "WebPage",
    name: "SiteSecura Agency Partner Program",
    description:
      "Partner with SiteSecura to earn 50% commission on first eligible subscription payments and 20% recurring commission while offering website security services to clients.",
    url: pageUrl,
    isPartOf: {
      "@type": "WebSite",
      name: "SiteSecura",
      url: siteUrl,
    },
  };

  const breadcrumbSchema = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [
      {
        "@type": "ListItem",
        position: 1,
        name: "Home",
        item: `${siteUrl}/`,
      },
      {
        "@type": "ListItem",
        position: 2,
        name: "Agency Partner Program",
        item: pageUrl,
      },
    ],
  };

  const faqSchema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: PARTNER_FAQS.map((item) => ({
      "@type": "Question",
      name: item.question,
      acceptedAnswer: {
        "@type": "Answer",
        text: item.answer,
      },
    })),
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#F5F8FF] text-[#101B36] selection:bg-[#1264E8] selection:text-white">
      <JsonLd data={webPageSchema} />
      <JsonLd data={breadcrumbSchema} />
      <JsonLd data={faqSchema} />

      <Navbar />

      <main className="flex-1">
        <PartnerScrollReveal>
          {/* ==============================================================
              HERO SECTION WITH BREADCRUMB, SOFT-BLUE CURVED SHAPES & WORKFLOW
             ============================================================== */}
          <section className="relative overflow-hidden partner-hero-surface border-b border-[#E2EAF5]">
            {/* Decorative soft-blue translucent geometric shapes */}
            <div
              className="pointer-events-none absolute inset-0 overflow-hidden"
              aria-hidden="true"
            >
              <div className="hidden sm:block absolute -top-28 -right-24 w-[620px] h-[620px] rounded-full bg-[#D9EBFF]/70 blur-[2px]" />
              <div className="hidden lg:block absolute top-1/3 right-[8%] w-[440px] h-[440px] rounded-full bg-[#1264E8]/[0.045]" />
              <svg
                className="hidden sm:block absolute bottom-0 inset-x-0 w-full h-16 md:h-24 text-white"
                viewBox="0 0 1440 96"
                preserveAspectRatio="none"
                fill="currentColor"
              >
                <path d="M0,64 C320,12 1080,108 1440,36 L1440,96 L0,96 Z" />
              </svg>
            </div>

            <div className="relative z-10 max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 xl:px-12 pt-6 pb-16 sm:pt-8 sm:pb-24 lg:pb-28">
              {/* Breadcrumb */}
              <nav aria-label="Breadcrumb" className="mb-8 sm:mb-10">
                <ol className="flex flex-wrap items-center gap-2 text-xs sm:text-[13px] font-medium text-[#526078]">
                  <li>
                    <Link
                      href="/"
                      className="inline-flex items-center gap-1.5 text-[#526078] hover:text-[#101B36] transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#1264E8] rounded px-1 py-0.5"
                    >
                      <Home className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>Home</span>
                    </Link>
                  </li>
                  <li aria-hidden="true">
                    <ChevronRight className="w-3.5 h-3.5 text-[#8A99B0]" />
                  </li>
                  <li aria-current="page" className="text-[#1264E8] font-semibold">
                    Agency Partner Program
                  </li>
                </ol>
              </nav>

              {/* Two-column hero: 48% Left / 52% Right on desktop */}
              <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,48fr)_minmax(0,52fr)] gap-10 lg:gap-12 xl:gap-14 items-center">
                {/* Left Column (~48%) */}
                <div className="space-y-6 partner-hero-enter">
                  {/* Small rounded badge */}
                  <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white border border-[#D9EBFF] shadow-[0_2px_8px_rgba(16,27,54,0.04)] text-xs font-semibold text-[#1264E8]">
                    <UsersRound className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Agency Partner Program</span>
                  </div>

                  {/* Uppercase eyebrow */}
                  <p className="text-xs font-bold uppercase tracking-[0.12em] text-[#101B36]">
                    FOR WEB AGENCIES &amp; FREELANCERS
                  </p>

                  {/* Main headline */}
                  <h1 className="text-4xl sm:text-5xl xl:text-[54px] font-black text-[#101B36] tracking-tight leading-[1.09]">
                    Turn Website Security Into a{" "}
                    <span className="text-[#1264E8]">New Revenue Stream.</span>
                  </h1>

                  {/* Supporting description */}
                  <p className="text-base sm:text-[17px] text-[#526078] leading-relaxed max-w-[540px]">
                    Help your website clients stay secure with SiteSecura. Earn commission when they
                    subscribe, while offering your own website security and maintenance services.
                  </p>

                  {/* Two buttons side-by-side */}
                  <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3.5 pt-1">
                    <Link
                      href="/partners/apply"
                      className="group inline-flex items-center justify-center gap-2.5 px-6 py-3.5 rounded-xl text-sm font-bold text-white bg-[#1264E8] hover:bg-[#0E52C4] shadow-[0_6px_18px_rgba(18,100,232,0.22)] transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-[#1264E8]"
                    >
                      <span>Become a Partner</span>
                      <ArrowRight
                        className="w-4 h-4 transition-transform duration-200 group-hover:translate-x-0.5"
                        aria-hidden="true"
                      />
                    </Link>

                    <a
                      href="#how-it-works"
                      className="inline-flex items-center justify-center gap-2.5 px-6 py-3.5 rounded-xl text-sm font-semibold text-[#101B36] bg-white hover:bg-[#EAF2FF]/70 border border-[#D4E1F4] hover:border-[#BFD4F5] transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-[#1264E8]"
                    >
                      <PlayCircle className="w-4 h-4 text-[#1264E8]" aria-hidden="true" />
                      <span>Explore How It Works</span>
                    </a>
                  </div>

                  {/* Compact Commission Highlights (50% / 20%) */}
                  <div className="pt-5 border-t border-[#DCE6F5] max-w-lg">
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-5 sm:gap-0 sm:divide-x sm:divide-[#DCE6F5]">
                      <div className="sm:pr-6">
                        <div className="flex items-center gap-2.5">
                          <Coins className="w-5 h-5 text-[#1264E8] shrink-0" aria-hidden="true" />
                          <span className="text-3xl sm:text-4xl font-black text-[#101B36] tracking-tight">
                            50%
                          </span>
                        </div>
                        <p className="mt-1 text-sm font-medium text-[#526078]">
                          First eligible payment
                        </p>
                      </div>

                      <div className="sm:pl-6">
                        <div className="flex items-center gap-2.5">
                          <RefreshCw
                            className="w-5 h-5 text-[#1264E8] shrink-0"
                            aria-hidden="true"
                          />
                          <span className="text-3xl sm:text-4xl font-black text-[#101B36] tracking-tight">
                            20%
                          </span>
                        </div>
                        <p className="mt-1 text-sm font-medium text-[#526078]">
                          Eligible recurring payments
                        </p>
                      </div>
                    </div>

                    <p className="mt-3.5 text-xs text-[#526078]">
                      Applications are reviewed individually. Partner approval is required.
                    </p>
                  </div>
                </div>

                {/* Right Column (~52%): Workflow Illustration Card */}
                <div className="w-full">
                  <PartnerHeroVisual />
                </div>
              </div>
            </div>
          </section>

          {/* ==============================================================
              SECTION A: HOW IT WORKS (#how-it-works)
             ============================================================== */}
          <section
            id="how-it-works"
            className="py-16 sm:py-24 bg-white border-b border-[#E2EAF5]"
          >
            <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 xl:px-12">
              <div className="max-w-2xl mx-auto text-center mb-12 sm:mb-14 partner-reveal">
                <p className="text-xs font-bold uppercase tracking-[0.12em] text-[#1264E8]">
                  Partner Workflow
                </p>
                <h2 className="mt-2.5 text-3xl sm:text-4xl font-bold text-[#101B36] tracking-tight">
                  How the SiteSecura Partner Program Works
                </h2>
                <p className="mt-3 text-base sm:text-[17px] text-[#526078] leading-relaxed">
                  A simple way to extend website security services to your clients while earning
                  commission on eligible subscriptions.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
                {PARTNER_STEPS.map((step, idx) => (
                  <div
                    key={step.number}
                    className="bg-white border border-[#E2EAF5] rounded-[18px] p-6 sm:p-7 shadow-[0_4px_18px_rgba(16,27,54,0.03)] hover:border-[#BFD7FA] hover:-translate-y-0.5 transition-all duration-200 partner-reveal"
                  >
                    <div className="flex items-center justify-between gap-3 mb-5">
                      <div className="w-11 h-11 rounded-xl bg-[#EAF2FF] border border-[#D9EBFF] flex items-center justify-center">
                        <StepIcon index={idx} />
                      </div>
                      <span className="inline-flex items-center justify-center px-2.5 py-1 rounded-full bg-[#F5F8FF] border border-[#E2EAF5] text-xs font-bold text-[#1264E8] tracking-wider">
                        Step {step.number}
                      </span>
                    </div>

                    <h3 className="text-lg font-bold text-[#101B36]">{step.title}</h3>
                    <p className="mt-2 text-sm sm:text-[15px] text-[#526078] leading-relaxed">
                      {step.description}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </section>

          {/* ==============================================================
              SECTION B: PARTNER BENEFITS + IMPLEMENTED SECURITY INSIGHTS
             ============================================================== */}
          <section className="py-16 sm:py-24 bg-[#F5F8FF] border-b border-[#E2EAF5]">
            <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 xl:px-12">
              <div className="max-w-2xl mx-auto text-center mb-12 sm:mb-14 partner-reveal">
                <p className="text-xs font-bold uppercase tracking-[0.12em] text-[#1264E8]">
                  Partner Benefits
                </p>
                <h2 className="mt-2.5 text-3xl sm:text-4xl font-bold text-[#101B36] tracking-tight">
                  Grow Your Services With SiteSecura
                </h2>
                <p className="mt-3 text-base sm:text-[17px] text-[#526078] leading-relaxed">
                  Combine your own agency retainers and client advisory services with SiteSecura’s
                  website security checks, monitoring, and transparent partner tracking.
                </p>
              </div>

              {/* 6 Program Benefit Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
                {PARTNER_PROGRAM_BENEFITS.map((benefit) => (
                  <div
                    key={benefit.id}
                    className="bg-white border border-[#E2EAF5] rounded-[18px] p-6 sm:p-7 shadow-[0_4px_18px_rgba(16,27,54,0.03)] hover:border-[#BFD7FA] hover:-translate-y-0.5 transition-all duration-200 partner-reveal"
                  >
                    <div className="w-11 h-11 rounded-xl bg-[#EAF2FF] border border-[#D9EBFF] flex items-center justify-center mb-5">
                      <BenefitIcon iconKey={benefit.iconKey} />
                    </div>
                    <h3 className="text-lg font-bold text-[#101B36]">{benefit.title}</h3>
                    <p className="mt-2 text-sm sm:text-[15px] text-[#526078] leading-relaxed">
                      {benefit.description}
                    </p>
                  </div>
                ))}
              </div>

              {/* Preserved Security Tools & Client Value Links */}
              <div className="mt-14 pt-12 border-t border-[#DCE6F5]">
                <div className="max-w-2xl mb-8 partner-reveal">
                  <h3 className="text-xl sm:text-2xl font-bold text-[#101B36] tracking-tight">
                    Security Checks Your Clients Can Use Immediately
                  </h3>
                  <p className="mt-2 text-sm sm:text-base text-[#526078] leading-relaxed">
                    Every feature links directly to SiteSecura’s existing public checks and monitoring
                    tools so clients can review their security posture clearly.
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
                  {CLIENT_BENEFIT_FEATURES.map((feature) => (
                    <Link
                      key={feature.id}
                      href={feature.href}
                      className="group bg-white border border-[#E2EAF5] rounded-2xl p-5 shadow-[0_2px_10px_rgba(16,27,54,0.03)] hover:border-[#93C0FF] hover:-translate-y-0.5 transition-all duration-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#1264E8] partner-reveal"
                    >
                      <div className="flex items-start gap-3.5">
                        <div className="w-10 h-10 rounded-xl bg-[#EAF2FF] border border-[#D9EBFF] flex items-center justify-center shrink-0">
                          <ToolFeatureIcon iconKey={feature.iconKey} />
                        </div>
                        <div>
                          <h4 className="text-base font-bold text-[#101B36] group-hover:text-[#1264E8] transition-colors">
                            {feature.title}
                          </h4>
                          <p className="mt-1.5 text-sm text-[#526078] leading-relaxed">
                            {feature.description}
                          </p>
                        </div>
                      </div>
                    </Link>
                  ))}
                </div>
              </div>
            </div>
          </section>

          {/* ==============================================================
              SECTION C: COMMISSION STRUCTURE & CALCULATOR
             ============================================================== */}
          <section className="py-16 sm:py-24 bg-white border-b border-[#E2EAF5]">
            <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 xl:px-12">
              <div className="text-center max-w-2xl mx-auto mb-12 partner-reveal">
                <p className="text-xs font-bold uppercase tracking-[0.12em] text-[#1264E8]">
                  Commission Model
                </p>
                <h2 className="mt-2.5 text-3xl sm:text-4xl font-bold text-[#101B36] tracking-tight">
                  Simple and Transparent Commission Structure
                </h2>
                <p className="mt-3 text-base sm:text-[17px] text-[#526078] leading-relaxed">
                  Earn 50% on the first eligible subscription payment and 20% on subsequent eligible
                  recurring payments while the referred subscription remains eligible and active.
                </p>
              </div>

              {/* Two visually distinct Commission Cards */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 max-w-4xl mx-auto partner-reveal">
                <div className="rounded-[20px] bg-[#EAF2FF]/80 border-2 border-[#B8D5FC] p-7 sm:p-8 shadow-[0_6px_22px_rgba(18,100,232,0.06)]">
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-xs font-bold uppercase tracking-wider text-[#1264E8]">
                      First Eligible Payment
                    </span>
                    <span className="w-10 h-10 rounded-xl bg-white border border-[#D9EBFF] flex items-center justify-center text-[#1264E8]">
                      <Coins className="w-5 h-5" aria-hidden="true" />
                    </span>
                  </div>
                  <p className="mt-4 text-4xl sm:text-5xl font-black text-[#101B36] tracking-tight">
                    50%
                  </p>
                  <p className="mt-3 text-sm sm:text-base text-[#526078] leading-relaxed">
                    Commission on the first eligible successful subscription payment.
                  </p>
                </div>

                <div className="rounded-[20px] bg-[#F5F8FF] border border-[#E2EAF5] p-7 sm:p-8 shadow-[0_4px_18px_rgba(16,27,54,0.03)]">
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-xs font-bold uppercase tracking-wider text-[#101B36]">
                      Recurring Eligible Payments
                    </span>
                    <span className="w-10 h-10 rounded-xl bg-white border border-[#E2EAF5] flex items-center justify-center text-[#1264E8]">
                      <RefreshCw className="w-5 h-5" aria-hidden="true" />
                    </span>
                  </div>
                  <p className="mt-4 text-4xl sm:text-5xl font-black text-[#1264E8] tracking-tight">
                    20%
                  </p>
                  <p className="mt-3 text-sm sm:text-base text-[#526078] leading-relaxed">
                    Commission on subsequent eligible recurring subscription payments.
                  </p>
                </div>
              </div>

              <p className="mt-7 text-xs sm:text-[13px] text-center text-[#526078] max-w-3xl mx-auto leading-relaxed partner-reveal">
                Commissions are calculated on eligible subscription revenue according to the{" "}
                <Link
                  href="/partners/terms"
                  className="text-[#1264E8] underline underline-offset-2 hover:text-[#0E52C4] font-semibold"
                >
                  Partner Program terms
                </Link>
                . Taxes, discounts, eligibility requirements, attribution approval, and other
                applicable program rules may affect the commission amount.
              </p>

              {/* Preserved Existing Commission Calculator */}
              <div id="commission-calculator" className="mt-14 pt-12 border-t border-[#E2EAF5]">
                <div className="text-center max-w-2xl mx-auto mb-8 partner-reveal">
                  <h3 className="text-xl sm:text-2xl font-bold text-[#101B36] tracking-tight">
                    What Could You Earn?
                  </h3>
                  <p className="mt-2 text-sm sm:text-base text-[#526078]">
                    Get an illustrative estimate using SiteSecura’s published subscription plans.
                  </p>
                </div>

                <div className="partner-reveal">
                  <PartnerCommissionCalculator />
                </div>
              </div>
            </div>
          </section>

          {/* ==============================================================
              SECTION D: WHO CAN JOIN?
             ============================================================== */}
          <section className="py-16 sm:py-24 bg-[#F5F8FF] border-b border-[#E2EAF5]">
            <div className="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-8 xl:px-12">
              <div className="text-center max-w-2xl mx-auto mb-12 partner-reveal">
                <p className="text-xs font-bold uppercase tracking-[0.12em] text-[#1264E8]">
                  Who Can Join
                </p>
                <h2 className="mt-2.5 text-3xl sm:text-4xl font-bold text-[#101B36] tracking-tight">
                  Built for Agencies and Independent Professionals
                </h2>
                <p className="mt-3 text-base sm:text-[17px] text-[#526078] leading-relaxed">
                  Designed for teams and consultants who build, manage, or maintain websites for
                  clients. All applications go through manual review prior to partner activation.
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-6 max-w-6xl mx-auto">
                {PARTNER_ELIGIBLE_PROFILES.map((profile) => (
                  <div
                    key={profile.title}
                    className="bg-white border border-[#E2EAF5] rounded-[18px] p-6 sm:p-7 shadow-[0_4px_18px_rgba(16,27,54,0.03)] hover:border-[#BFD7FA] transition-colors partner-reveal"
                  >
                    <div className="w-11 h-11 rounded-xl bg-[#EAF2FF] border border-[#D9EBFF] flex items-center justify-center mb-5">
                      <ProfileIcon iconKey={profile.iconKey} />
                    </div>
                    <h3 className="text-lg font-bold text-[#101B36]">{profile.title}</h3>
                    <p className="mt-2 text-sm sm:text-[15px] text-[#526078] leading-relaxed">
                      {profile.description}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </section>

          {/* ==============================================================
              SECTION E: FREQUENTLY ASKED QUESTIONS
             ============================================================== */}
          <section id="partner-faq" className="py-16 sm:py-24 bg-white border-b border-[#E2EAF5]">
            <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8">
              <div className="text-center mb-10 partner-reveal">
                <p className="text-xs font-bold uppercase tracking-[0.12em] text-[#1264E8]">
                  Answers &amp; Policies
                </p>
                <h2 className="mt-2.5 text-3xl sm:text-4xl font-bold text-[#101B36] tracking-tight">
                  Frequently Asked Questions
                </h2>
              </div>

              <div className="partner-reveal">
                <PartnerFaqAccordion faqs={PARTNER_FAQS} />
              </div>
            </div>
          </section>

          {/* ==============================================================
              SECTION F: FINAL CTA
             ============================================================== */}
          <section className="py-16 sm:py-24 bg-[#EAF2FF]">
            <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 partner-reveal">
              <div className="bg-white border border-[#E2EAF5] rounded-[20px] p-8 sm:p-12 text-center shadow-[0_12px_36px_-14px_rgba(16,27,54,0.08)] space-y-6">
                <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-[#EAF2FF] border border-[#D9EBFF] text-[#1264E8] text-xs font-semibold">
                  <CheckCircle2 className="w-4 h-4 text-[#159957]" aria-hidden="true" />
                  <span>SiteSecura Agency Partner Program</span>
                </div>

                <h2 className="text-3xl sm:text-4xl font-black text-[#101B36] tracking-tight">
                  Ready to Grow With SiteSecura?
                </h2>

                <p className="text-base sm:text-[17px] text-[#526078] leading-relaxed max-w-2xl mx-auto">
                  Bring website security into your existing services and explore the SiteSecura Agency
                  Partner Program.
                </p>

                <div className="pt-2">
                  <Link
                    href="/partners/apply"
                    className="group inline-flex items-center justify-center gap-2.5 px-7 py-3.5 rounded-xl text-sm font-bold text-white bg-[#1264E8] hover:bg-[#0E52C4] shadow-[0_6px_18px_rgba(18,100,232,0.22)] transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-[#1264E8]"
                  >
                    <span>Become a Partner</span>
                    <ArrowRight
                      className="w-4 h-4 transition-transform duration-200 group-hover:translate-x-0.5"
                      aria-hidden="true"
                    />
                  </Link>
                </div>

                <p className="text-sm text-[#526078]">
                  Already a partner?{" "}
                  <Link
                    href="/login?redirect=%2Fpartner%2Fdashboard"
                    rel="nofollow"
                    className="font-semibold text-[#1264E8] hover:text-[#0E52C4] underline underline-offset-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#1264E8] rounded px-1"
                  >
                    Access your Partner Dashboard.
                  </Link>{" "}
                  <span className="mx-1 text-slate-300" aria-hidden="true">|</span>{" "}
                  <Link
                    href="/docs/agency/team-roles-and-whitelabeling"
                    className="font-semibold text-[#1264E8] hover:text-[#0E52C4] underline underline-offset-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#1264E8] rounded px-1"
                  >
                    Agency White-Label Docs
                  </Link>
                </p>
              </div>
            </div>
          </section>
        </PartnerScrollReveal>
      </main>

      <Footer />
    </div>
  );
}
