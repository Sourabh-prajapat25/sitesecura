"use client";

import React, { useState } from "react";
import Image from "next/image";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  FileText,
  Globe,
  PanelsTopLeft,
  ShieldCheck,
} from "lucide-react";

interface ShowcaseTab {
  id: "overview" | "websites" | "monitoring" | "reports";
  label: string;
  icon: React.ElementType;
  headline: string;
  summary: string;
  highlights: string[];
  linkHref: string;
  linkLabel: string;
  screenshotNote: string;
}

const SHOWCASE_TABS: readonly ShowcaseTab[] = [
  {
    id: "overview",
    label: "Security Overview",
    icon: ShieldCheck,
    headline: "Unified Command Center Across Registered Domains",
    summary:
      "Track your average posture score, protected website count, active critical issues, SSL expiration warnings, and security trend progression from one organized screen.",
    highlights: [
      "4 real-time workspace KPI cards computed from stored scan telemetry",
      "Protected Websites portfolio list placed directly above posture trends",
      "Security Health check breakdown across Secure, Warnings, and Critical findings",
    ],
    linkHref: "/features/security-health-timeline",
    linkLabel: "Explore Security Health Timeline",
    screenshotNote: "Genuine SiteSecura customer dashboard view",
  },
  {
    id: "websites",
    label: "Protected Websites",
    icon: Globe,
    headline: "Complete Domain Portfolio & Individual Security Centers",
    summary:
      "Register domains with one click, inspect historical scan timelines, browse passive technology detection, and open depth-2 Deep Scans on eligible plans.",
    highlights: [
      "Per-domain score status, verification state, and monitoring toggle",
      "Side-by-side scan comparison highlighting resolved and regression findings",
      "Pro & Agency bulk CSV domain onboarding and CSV telemetry exports",
    ],
    linkHref: "/features/scan-comparison",
    linkLabel: "Explore Scan Comparison",
    screenshotNote: "Main dashboard preview (dedicated Websites view capture recommended)",
  },
  {
    id: "monitoring",
    label: "Monitoring Workspace",
    icon: Activity,
    headline: "Scheduled Recurring Checks & Availability Visibility",
    summary:
      "Monitor cadence health, upcoming scheduled scan timestamps, pause/resume switches, and availability incident timelines without installing server agents.",
    highlights: [
      "Weekly scheduled scans on Basic; Daily scans on Pro and Agency",
      "14-day proactive SSL expiration alerts before browser warnings trigger",
      "Monitoring activity tracking for active, paused, and failing domains",
    ],
    linkHref: "/features/automated-monitoring",
    linkLabel: "Explore Automated Monitoring",
    screenshotNote: "Main dashboard preview (dedicated Monitoring view capture recommended)",
  },
  {
    id: "reports",
    label: "Security Reports",
    icon: FileText,
    headline: "Audit-Ready History & Downloadable PDF Exports",
    summary:
      "Generate and download structured PDF assessments directly from completed scans, tailored to plan entitlements and custom Agency white-label settings.",
    highlights: [
      "Free preview summary PDF or full unredacted technical findings on Basic+",
      "Downloadable report history with linked alert context per domain",
      "Agency white-label customization with logo, accent color, and footer text",
    ],
    linkHref: "/features/pdf-security-reports",
    linkLabel: "Explore PDF Security Reports",
    screenshotNote: "Main dashboard preview (dedicated Reports view capture recommended)",
  },
];

