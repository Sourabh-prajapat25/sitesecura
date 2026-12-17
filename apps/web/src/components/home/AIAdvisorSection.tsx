import React from "react";
import { BrainCircuit, MessageSquare, FileText, FileCode, Zap, ShieldCheck, CheckCircle2, ArrowRight } from "lucide-react";
import Link from "next/link";

export function AIAdvisorSection() {
  const aiCapabilities = [
    {
      icon: MessageSquare,
      title: "Plain-English Explanations",
      endpoint: "Finding Deep-Dive",
      description:
        "Translates complex RFC specifications, cryptographic cipher suites, and DNS syntax into clear explanations your entire team can understand.",
    },
    {
      icon: FileCode,
      title: "Finding-Specific Fix Playbooks",
      endpoint: "Tailored Directives",
      description:
        "Generates exact server configuration snippets for your specific tech stack (Nginx, Apache, Cloudflare, AWS CloudFront, Next.js).",
    },
    {
      icon: FileText,
      title: "Executive Security Summaries",
      endpoint: "Stakeholder Reporting",
      description:
        "Synthesizes raw scan findings into concise posture briefs suitable for CTOs, product managers, and non-technical stakeholders.",
    },
    {
      icon: Zap,
      title: "Prioritized Remediation Plans",
      endpoint: "Roadmap Sequencing",
      description:
        "Ranks identified gaps into immediate quick wins, high-impact fixes, and strategic configuration hardening steps.",
    },
    {
      icon: BrainCircuit,
      title: "Scoped Technical Chat",
      endpoint: "Context-Aware Assistant",
      description:
        "Ask targeted questions about your verified scan findings. Responses stay grounded in your scan evidence and are validated before display.",
    },
    {
      icon: ShieldCheck,
      title: "Multi-Provider Failover",
      endpoint: "Resilient Architecture",
      description:
        "Backed by multi-provider orchestration with automatic failover across Groq and Google Gemini models for high availability.",
    },
  ];

  return (
    <section
      id="ai-advisor"
      aria-labelledby="ai-advisor-heading"
      className="reveal-on-scroll py-14 sm:py-20 lg:py-24 bg-[#F5F8FF] border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-10 sm:mb-14">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-white text-[#0866E9] text-xs font-bold border border-[#DCE7F5] shadow-2xs">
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
                className="reveal-card bg-white p-6 sm:p-7 rounded-2xl border border-[#DCE7F5] shadow-[0_8px_24px_-16px_rgba(11,23,51,0.08)] hover:border-[#93BDF8] hover:shadow-[0_14px_32px_-16px_rgba(8,102,233,0.18)] hover:-translate-y-1 transition-all duration-200 space-y-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="w-10 h-10 rounded-xl bg-[#EAF2FF] text-[#0866E9] flex items-center justify-center border border-[#DCE7F5]">
                    <Icon className="w-5 h-5" aria-hidden="true" />
                  </div>
                  <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#475569] bg-[#F5F8FF] px-2.5 py-1 rounded-md border border-[#DCE7F5]">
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
            );
          })}
        </div>

        {/* Safe, Responsible AI Usage Policy Banner */}
        <div className="p-5 sm:p-6 rounded-2xl bg-white border border-[#DCE7F5] shadow-2xs flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="w-9 h-9 rounded-xl bg-emerald-50 text-[#16A34A] border border-emerald-200 flex items-center justify-center shrink-0 mt-0.5">
              <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
            </div>
            <div className="space-y-0.5">
              <span className="text-xs font-bold uppercase tracking-wider text-[#0B1733]">
                Safe Engineering Architecture
              </span>
              <p className="text-xs sm:text-sm text-[#475569]">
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
              className="min-h-[44px] inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold text-white bg-[#0866E9] hover:bg-[#0652BD] shadow-sm shadow-[#0866E9]/20 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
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
