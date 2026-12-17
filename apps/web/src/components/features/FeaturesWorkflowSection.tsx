import React from "react";
import { Activity, ChartNoAxesCombined, Globe, Search } from "lucide-react";

const WORKFLOW_STEPS = [
  {
    step: "01",
    icon: Globe,
    title: "Enter Your Website",
    description: "Add your website domain to begin a security assessment.",
  },
  {
    step: "02",
    icon: Search,
    title: "Run Security Checks",
    description:
      "Review SSL/TLS, security headers, DNS, email authentication, cookies and other supported checks.",
  },
  {
    step: "03",
    icon: ChartNoAxesCombined,
    title: "Review Results & Fix Issues",
    description:
      "Understand your security score, prioritize findings and follow actionable remediation guidance.",
  },
  {
    step: "04",
    icon: Activity,
    title: "Monitor & Track Progress",
    description:
      "Use scheduled monitoring, security alerts and reports to keep track of your website security.",
  },
] as const;

export function FeaturesWorkflowSection() {
  return (
    <section
      id="how-it-works"
      aria-labelledby="features-workflow-heading"
      className="py-16 sm:py-20 lg:py-24 bg-[#F3F7FF] border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        <div className="max-w-3xl mx-auto text-center space-y-3.5">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-white text-[#0866E9] text-xs font-extrabold tracking-[0.06em] uppercase border border-[#DCE7F5] shadow-2xs">
            <span>HOW IT WORKS</span>
          </div>
          <h2
            id="features-workflow-heading"
            className="text-3xl sm:text-4xl font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            Get a Clear Website Security Report in 4 Simple Steps
          </h2>
          <p className="text-base sm:text-lg text-[#475569] leading-relaxed">
            From your first scan to ongoing security improvements, SiteSecura makes website security easier to understand.
          </p>
        </div>

        {/* Connected 4-Step Container */}
        <div className="relative">
          {/* Desktop horizontal connector rail behind step badges */}
          <div
            aria-hidden="true"
            className="hidden lg:block absolute top-12 left-[12.5%] right-[12.5%] h-px bg-gradient-to-r from-[#DCE7F5] via-[#93BDF8] to-[#DCE7F5]"
          />

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 items-stretch">
            {WORKFLOW_STEPS.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.step}
                  className="relative p-6 sm:p-7 rounded-2xl bg-white border border-[#DCE7F5] shadow-[0_10px_28px_-16px_rgba(11,23,51,0.08)] flex flex-col justify-between space-y-4"
                >
                  <div className="space-y-4">
                    <div className="flex items-center justify-between gap-3">
                      <div className="relative z-10 w-12 h-12 rounded-xl bg-[#EAF2FF] text-[#0866E9] border border-[#DCE7F5] flex items-center justify-center shrink-0">
                        <Icon className="w-6 h-6" aria-hidden="true" />
                      </div>
                      <span className="px-2.5 py-1 rounded-full bg-[#F3F7FF] border border-[#DCE7F5] text-xs font-mono font-bold text-[#0866E9]">
                        Step {item.step}
                      </span>
                    </div>

                    <h3 className="text-lg font-bold text-[#0B1733] tracking-tight">
                      {item.title}
                    </h3>
                    <p className="text-sm text-[#475569] leading-relaxed">
                      {item.description}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