export function FeaturesDashboardShowcase() {
  const [activeTabId, setActiveTabId] = useState<ShowcaseTab["id"]>("overview");
  const activeTab = SHOWCASE_TABS.find((t) => t.id === activeTabId) ?? SHOWCASE_TABS[0];

  return (
    <section
      id="workspace-showcase"
      aria-labelledby="workspace-showcase-heading"
      className="py-16 sm:py-20 lg:py-24 bg-[#F3F7FF] border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10 sm:space-y-12">
        {/* Heading */}
        <div className="max-w-3xl mx-auto text-center space-y-3.5">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-white text-[#0866E9] text-xs font-extrabold tracking-[0.06em] uppercase border border-[#DCE7F5] shadow-2xs">
            <PanelsTopLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>INSIDE THE WORKSPACE</span>
          </div>
          <h2
            id="workspace-showcase-heading"
            className="text-3xl sm:text-4xl font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            Your Website Security, All in One Workspace
          </h2>
          <p className="text-base sm:text-lg text-[#475569] leading-relaxed">
            See your website security posture, review findings and manage monitoring from one organized dashboard.
          </p>
        </div>

        {/* Accessible Workspace Area Switcher */}
        <div className="flex flex-wrap items-center justify-center gap-2.5" role="tablist" aria-label="Workspace preview views">
          {SHOWCASE_TABS.map((tab) => {
            const Icon = tab.icon;
            const selected = tab.id === activeTab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                id={`showcase-tab-${tab.id}`}
                aria-selected={selected}
                aria-controls="workspace-showcase-panel"
                onClick={() => setActiveTabId(tab.id)}
                className={`min-h-[44px] px-4 py-2 rounded-xl text-xs sm:text-sm font-bold inline-flex items-center gap-2 border transition-all cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2 ${
                  selected
                    ? "bg-[#0866E9] text-white border-[#0866E9] shadow-sm shadow-[#0866E9]/20"
                    : "bg-white text-[#475569] border-[#DCE7F5] hover:border-[#93BDF8] hover:text-[#0B1733]"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {/* Tabbed Panel: Genuine Preview Asset + Contextual Capability Details */}
        <div
          id="workspace-showcase-panel"
          role="tabpanel"
          aria-labelledby={`showcase-tab-${activeTab.id}`}
          className="rounded-3xl bg-white border border-[#DCE7F5] shadow-[0_20px_50px_-18px_rgba(11,23,51,0.14)] overflow-hidden"
        >
          <div className="grid grid-cols-1 lg:grid-cols-12 items-center">
            {/* Genuine Product Image Frame */}
            <div className="lg:col-span-7 p-4 sm:p-6 bg-[#F8FBFF] border-b lg:border-b-0 lg:border-r border-[#DCE7F5]">
              <div className="rounded-2xl overflow-hidden border border-[#DCE7F5] bg-white shadow-xs">
                <Image
                  src="/images/home/sitesecura-dashboard-preview.webp"
                  alt="SiteSecura authenticated workspace showing security posture overview, checks, and trend metrics"
                  width={1548}
                  height={939}
                  quality={100}
                  unoptimized
                  sizes="(max-width: 1024px) 100vw, 720px"
                  className="w-full h-auto block object-contain"
                />
              </div>
              <p className="mt-2.5 text-[11px] text-[#64748B] text-center font-medium">
                {activeTab.screenshotNote}
              </p>
            </div>

            {/* Right Contextual Summary for Active Tab */}
            <div className="lg:col-span-5 p-6 sm:p-8 lg:p-10 space-y-5 min-w-0">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#EAF2FF] border border-[#DCE7F5] text-xs font-bold text-[#0866E9]">
                <activeTab.icon className="w-3.5 h-3.5" aria-hidden="true" />
                <span>{activeTab.label}</span>
              </div>

              <h3 className="text-2xl font-extrabold text-[#0B1733] tracking-tight leading-snug">
                {activeTab.headline}
              </h3>

              <p className="text-sm text-[#475569] leading-relaxed">
                {activeTab.summary}
              </p>

              <ul className="space-y-2.5 text-xs sm:text-sm text-[#334155]">
                {activeTab.highlights.map((bullet) => (
                  <li key={bullet} className="flex items-start gap-2.5">
                    <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-0.5" aria-hidden="true" />
                    <span>{bullet}</span>
                  </li>
                ))}
              </ul>

              <div className="pt-2 border-t border-[#DCE7F5]">
                <Link
                  href={activeTab.linkHref}
                  className="min-h-[44px] inline-flex items-center gap-1.5 text-sm font-bold text-[#0866E9] hover:text-[#0652BD] transition-colors focus-visible:outline-none focus-visible:underline"
                >
                  <span>{activeTab.linkLabel}</span>
                  <ArrowRight className="w-4 h-4" aria-hidden="true" />
                </Link>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
