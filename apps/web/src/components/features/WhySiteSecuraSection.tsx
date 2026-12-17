import React from "react";
import {
  Activity,
  ChartNoAxesCombined,
  FileText,
  PanelsTopLeft,
  ShieldCheck,
  Wrench,
} from "lucide-react";

const BENEFITS = [
  {
    icon: ShieldCheck,
    title: "Clear Security Insights",
    description:
      "Deterministic 0–100 security scoring and clear severity tiers replace guesswork and vague alerts.",
  },
  {
    icon: Wrench,
    title: "Actionable Guidance",
    description:
      "Prioritized remediation recommendations paired with ready-to-use server configuration snippets.",
  },
  {
    icon: Activity,
    title: "Scheduled Monitoring",
    description:
      "Recurring weekly or daily security checks plus visibility into uptime incidents and next run windows.",
  },
  {
    icon: ChartNoAxesCombined,
    title: "Track Security Improvements",
    description:
      "Monitor posture history over time and compare past scans side-by-side to verify every fix.",
  },
  {
    icon: PanelsTopLeft,
    title: "Organized Website Management",
    description:
      "Manage one domain or a multi-site organization portfolio cleanly up to your subscription allowance.",
  },
  {
    icon: FileText,
    title: "Professional Reporting",
    description:
      "Generate downloadable PDF audit reports and apply custom Agency white-label branding where eligible.",
  },
] as const;

export function WhySiteSecuraSection() {
  return (
    <section
      id="why-sitesecura"
      aria-labelledby="why-sitesecura-heading"
      className="py-16 sm:py-20 lg:py-24 bg-white border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        <div className="max-w-3xl mx-auto text-center space-y-3.5">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-[#EAF2FF] text-[#0866E9] text-xs font-extrabold tracking-[0.06em] uppercase border border-[#DCE7F5]">
            <span>WHY SITESECURA</span>
          </div>
          <h2
            id="why-sitesecura-heading"
            className="text-3xl sm:text-4xl font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            More Than a Scan — A Complete Website Security Solution
          </h2>
          <p className="text-base sm:text-lg text-[#475569] leading-relaxed">
            Built to help website owners and teams understand security risks and take practical action.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 items-stretch">
          {BENEFITS.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.title}
                className="p-6 sm:p-7 rounded-2xl bg-[#F8FBFF] border border-[#DCE7F5] space-y-3.5 hover:bg-white hover:border-[#93BDF8] hover:shadow-[0_12px_30px_-16px_rgba(8,102,233,0.14)] transition-all duration-200 motion-reduce:transition-none"
              >
                <div className="w-11 h-11 rounded-xl bg-white border border-[#DCE7F5] text-[#0866E9] flex items-center justify-center shadow-2xs">
                  <Icon className="w-5 h-5" aria-hidden="true" />
                </div>
                <h3 className="text-lg font-bold text-[#0B1733] tracking-tight">
                  {item.title}
                </h3>
                <p className="text-sm text-[#475569] leading-relaxed">
                  {item.description}
                </p>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
