import React from "react";
import { FileText, Building2, Users, FolderKanban, UploadCloud, Palette, ArrowRight } from "lucide-react";
import Link from "next/link";

export function ReportsAgencySection() {
  const capabilities = [
    {
      icon: FileText,
      title: "Executive PDF Reports",
      planBadge: "All Paid Plans",
      badgeColor: "bg-blue-50 text-blue-700 border-blue-200",
      description:
        "Generate polished PDF security assessments with one click. Includes overall numerical score, category score breakdown, verified findings, and technical remediation directives.",
    },
    {
      icon: Palette,
      title: "Custom White-Label Branding",
      planBadge: "Agency Plan",
      badgeColor: "bg-purple-50 text-purple-700 border-purple-200",
      description:
        "Replace SiteSecura branding with your agency's logo, company name, and custom brand accent colors. Deliver client-ready audits under your own agency identity.",
    },
    {
      icon: FolderKanban,
      title: "Client Grouping & Folders",
      planBadge: "Agency Plan",
      badgeColor: "bg-purple-50 text-purple-700 border-purple-200",
      description:
        "Organize up to 100 monitored websites into dedicated client folders. Filter scan histories, monitor overall client posture, and isolate reporting per customer.",
    },
    {
      icon: Users,
      title: "Multi-Seat Team Collaboration",
      planBadge: "Pro (3) & Agency (15)",
      badgeColor: "bg-emerald-50 text-emerald-700 border-emerald-200",
      description:
        "Invite developers, security analysts, and account managers with role-based access controls. Share reports and assign remediation tasks without sharing passwords.",
    },
    {
      icon: UploadCloud,
      title: "Bulk CSV Domain Import & Export",
      planBadge: "Pro & Agency",
      badgeColor: "bg-emerald-50 text-emerald-700 border-emerald-200",
      description:
        "Onboard entire domain portfolios in seconds via CSV import. Export audit findings, score histories, and inventory status into spreadsheets for corporate reporting.",
    },
    {
      icon: Building2,
      title: "Verified Security Badge",
      planBadge: "Basic, Pro & Agency",
      badgeColor: "bg-blue-50 text-blue-700 border-blue-200",
      description:
        "Embed a live, cryptographically signed security seal on your website to demonstrate active defensive posture and HTTPS verification to visitors and prospects.",
    },
  ];

  return (
    <section
      id="agency-reports"
      aria-labelledby="reports-heading"
      className="reveal-on-scroll py-16 sm:py-20 lg:py-24 bg-white border-b border-slate-200/80 scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-14">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-100/80 text-blue-800 text-xs font-bold border border-blue-200">
            <Building2 className="w-3.5 h-3.5 text-[#1677FF]" />
            <span>Built For Scales & Client Services</span>
          </div>
          <h2
            id="reports-heading"
            className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-[#071426] tracking-tight leading-tight"
          >
            Client-Ready Reports & Multi-Domain Management
          </h2>
          <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
            Whether managing a single company flagship or an agency portfolio of hundreds of client domains, SiteSecura scales with your operations.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mb-12">
          {capabilities.map((cap, idx) => {
            const Icon = cap.icon;
            return (
              <div
                key={idx}
                className="reveal-card bg-[#F5F8FC] p-7 rounded-2xl border border-slate-200 shadow-xs hover:border-blue-400 hover:shadow-md hover:-translate-y-1 transition-all duration-200 space-y-4 flex flex-col justify-between"
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="w-10 h-10 rounded-xl bg-white text-[#1677FF] flex items-center justify-center border border-slate-200 shadow-2xs">
                      <Icon className="w-5 h-5" />
                    </div>
                    <span className={`text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full border ${cap.badgeColor}`}>
                      {cap.planBadge}
                    </span>
                  </div>

                  <h3 className="text-lg font-bold text-[#071426] tracking-tight">
                    {cap.title}
                  </h3>
                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                    {cap.description}
                  </p>
                </div>
              </div>
            );
          })}
        </div>

        <div className="p-8 rounded-3xl bg-[#071426] text-white flex flex-col lg:flex-row lg:items-center justify-between gap-6">
          <div className="space-y-1">
            <h3 className="text-xl font-bold tracking-tight">
              Looking to deliver white-label security audits to clients?
            </h3>
            <p className="text-xs sm:text-sm text-slate-300">
              The Agency plan includes 100 monitored domains, custom PDF branding, 15 team seats, and client grouping.
            </p>
          </div>

          <Link
            href="/pricing"
            className="inline-flex items-center justify-center gap-2 px-6 py-3 bg-[#1677FF] hover:bg-blue-600 active:bg-blue-700 text-white font-bold rounded-xl text-xs sm:text-sm transition-colors shrink-0 shadow-md shadow-blue-500/20"
          >
            <span>Explore Agency Plan ($99/mo)</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </div>
    </section>
  );
}
