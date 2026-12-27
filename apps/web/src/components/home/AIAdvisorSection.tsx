import React from "react";
import {
  BrainCircuit,
  Lightbulb,
  FileText,
  FileCode,
  Zap,
  ShieldCheck,
  CheckCircle2,
  ArrowRight,
} from "lucide-react";
import Link from "next/link";

export function AIAdvisorSection() {
  const aiCapabilities = [
    {
      icon: Lightbulb,
      title: "Plain-English Explanations",
      endpoint: "Finding Deep-Dive",
      meta: "Scan-grounded",
      accentBar: "border-t-[#0866E9]/75",
      iconStyle: "from-[#EAF2FF] via-[#E0F2FE] to-white text-[#0866E9] border-[#BFD7FA]",
      tagStyle: "text-[#0866E9] bg-[#F5F8FF] border-[#DCE7F5]",
      description:
        "Translates complex RFC specifications, cryptographic cipher suites, and DNS syntax into clear explanations your entire team can understand.",
    },
    {
      icon: FileCode,
      title: "Finding-Specific Fix Playbooks",
      endpoint: "Tailored Directives",
      meta: "Stack-specific",
      accentBar: "border-t-[#0284C7]/75",
      iconStyle: "from-cyan-50 via-sky-50 to-white text-[#0284C7] border-cyan-200",
      tagStyle: "text-[#0369A1] bg-sky-50/80 border-sky-200",
      description:
        "Generates exact server configuration snippets for your specific tech stack (Nginx, Apache, Cloudflare, AWS CloudFront, Next.js).",
    },
    {
      icon: FileText,
      title: "Executive Security Summaries",
      endpoint: "Stakeholder Reporting",
      meta: "Brief-ready",
      accentBar: "border-t-indigo-500/70",
      iconStyle: "from-indigo-50 via-blue-50 to-white text-indigo-700 border-indigo-200",
      tagStyle: "text-indigo-700 bg-indigo-50/70 border-indigo-200",
      description:
        "Synthesizes raw scan findings into concise posture briefs suitable for CTOs, product managers, and non-technical stakeholders.",
    },
    {
      icon: Zap,
      title: "Prioritized Remediation Plans",
      endpoint: "Roadmap Sequencing",
      meta: "Impact-ordered",
      accentBar: "border-t-amber-500/75",
      iconStyle: "from-amber-50 via-orange-50/40 to-white text-[#B45309] border-amber-200",
      tagStyle: "text-[#B45309] bg-amber-50/80 border-amber-200",
      description:
        "Ranks identified gaps into immediate quick wins, high-impact fixes, and strategic configuration hardening steps.",
    },
    {
      icon: BrainCircuit,
      title: "Scoped Technical Chat",
      endpoint: "Context-Aware Assistant",
      meta: "Evidence-scoped",
      accentBar: "border-t-[#38BDF8]",
      iconStyle: "from-[#EAF2FF] via-[#E0F2FE] to-white text-[#0866E9] border-[#BFD7FA]",
      tagStyle: "text-[#0866E9] bg-[#F5F8FF] border-[#DCE7F5]",
      description:
        "Ask targeted questions about your verified scan findings. Responses stay grounded in your scan evidence and are validated before display.",
    },
    {
      icon: ShieldCheck,
      title: "Multi-Provider Failover",
      endpoint: "Resilient Architecture",
      meta: "High availability",
      accentBar: "border-t-emerald-500/75",
      iconStyle: "from-emerald-50 via-teal-50/40 to-white text-[#15803D] border-emerald-200",
      tagStyle: "text-[#15803D] bg-emerald-50/80 border-emerald-200",
      description:
        "Backed by multi-provider orchestration with automatic failover across Groq and Google Gemini models for high availability.",
    },
  ];

  return (
    <section
      id="ai-advisor"
      aria-labelledby="ai-advisor-heading"
      className="reveal-on-scroll relative overflow-hidden py-14 sm:py-20 lg:py-24 bg-[#F5F8FF] border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 home-dot-matrix" />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 w-[780px] h-[340px] rounded-full bg-[#0866E9]/[0.05] blur-3xl"
      />
      <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-10 sm:mb-14">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-white text-[#0866E9] text-xs font-bold border border-[#CBDDF4] shadow-2xs">
            <BrainCircuit className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
            <span>AI Security Advisor</span>
          </div>
          <h2
            id="ai-advisor-heading"
            className="text-3xl sm:text-4xl lg:text-[42px] font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            Turn Technical Findings Into Clear Action Plans
          </h2>
          <p className="text-[#475569] text-base sm:text-lg leading-relaxed">
            SiteSecura&apos;s built-in AI Security Advisor contextualizes scan findings, explains technical jargon, and suggests role-scoped configuration guidance for human review.
          </p>
        </div>

        {/* 6 Capability Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5 sm:gap-6 mb-10 sm:mb-12">
          {aiCapabilities.map((cap, idx) => {
            const Icon = cap.icon;
            return (
              <div
                key={idx}
                className={`reveal-card group bg-white p-6 sm:p-7 rounded-2xl border border-[#DCE7F5] border-t-2 ${cap.accentBar} shadow-[0_8px_24px_-16px_rgba(11,23,51,0.08)] hover:border-[#7CB0F8] hover:shadow-[0_16px_36px_-16px_rgba(8,102,233,0.18)] home-card-interactive space-y-4 flex flex-col justify-between`}
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <div
                      className={`w-10 h-10 rounded-xl bg-gradient-to-br ${cap.iconStyle} flex items-center justify-center border shadow-2xs group-hover:scale-105 transition-transform duration-200`}
                    >
                      <Icon className="w-5 h-5" aria-hidden="true" />
                    </div>
                    <span
                      className={`font-mono text-[10px] font-bold uppercase tracking-wider px-2.5 py-1 rounded-md border ${cap.tagStyle}`}
                    >
                      {cap.endpoint}
                    </span>
                  </div>
                  <h3 className="text-lg font-bold text-[#0B1733] tracking-tight">
                    {cap.title}
                  </h3>
                  <p className="text-xs sm:text-sm text-[#475569] leading-relaxed">
                    {cap.description}
                  </p>
                </div>

                <div className="pt-3 border-t border-[#DCE7F5]/80 flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-[#475569]">
                  <span className="px-2 py-0.5 rounded bg-[#F5F8FF] border border-[#DCE7F5] text-[#0B1733] font-semibold">
                    Step {String(idx + 1).padStart(2, "0")}
                  </span>
                  <span className="text-[#0866E9] font-semibold">{cap.meta}</span>
                </div>
              </div>
            );
          })}
        </div>

        {/* Safe, Responsible AI Usage Policy Banner */}
        <div className="p-5 sm:p-6 rounded-2xl bg-white border border-[#CBDDF4] border-l-4 border-l-emerald-500 shadow-[0_12px_30px_-18px_rgba(11,23,51,0.12)] flex flex-col lg:flex-row lg:items-center justify-between gap-5">
          <div className="flex items-start gap-3.5">
            <div className="w-10 h-10 rounded-xl bg-emerald-50 text-[#16A34A] border border-emerald-200 flex items-center justify-center shrink-0 mt-0.5">
              <CheckCircle2 className="w-5 h-5" aria-hidden="true" />
            </div>
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-[#0B1733]">
                  Safe Engineering Architecture
                </span>
                <span className="inline-flex items-center gap-1 text-[10px] font-mono font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-emerald-50 text-[#15803D] border border-emerald-200">
                  <ShieldCheck className="w-3 h-3" aria-hidden="true" />
                  <span>Read-Only Advisory</span>
                </span>
              </div>
              <p className="text-xs sm:text-sm text-[#475569] leading-relaxed">
                SiteSecura AI provides clear analysis and verified configuration snippets for human review. It does not automatically modify your production code, servers, or DNS zones.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 shrink-0">
            <Link
              href="/features/ai-security-advisor"
              className="min-h-[44px] inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold text-[#0B1733] bg-[#F5F8FF] hover:bg-[#EAF2FF] border border-[#DCE7F5] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9]"
            >
              <span>Explore AI Advisor Feature</span>
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
            <Link
              href="/pricing"
              className="min-h-[44px] inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold text-white bg-[#0866E9] hover:bg-[#0652BD] shadow-[0_10px_22px_-10px_rgba(8,102,233,0.55)] transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
            >
              <span>Included in Pro &amp; Agency</span>
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
