import React from "react";
import { Globe, ScanSearch, ClipboardCheck, Wrench, ArrowRight, ArrowDown } from "lucide-react";

export function HowItWorksSection() {
  const steps = [
    {
      step: "01",
      icon: Globe,
      title: "Enter Website URL",
      description:
        "Type your domain name into the scanner bar. No agent installation, code changes, or DNS modifications are required.",
      timing: "Takes under 5 seconds",
      accentBar: "border-t-[#0866E9]/80",
      stepBg: "bg-[#0866E9]",
    },
    {
      step: "02",
      icon: ScanSearch,
      title: "Run Security Scan",
      description:
        "Our passive engine evaluates SSL/TLS encryption, HTTP security headers, DNS & email records, and cookie security flags.",
      timing: "Complete in ~60 seconds",
      accentBar: "border-t-[#0284C7]/80",
      stepBg: "bg-[#0369A1]",
    },
    {
      step: "03",
      icon: ClipboardCheck,
      title: "Review Security Findings",
      description:
        "Inspect your deterministic 0–100 security score paired with categorized issues and clear technical impact explanations.",
      timing: "Deterministic scoring",
      accentBar: "border-t-[#0EA5E9]/85",
      stepBg: "bg-[#075985]",
    },
    {
      step: "04",
      icon: Wrench,
      title: "Follow Recommended Actions",
      description:
        "Apply verified server configuration directives, download client-ready PDF reports, and enable recurring monitoring alerts.",
      timing: "Guided remediation",
      accentBar: "border-t-emerald-500/80",
      stepBg: "bg-[#15803D]",
    },
  ];

  return (
    <section
      id="how-it-works"
      aria-labelledby="how-it-works-heading"
      className="reveal-on-scroll relative overflow-hidden py-14 sm:py-20 lg:py-24 bg-white border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-28 left-1/2 -translate-x-1/2 w-[780px] h-[300px] rounded-full bg-[#0866E9]/[0.04] blur-3xl"
      />
      <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-10 sm:mb-14">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-[#EAF2FF] text-[#0866E9] text-xs font-bold border border-[#CBDDF4] shadow-2xs">
            <span className="font-mono font-bold">4-STEP WORKFLOW</span>
          </div>
          <h2
            id="how-it-works-heading"
            className="text-3xl sm:text-4xl lg:text-[42px] font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            From Website URL to a Clear Security Action Plan
          </h2>
          <p className="text-[#475569] text-base sm:text-lg leading-relaxed">
            SiteSecura simplifies defensive web hygiene into four transparent steps. Discover your posture in seconds and maintain vigilance continuously.
          </p>
        </div>

        <div className="relative max-w-2xl mx-auto lg:max-w-none">
          {/* Desktop step connector rail aligned with w-10 step circle center (24px p-6 + 20px = 44px / top-11) */}
          <div
            aria-hidden="true"
            className="hidden lg:block absolute top-11 left-[11%] right-[11%] h-[2px] bg-[#DCE7F5] overflow-hidden rounded-full"
          >
            <div className="home-flow-connector-bar h-full w-full bg-gradient-to-r from-[#0866E9] via-[#38BDF8] to-[#16A34A]" />
          </div>

          <ol className="grid grid-cols-1 lg:grid-cols-4 gap-1.5 lg:gap-6 relative z-10">
            {steps.map((s, idx) => {
              const Icon = s.icon;
              const isLast = idx === steps.length - 1;
              return (
                <li key={s.step} className="relative flex flex-col">
                  <div
                    className={`reveal-card relative flex-1 bg-[#F8FBFF] p-6 rounded-2xl border border-[#DCE7F5] border-t-2 ${s.accentBar} shadow-[0_8px_24px_-16px_rgba(11,23,51,0.08)] flex flex-col justify-between space-y-5 hover:border-[#93BDF8] hover:shadow-[0_16px_36px_-16px_rgba(8,102,233,0.18)] home-card-interactive`}
                  >
                    <div className="space-y-4">
                      <div className="flex items-center justify-between gap-3">
                        <span
                          className={`inline-flex items-center justify-center w-10 h-10 rounded-full ${s.stepBg} text-white font-mono text-sm font-extrabold shadow-sm ring-4 ring-[#F8FBFF]`}
                        >
                          {s.step}
                        </span>
                        <div className="w-11 h-11 rounded-xl bg-white text-[#0866E9] flex items-center justify-center border border-[#CBDDF4] shadow-2xs">
                          <Icon className="w-5 h-5" aria-hidden="true" />
                        </div>
                      </div>

                      <div>
                        <h3 className="text-lg font-bold text-[#0B1733] tracking-tight">
                          {s.title}
                        </h3>
                        <p className="text-xs sm:text-sm text-[#475569] leading-relaxed mt-2">
                          {s.description}
                        </p>
                      </div>
                    </div>

                    <div className="pt-3.5 border-t border-[#DCE7F5] flex items-center justify-between text-[11px] font-bold text-[#0866E9] uppercase tracking-wider">
                      <span>{s.timing}</span>
                      <span className="font-mono text-[#475569] text-[10px]">
                        0{idx + 1}/04
                      </span>
                    </div>
                  </div>

                  {/* Desktop between-card directional connector badge aligned on top-11 rail */}
                  {!isLast && (
                    <div
                      aria-hidden="true"
                      className="hidden lg:flex absolute top-[32px] left-[calc(100%+12px)] -translate-x-1/2 w-6 h-6 rounded-full bg-white border border-[#BFD7FA] shadow-2xs items-center justify-center z-20"
                    >
                      <ArrowRight className="w-3.5 h-3.5 text-[#0866E9]" />
                    </div>
                  )}

                  {/* Mobile & tablet vertical pipeline connector */}
                  {!isLast && (
                    <div aria-hidden="true" className="flex lg:hidden flex-col items-center py-0.5">
                      <div className="w-[2px] h-2.5 bg-[#BFD7FA]" />
                      <span className="w-7 h-7 rounded-full bg-[#EAF2FF] border border-[#BFD7FA] flex items-center justify-center text-[#0866E9] shadow-2xs">
                        <ArrowDown className="w-3.5 h-3.5" />
                      </span>
                      <div className="w-[2px] h-2.5 bg-[#BFD7FA]" />
                    </div>
                  )}
                </li>
              );
            })}
          </ol>
        </div>
      </div>
    </section>
  );
}
