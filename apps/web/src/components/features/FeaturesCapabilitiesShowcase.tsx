import React from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Bell,
  CheckCircle2,
  FileText,
  GitCompareArrows,
  Network,
  Palette,
  ShieldCheck,
  Sparkles,
  Users,
  Wrench,
} from "lucide-react";
import { RemediationSnippetPreview } from "./RemediationSnippetPreview";

export function FeaturesCapabilitiesShowcase() {
  return (
    <section
      id="capabilities-deep-dive"
      aria-labelledby="deep-dive-heading"
      className="py-16 sm:py-20 lg:py-24 bg-white border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-20 lg:space-y-24">
        <div className="max-w-3xl mx-auto text-center space-y-3.5">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-[#EAF2FF] text-[#0866E9] text-xs font-extrabold tracking-[0.06em] uppercase border border-[#DCE7F5]">
            <span>PLATFORM WORKFLOWS</span>
          </div>
          <h2
            id="deep-dive-heading"
            className="text-3xl sm:text-4xl font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            Built to Turn Findings Into Actionable Security Operations
          </h2>
          <p className="text-base sm:text-lg text-[#475569] leading-relaxed">
            Every scan unlocks structured remediation, scheduled background checks, client-ready reporting, and team workspace controls.
          </p>
        </div>

        {/* BLOCK A: Text Left, Visual Right — Security Scanning & Actionable Remediation */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          <div className="lg:col-span-6 space-y-5 min-w-0">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#EAF2FF] border border-[#DCE7F5] text-xs font-bold text-[#0866E9]">
              <Wrench className="w-3.5 h-3.5" aria-hidden="true" />
              <span>REMEDIATION &amp; FIX GUIDANCE</span>
            </div>

            <h3 className="text-2xl sm:text-3xl font-extrabold text-[#0B1733] tracking-tight leading-tight">
              Know What&apos;s Wrong. Understand How to Fix It.
            </h3>

            <p className="text-sm sm:text-base text-[#475569] leading-relaxed">
              Every finding explains why the configuration matters in plain English, classifies severity accurately across Critical, High, Warning, Info, and Pass, and provides exact configuration directives you can apply immediately.
            </p>

            <ul className="space-y-3 text-sm text-[#334155]">
              <li className="flex items-start gap-2.5">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-1" aria-hidden="true" />
                <span>
                  <strong className="text-[#0B1733]">Copy-ready server snippets:</strong> Tailored headers and policy rules for Nginx, Apache, and Cloudflare.
                </span>
              </li>
              <li className="flex items-start gap-2.5">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-1" aria-hidden="true" />
                <span>
                  <strong className="text-[#0B1733]">Transparent score deductions:</strong> See the exact weight and category impact behind each 0–100 rating.
                </span>
              </li>
              <li className="flex items-start gap-2.5">
                <Sparkles className="w-4 h-4 text-[#0866E9] shrink-0 mt-1" aria-hidden="true" />
                <span>
                  <strong className="text-[#0B1733]">AI Security Advisor (Pro &amp; Agency):</strong> Guided explanations, fix roadmaps, and stack-tailored steps.
                </span>
              </li>
            </ul>

            <div className="pt-2 flex flex-wrap items-center gap-4">
              <Link
                href="/docs/tools/security-config-generator"
                className="min-h-[44px] inline-flex items-center gap-1.5 text-sm font-bold text-[#0866E9] hover:text-[#0652BD] transition-colors focus-visible:outline-none focus-visible:underline"
              >
                <span>Open Security Config Generator</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
              <Link
                href="/tools/csp-policy-analyzer"
                className="min-h-[44px] inline-flex items-center gap-1.5 text-sm font-semibold text-[#475569] hover:text-[#0B1733] transition-colors focus-visible:outline-none focus-visible:underline"
              >
                <span>Analyze CSP Policies</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
            </div>
          </div>

          <div className="lg:col-span-6 min-w-0">
            <RemediationSnippetPreview />
          </div>
        </div>

        {/* BLOCK B: Visual Left, Text Right — Continuous Scheduled Monitoring */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          <div className="lg:col-span-6 order-2 lg:order-1 min-w-0">
            <div
              aria-label="Illustrative monitoring schedule preview"
              className="rounded-2xl bg-[#F3F7FF] border border-[#DCE7F5] p-6 sm:p-7 shadow-[0_14px_34px_-16px_rgba(11,23,51,0.12)] space-y-5"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-[#DCE7F5]">
                <div className="flex items-center gap-2.5">
                  <div className="w-9 h-9 rounded-xl bg-white border border-[#DCE7F5] flex items-center justify-center text-[#0866E9]">
                    <Activity className="w-4 h-4" aria-hidden="true" />
                  </div>
                  <div>
                    <p className="text-xs font-extrabold text-[#0B1733]">Scheduled Monitoring Controls</p>
                    <p className="text-[11px] text-[#64748B]">Illustrative UI preview</p>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-50 text-[#16A34A] border border-emerald-200 text-xs font-bold">
                  <span className="w-2 h-2 rounded-full bg-[#16A34A]" aria-hidden="true" />
                  Active Schedule
                </span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                <div className="p-4 rounded-xl bg-white border border-[#DCE7F5] space-y-1">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                    Cadence by Plan
                  </span>
                  <p className="text-sm font-bold text-[#0B1733]">Weekly or Daily Runs</p>
                  <p className="text-xs text-[#475569]">Basic: Weekly · Pro &amp; Agency: Daily</p>
                </div>
                <div className="p-4 rounded-xl bg-white border border-[#DCE7F5] space-y-1">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                    Lifecycle Control
                  </span>
                  <p className="text-sm font-bold text-[#0B1733]">Pause &amp; Resume Anytime</p>
                  <p className="text-xs text-[#475569]">Inspect upcoming scheduled run windows</p>
                </div>
              </div>

              <div className="p-4 rounded-xl bg-white border border-[#DCE7F5] flex items-start gap-3">
                <Bell className="w-4 h-4 text-[#F59E0B] shrink-0 mt-0.5" aria-hidden="true" />
                <div className="space-y-1">
                  <p className="text-xs font-bold text-[#0B1733]">
                    Proactive SSL Expiry, Availability &amp; Score Alerts
                  </p>
                  <p className="text-xs text-[#475569] leading-relaxed">
                    Triggers workspace notifications and email alerts when scheduled checks detect certificates expiring within 14 days, score drops, or availability incidents.
                  </p>
                </div>
              </div>
            </div>
          </div>

          <div className="lg:col-span-6 order-1 lg:order-2 space-y-5 min-w-0">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-xs font-bold text-[#16A34A]">
              <Activity className="w-3.5 h-3.5" aria-hidden="true" />
              <span>SCHEDULED MONITORING</span>
            </div>

            <h3 className="text-2xl sm:text-3xl font-extrabold text-[#0B1733] tracking-tight leading-tight">
              Keep Track of Your Website Security Over Time
            </h3>

            <p className="text-sm sm:text-base text-[#475569] leading-relaxed">
              Deployments, proxy changes, and certificate renewals happen continuously. SiteSecura runs scheduled background scans according to your plan tier so regressions surface automatically.
            </p>

            <ul className="space-y-3 text-sm text-[#334155]">
              <li className="flex items-start gap-2.5">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-1" aria-hidden="true" />
                <span>
                  <strong className="text-[#0B1733]">Automated scan cadence:</strong> Weekly scheduled monitoring on Basic; daily scheduled checks on Pro and Agency.
                </span>
              </li>
              <li className="flex items-start gap-2.5">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-1" aria-hidden="true" />
                <span>
                  <strong className="text-[#0B1733]">Pause, resume &amp; next-scan visibility:</strong> Manage monitoring per registered website directly from the dashboard.
                </span>
              </li>
              <li className="flex items-start gap-2.5">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-1" aria-hidden="true" />
                <span>
                  <strong className="text-[#0B1733]">Availability incidents &amp; alerts:</strong> Review downtime probe events, 14-day SSL expiry warnings, and score change notifications.
                </span>
              </li>
            </ul>

            <div className="pt-2 flex flex-wrap items-center gap-4">
              <Link
                href="/features/automated-monitoring"
                className="min-h-[44px] inline-flex items-center gap-1.5 text-sm font-bold text-[#0866E9] hover:text-[#0652BD] transition-colors focus-visible:outline-none focus-visible:underline"
              >
                <span>Explore Automated Monitoring</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
              <Link
                href="/features/change-notifications"
                className="min-h-[44px] inline-flex items-center gap-1.5 text-sm font-semibold text-[#475569] hover:text-[#0B1733] transition-colors focus-visible:outline-none focus-visible:underline"
              >
                <span>Change &amp; Drift Alerts</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
            </div>
          </div>
        </div>

        {/* BLOCK C: Text Left, Visual Right — Security Reports & White-Label Reporting */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          <div className="lg:col-span-6 space-y-5 min-w-0">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#EAF2FF] border border-[#DCE7F5] text-xs font-bold text-[#0866E9]">
              <FileText className="w-3.5 h-3.5" aria-hidden="true" />
              <span>REPORTING &amp; WHITE LABEL</span>
            </div>

            <h3 className="text-2xl sm:text-3xl font-extrabold text-[#0B1733] tracking-tight leading-tight">
              Turn Security Findings into Clear, Shareable Reports
            </h3>

            <p className="text-sm sm:text-base text-[#475569] leading-relaxed">
              Generate downloadable PDF reports directly from completed scans, preserve audit history, and customize report branding for client delivery on the Agency plan.
            </p>

            <ul className="space-y-3 text-sm text-[#334155]">
              <li className="flex items-start gap-2.5">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-1" aria-hidden="true" />
                <span>
                  <strong className="text-[#0B1733]">Plan-accurate PDF access:</strong> Free accounts download a watermarked summary PDF (Top 3 findings); Basic, Pro &amp; Agency unlock full unredacted PDFs.
                </span>
              </li>
              <li className="flex items-start gap-2.5">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-1" aria-hidden="true" />
                <span>
                  <strong className="text-[#0B1733]">Agency white-label branding:</strong> Upload your organization logo, set brand accent colors, and customize PDF report footer attribution.
                </span>
              </li>
              <li className="flex items-start gap-2.5">
                <ShieldCheck className="w-4 h-4 text-[#0866E9] shrink-0 mt-1" aria-hidden="true" />
                <span>
                  <strong className="text-[#0B1733]">Embeddable Verified Badge:</strong> Eligible Basic+ domains scoring 75+ can embed the SiteSecura verified status badge.
                </span>
              </li>
            </ul>

            <div className="pt-2 flex flex-wrap items-center gap-4">
              <Link
                href="/features/pdf-security-reports"
                className="min-h-[44px] inline-flex items-center gap-1.5 text-sm font-bold text-[#0866E9] hover:text-[#0652BD] transition-colors focus-visible:outline-none focus-visible:underline"
              >
                <span>Explore PDF Reports</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
              <Link
                href="/features/white-label-branding"
                className="min-h-[44px] inline-flex items-center gap-1.5 text-sm font-semibold text-[#475569] hover:text-[#0B1733] transition-colors focus-visible:outline-none focus-visible:underline"
              >
                <span>White-Label Branding</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
            </div>
          </div>

          <div className="lg:col-span-6 min-w-0">
            <div
              aria-label="Illustrative PDF report layout preview"
              className="rounded-2xl bg-[#F3F7FF] border border-[#DCE7F5] p-6 sm:p-7 shadow-[0_14px_34px_-16px_rgba(11,23,51,0.12)]"
            >
              <div className="rounded-xl bg-white border border-[#DCE7F5] shadow-xs overflow-hidden">
                {/* Report cover top band */}
                <div className="px-5 py-4 bg-[#0B1733] text-white flex items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <Palette className="w-4 h-4 text-[#19B9E8]" aria-hidden="true" />
                    <span className="text-xs font-bold tracking-wide">
                      Website Security Assessment Report
                    </span>
                  </div>
                  <span className="px-2 py-0.5 rounded bg-white/10 text-[10px] font-mono text-[#93C5FD]">
                    PDF Export
                  </span>
                </div>

                {/* Report body outline */}
                <div className="p-5 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-[#DCE7F5]">
                    <div>
                      <p className="text-[11px] font-bold uppercase tracking-wider text-[#64748B]">
                        Report Structure
                      </p>
                      <p className="text-sm font-bold text-[#0B1733]">
                        Executive Summary &amp; Technical Findings
                      </p>
                    </div>
                    <span className="px-2.5 py-1 rounded-lg bg-[#EAF2FF] text-[#0866E9] text-xs font-bold border border-[#DCE7F5]">
                      Deterministic Score
                    </span>
                  </div>

                  <div className="space-y-2.5 text-xs text-[#475569]">
                    <div className="flex items-center justify-between px-3 py-2 rounded-lg bg-[#F8FBFF] border border-[#DCE7F5]">
                      <span>1. Category Score Breakdown (5 Pillars)</span>
                      <span className="font-semibold text-[#16A34A]">Included</span>
                    </div>
                    <div className="flex items-center justify-between px-3 py-2 rounded-lg bg-[#F8FBFF] border border-[#DCE7F5]">
                      <span>2. Technical Evidence &amp; Fix Commands</span>
                      <span className="font-semibold text-[#0866E9]">Basic, Pro, Agency</span>
                    </div>
                    <div className="flex items-center justify-between px-3 py-2 rounded-lg bg-[#F8FBFF] border border-[#DCE7F5]">
                      <span>3. Custom Agency Logo, Color &amp; Footer</span>
                      <span className="font-semibold text-[#0B1733]">Agency Plan</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* BLOCK D: Visual Left, Text Right — Team Collaboration & Advanced Security Tools */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          <div className="lg:col-span-6 order-2 lg:order-1 min-w-0">
            <div
              aria-label="Illustrative workspace collaboration and tools overview"
              className="rounded-2xl bg-[#F3F7FF] border border-[#DCE7F5] p-6 sm:p-7 shadow-[0_14px_34px_-16px_rgba(11,23,51,0.12)] space-y-4"
            >
              <div className="flex items-center justify-between gap-2 pb-3 border-b border-[#DCE7F5]">
                <div className="flex items-center gap-2.5">
                  <div className="w-9 h-9 rounded-xl bg-white border border-[#DCE7F5] flex items-center justify-center text-[#0866E9]">
                    <Users className="w-4 h-4" aria-hidden="true" />
                  </div>
                  <div>
                    <p className="text-xs font-extrabold text-[#0B1733]">Workspace Governance &amp; Scale</p>
                    <p className="text-[11px] text-[#64748B]">Entitlement-backed features</p>
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                <div className="p-4 rounded-xl bg-white border border-[#DCE7F5] space-y-1.5">
                  <div className="flex items-center gap-2 text-xs font-bold text-[#0B1733]">
                    <Users className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
                    <span>Team Invites &amp; RBAC</span>
                  </div>
                  <p className="text-xs text-[#475569]">
                    Owner, Admin, Member &amp; Viewer roles. Up to 3 seats on Pro and 15 on Agency.
                  </p>
                </div>

                <div className="p-4 rounded-xl bg-white border border-[#DCE7F5] space-y-1.5">
                  <div className="flex items-center gap-2 text-xs font-bold text-[#0B1733]">
                    <Network className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
                    <span>Deep Multi-Page Crawl</span>
                  </div>
                  <p className="text-xs text-[#475569]">
                    Depth-2 crawl up to 50 pages (Pro) or 100 pages (Agency) across internal assets.
                  </p>
                </div>

                <div className="p-4 rounded-xl bg-white border border-[#DCE7F5] space-y-1.5">
                  <div className="flex items-center gap-2 text-xs font-bold text-[#0B1733]">
                    <GitCompareArrows className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
                    <span>History &amp; Comparison</span>
                  </div>
                  <p className="text-xs text-[#475569]">
                    Compare scans over time with 7d to 365d retention depending on plan.
                  </p>
                </div>

                <div className="p-4 rounded-xl bg-white border border-[#DCE7F5] space-y-1.5">
                  <div className="flex items-center gap-2 text-xs font-bold text-[#0B1733]">
                    <FileText className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
                    <span>Bulk CSV Operations</span>
                  </div>
                  <p className="text-xs text-[#475569]">
                    Import domains via CSV or export your workspace inventory cleanly on Pro &amp; Agency.
                  </p>
                </div>
              </div>
            </div>
          </div>

          <div className="lg:col-span-6 order-1 lg:order-2 space-y-5 min-w-0">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#EAF2FF] border border-[#DCE7F5] text-xs font-bold text-[#0866E9]">
              <Users className="w-3.5 h-3.5" aria-hidden="true" />
              <span>TEAMS &amp; WORKSPACE TOOLS</span>
            </div>

            <h3 className="text-2xl sm:text-3xl font-extrabold text-[#0B1733] tracking-tight leading-tight">
              Manage Websites and Work Together in One Workspace
            </h3>

            <p className="text-sm sm:text-base text-[#475569] leading-relaxed">
              Scale securely as your organization or client roster grows with workspace invitations, role-based access, deep multi-page crawls, and bulk CSV operations.
            </p>

            <ul className="space-y-3 text-sm text-[#334155]">
              <li className="flex items-start gap-2.5">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-1" aria-hidden="true" />
                <span>
                  <strong className="text-[#0B1733]">Plan-based team collaboration:</strong> Invite collaborators cleanly with role permissions on Pro (up to 3 additional seats) and Agency (up to 15 seats).
                </span>
              </li>
              <li className="flex items-start gap-2.5">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-1" aria-hidden="true" />
                <span>
                  <strong className="text-[#0B1733]">Multi-website portfolio:</strong> Register and monitor 1 site on Free, 2 on Basic, 10 on Pro, or up to 100 websites on Agency.
                </span>
              </li>
              <li className="flex items-start gap-2.5">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-1" aria-hidden="true" />
                <span>
                  <strong className="text-[#0B1733]">Deep crawl, history &amp; CSV workflows:</strong> Track progress over time and onboard multiple websites rapidly.
                </span>
              </li>
            </ul>

            <div className="pt-2 flex flex-wrap items-center gap-4">
              <Link
                href="/features/security-health-timeline"
                className="min-h-[44px] inline-flex items-center gap-1.5 text-sm font-bold text-[#0866E9] hover:text-[#0652BD] transition-colors focus-visible:outline-none focus-visible:underline"
              >
                <span>Security Timeline</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
              <Link
                href="/features/scan-comparison"
                className="min-h-[44px] inline-flex items-center gap-1.5 text-sm font-semibold text-[#475569] hover:text-[#0B1733] transition-colors focus-visible:outline-none focus-visible:underline"
              >
                <span>Scan Comparison</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
              <Link
                href="/features/bulk-website-import"
                className="min-h-[44px] inline-flex items-center gap-1.5 text-sm font-semibold text-[#475569] hover:text-[#0B1733] transition-colors focus-visible:outline-none focus-visible:underline"
              >
                <span>Bulk CSV Import</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
