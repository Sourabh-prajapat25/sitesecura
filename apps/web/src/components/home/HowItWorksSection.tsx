import React from "react";
import { Search, ShieldAlert, FileText, CheckCircle2 } from "lucide-react";

export function HowItWorksSection() {
  const steps = [
    {
      step: "01",
      icon: Search,
      title: "Enter Your Website",
      description:
        "Simply type your domain name into the scanner. No agent installation, code changes, or DNS modifications are required.",
    },
    {
      step: "02",
      icon: ShieldAlert,
      title: "Run Passive Checks",
      description:
        "Our engine executes non-intrusive network-level checks across SSL/TLS encryption, HTTP security headers, DNS authentication, and cookie flags.",
    },
    {
      step: "03",
      icon: FileText,
      title: "Understand Your Findings",
      description:
        "Review your deterministic 0–100 score and categorized findings. Every issue explains exact risk rationale without confusing jargon.",
    },
    {
      step: "04",
      icon: CheckCircle2,
      title: "Fix and Monitor",
      description:
        "Apply verified configuration snippets to your web server, re-scan to verify score recovery, and enable automated daily monitoring.",
    },
  ];

  return (
    <section
      id="how-it-works"
      aria-labelledby="how-it-works-heading"
      className="reveal-on-scroll py-16 sm:py-20 lg:py-24 bg-[#F5F8FC] border-b border-slate-200/80 scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-14">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-100/80 text-blue-800 text-xs font-bold border border-blue-200">
            <span className="font-mono font-bold">4-STEP WORKFLOW</span>
          </div>
          <h2
            id="how-it-works-heading"
            className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-[#071426] tracking-tight leading-tight"
          >
            From Website URL to a Clear Security Action Plan
          </h2>
          <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
            SiteSecura simplifies defensive web hygiene into four frictionless steps. Discover your posture in seconds and maintain vigilance automatically.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {steps.map((s, idx) => {
            const Icon = s.icon;
            return (
              <div
                key={idx}
                className="reveal-card bg-white p-7 rounded-2xl border border-slate-200 shadow-xs relative flex flex-col justify-between space-y-4 hover:border-blue-400 hover:shadow-lg hover:-translate-y-1 transition-all duration-200"
              >
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-3xl font-black text-slate-200">
                      {s.step}
                    </span>
                    <div className="w-10 h-10 rounded-xl bg-blue-50 text-[#1677FF] flex items-center justify-center border border-blue-100">
                      <Icon className="w-5 h-5" />
                    </div>
                  </div>

                  <div>
                    <h3 className="text-lg font-bold text-[#071426] tracking-tight">
                      {s.title}
                    </h3>
                    <p className="text-xs sm:text-sm text-slate-600 leading-relaxed mt-2">
                      {s.description}
                    </p>
                  </div>
                </div>

                <div className="pt-3 border-t border-slate-100 text-[11px] font-bold text-blue-600 uppercase tracking-wider">
                  {idx === 0 && "Takes under 5 seconds"}
                  {idx === 1 && "Complete in 60 seconds"}
                  {idx === 2 && "Deterministic scoring"}
                  {idx === 3 && "Automated background alerts"}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
