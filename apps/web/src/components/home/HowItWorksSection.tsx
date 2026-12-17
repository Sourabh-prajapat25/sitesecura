import React from "react";
import { Globe, ScanSearch, FileText, ArrowRight } from "lucide-react";

export function HowItWorksSection() {
  const steps = [
    {
      step: "01",
      icon: Globe,
      title: "Enter Your Website",
      description:
        "Simply type your domain name into the scanner. No agent installation, code changes, or DNS modifications are required.",
      timing: "Takes under 5 seconds",
    },
    {
      step: "02",
      icon: ScanSearch,
      title: "Run a Security Scan",
      description:
        "Our engine executes non-intrusive network-level checks across SSL/TLS encryption, HTTP security headers, DNS authentication, and cookie flags.",
      timing: "Complete in 60 seconds",
    },
    {
      step: "03",
      icon: FileText,
      title: "Review Your Security Report and Recommendations",
      description:
        "Review your deterministic 0–100 score and categorized findings, apply verified configuration snippets, and enable automated monitoring alerts.",
      timing: "Deterministic scoring & alerts",
    },
  ];

  return (
    <section
      id="how-it-works"
      aria-labelledby="how-it-works-heading"
      className="reveal-on-scroll py-14 sm:py-20 lg:py-24 bg-white border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-10 sm:mb-14">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-[#EAF2FF] text-[#0866E9] text-xs font-bold border border-[#DCE7F5]">
            <span className="font-mono font-bold">3-STEP WORKFLOW</span>
          </div>
          <h2
            id="how-it-works-heading"
            className="text-3xl sm:text-4xl lg:text-[42px] font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            From Website URL to a Clear Security Action Plan
          </h2>
          <p className="text-[#475569] text-base sm:text-lg leading-relaxed">
            SiteSecura simplifies defensive web hygiene into three clear steps. Discover your posture in seconds and maintain vigilance automatically.
          </p>
        </div>

        <div className="relative grid grid-cols-1 lg:grid-cols-3 gap-6 lg:gap-8">
          {/* Desktop step connector rail */}
          <div
            aria-hidden="true"
            className="hidden lg:block absolute top-11 left-[18%] right-[18%] h-[2px] bg-[#93BDF8]/65"
          />

          {steps.map((s, idx) => {
            const Icon = s.icon;
            return (
              <div
                key={idx}
                className="reveal-card relative z-10 bg-[#F8FBFF] p-6 sm:p-7 rounded-2xl border border-[#DCE7F5] shadow-[0_8px_24px_-16px_rgba(11,23,51,0.08)] flex flex-col justify-between space-y-5 hover:border-[#93BDF8] hover:shadow-[0_14px_32px_-16px_rgba(8,102,233,0.18)] hover:-translate-y-1 transition-all duration-200"
              >
                <div className="space-y-4">
                  <div className="flex items-center justify-between gap-3">
                    <span className="inline-flex items-center justify-center w-10 h-10 rounded-full bg-[#0866E9] text-white font-mono text-sm font-extrabold shadow-sm shadow-[#0866E9]/25">
                      {s.step}
                    </span>
                    <div className="w-11 h-11 rounded-xl bg-white text-[#0866E9] flex items-center justify-center border border-[#DCE7F5] shadow-2xs">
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
                  {idx < steps.length - 1 && (
                    <ArrowRight className="w-3.5 h-3.5 hidden lg:block text-[#93BDF8]" aria-hidden="true" />
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
