import React from "react";
import {
  FileText,
  Building2,
  Users,
  FolderKanban,
  UploadCloud,
  Palette,
  ShieldCheck,
  ArrowRight,
} from "lucide-react";
import Link from "next/link";

export function ReportsAgencySection() {
  const capabilities = [
    {
      icon: FileText,
      title: "Executive PDF Reports",
      planBadge: "All Paid Plans",
      metaLabel: "Deliverable",
      metaValue: "Client-Ready PDF",
      accentBar: "border-t-[#0866E9]/75",
      iconStyle: "bg-[#EAF2FF] text-[#0866E9] border-[#BFD7FA]",
      badgeColor: "bg-blue-50 text-blue-700 border-blue-200",
      description:
        "Generate polished PDF security assessments with one click. Includes overall numerical score, category score breakdown, verified findings, and technical remediation directives.",
    },
    {
      icon: Palette,
      title: "Custom White-Label Branding",
      planBadge: "Agency Plan",
      metaLabel: "Deliverable",
      metaValue: "Custom Logo & Colors",
      accentBar: "border-t-purple-500/70",
      iconStyle: "bg-purple-50 text-purple-700 border-purple-200",
      badgeColor: "bg-purple-50 text-purple-700 border-purple-200",
      description:
        "Replace SiteSecura branding with your agency's logo, company name, and custom brand accent colors. Deliver client-ready audits under your own agency identity.",
    },
    {
      icon: FolderKanban,
      title: "Client Grouping & Folders",
      planBadge: "Agency Plan",
      metaLabel: "Workspace",
      metaValue: "Folder Isolation",
      accentBar: "border-t-purple-500/70",
      iconStyle: "bg-purple-50 text-purple-700 border-purple-200",
      badgeColor: "bg-purple-50 text-purple-700 border-purple-200",
      description:
        "Organize up to 100 monitored websites into dedicated client folders. Filter scan histories, monitor overall client posture, and isolate reporting per customer.",
    },
    {
      icon: Users,
      title: "Multi-Seat Team Collaboration",
      planBadge: "Pro (3) & Agency (15)",
      metaLabel: "Governance",
      metaValue: "Role-Based Seats",
      accentBar: "border-t-emerald-500/75",
      iconStyle: "bg-emerald-50 text-[#15803D] border-emerald-200",
      badgeColor: "bg-emerald-50 text-emerald-700 border-emerald-200",
      description:
        "Invite developers, security analysts, and account managers with role-based access controls. Share reports and assign remediation tasks without sharing passwords.",
    },
    {
      icon: UploadCloud,
      title: "Bulk CSV Domain Import & Export",
      planBadge: "Pro & Agency",
      metaLabel: "Operations",
      metaValue: "Portfolio Sync",
      accentBar: "border-t-emerald-500/75",
      iconStyle: "bg-emerald-50 text-[#15803D] border-emerald-200",
      badgeColor: "bg-emerald-50 text-emerald-700 border-emerald-200",
      description:
        "Onboard entire domain portfolios in seconds via CSV import. Export audit findings, score histories, and inventory status into spreadsheets for corporate reporting.",
    },
    {
      icon: ShieldCheck,
      title: "Verified Security Badge",
      planBadge: "Basic, Pro & Agency",
      metaLabel: "Trust Signal",
      metaValue: "Live Status Embed",
      accentBar: "border-t-[#0866E9]/75",
      iconStyle: "bg-[#EAF2FF] text-[#0866E9] border-[#BFD7FA]",
      badgeColor: "bg-blue-50 text-blue-700 border-blue-200",
      description:
        "Embed a live, token-verified security status badge on your website footer to show active HTTPS posture and a passing 70+ security score to visitors.",
    },
  ];

  return (
    <section
      id="agency-reports"
      aria-labelledby="reports-heading"
      className="reveal-on-scroll relative overflow-hidden py-14 sm:py-20 lg:py-24 bg-[#F5F8FF] border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 home-subtle-grid" />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 w-[760px] h-[320px] rounded-full bg-[#0866E9]/[0.05] blur-3xl"
      />
      <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-10 sm:mb-14">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-white text-[#0866E9] text-xs font-bold border border-[#CBDDF4] shadow-2xs">
            <Building2 className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
            <span>Built For Scale &amp; Client Services</span>
          </div>
          <h2
            id="reports-heading"
            className="text-3xl sm:text-4xl lg:text-[42px] font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            Client-Ready Reports &amp; Multi-Domain Management
          </h2>
          <p className="text-[#475569] text-base sm:text-lg leading-relaxed">
            Whether managing a single company flagship or an agency portfolio of hundreds of client domains, SiteSecura scales with your operations.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5 sm:gap-6 mb-10 sm:mb-12">
          {capabilities.map((cap, idx) => {
            const Icon = cap.icon;
            return (
              <div
                key={idx}
                className={`reveal-card group bg-white p-6 sm:p-7 rounded-2xl border border-[#DCE7F5] border-t-2 ${cap.accentBar} shadow-[0_8px_24px_-16px_rgba(11,23,51,0.08)] hover:border-[#93BDF8] hover:shadow-[0_16px_36px_-16px_rgba(8,102,233,0.18)] home-card-interactive space-y-4 flex flex-col justify-between`}
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div
                      className={`w-10 h-10 rounded-xl flex items-center justify-center border shadow-2xs group-hover:scale-105 transition-transform duration-200 ${cap.iconStyle}`}
                    >
                      <Icon className="w-5 h-5" aria-hidden="true" />
                    </div>
                    <span className={`text-[10px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full border ${cap.badgeColor}`}>
                      {cap.planBadge}
                    </span>
                  </div>

                  <h3 className="text-lg font-bold text-[#0B1733] tracking-tight">
                    {cap.title}
                  </h3>
                  <p className="text-xs sm:text-sm text-[#475569] leading-relaxed">
                    {cap.description}
                  </p>
                </div>

                <div className="pt-3 border-t border-[#DCE7F5]/80 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-[#475569]">
                    {cap.metaLabel}
                  </span>
                  <span className="px-2.5 py-0.5 rounded-md bg-[#F5F8FF] border border-[#DCE7F5] text-[11px] font-mono font-semibold text-[#0866E9]">
                    {cap.metaValue}
                  </span>
                </div>
              </div>
            );
          })}
        </div>

        <div className="p-6 sm:p-8 rounded-3xl bg-white border border-[#CBDDF4] border-l-4 border-l-[#0866E9] shadow-[0_16px_40px_-18px_rgba(11,23,51,0.14)] flex flex-col lg:flex-row lg:items-center justify-between gap-5 sm:gap-6">
          <div className="flex items-start gap-3.5">
            <div className="w-10 h-10 rounded-xl bg-[#EAF2FF] text-[#0866E9] border border-[#BFD7FA] flex items-center justify-center shrink-0 mt-0.5">
              <Building2 className="w-5 h-5" aria-hidden="true" />
            </div>
            <div className="space-y-1">
              <h3 className="text-lg sm:text-xl font-bold text-[#0B1733] tracking-tight">
                Looking to deliver white-label security audits to clients?
              </h3>
              <p className="text-xs sm:text-sm text-[#475569] leading-relaxed">
                The Agency plan includes 100 monitored domains, custom PDF branding, 15 team seats, and client grouping.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 shrink-0">
            <Link
              href="/features/white-label-branding"
              className="min-h-[44px] inline-flex items-center justify-center gap-2 px-5 py-2.5 bg-[#F5F8FF] hover:bg-[#EAF2FF] text-[#0B1733] border border-[#DCE7F5] font-semibold rounded-xl text-xs sm:text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9]"
            >
              <span>White-Label Branding</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Link>
            <Link
              href="/pricing"
              className="min-h-[44px] inline-flex items-center justify-center gap-2 px-6 py-2.5 bg-[#0866E9] hover:bg-[#0652BD] text-white font-bold rounded-xl text-xs sm:text-sm transition-all duration-200 shadow-[0_10px_22px_-10px_rgba(8,102,233,0.55)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
            >
              <span>Explore Agency Plan ($99/mo)</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
