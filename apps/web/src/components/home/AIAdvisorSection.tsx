import React from "react";
import { Sparkles, MessageSquare, FileText, CheckCircle2, Shield, ArrowRight } from "lucide-react";
import Link from "next/link";

export function AIAdvisorSection() {
  const aiCapabilities = [
    {
      title: "Plain-English Explanations",
      endpoint: "Finding Deep-Dive",
      description:
        "Translates complex RFC specifications, cryptographic cipher suites, and DNS syntax into clear explanations your entire team can understand.",
    },
    {
      title: "Finding-Specific Fix Playbooks",
      endpoint: "Tailored Directives",
      description:
        "Generates exact server configuration snippets for your specific tech stack (Nginx, Apache, Cloudflare, AWS CloudFront, Next.js).",
    },
    {
      title: "Executive Security Summaries",
      endpoint: "Stakeholder Reporting",
      description:
        "Synthesizes raw scan findings into concise posture briefs suitable for CTOs, product managers, and non-technical stakeholders.",
    },
    {
      title: "Prioritized Remediation Plans",
      endpoint: "Roadmap Sequencing",
      description:
        "Ranks identified gaps into immediate quick wins, high-impact fixes, and strategic configuration hardening steps.",
    },
    {
      title: "Scoped Technical Chat",
      endpoint: "Context-Aware Assistant",
      description:
        "Ask targeted questions about your verified scan findings. The assistant is strictly constrained to your actual scan evidence to eliminate hallucinations.",
    },
    {
      title: "Multi-Provider Failover",
      endpoint: "Resilient Architecture",
      description:
        "Backed by multi-model orchestration with automatic failover across Claude, Gemini, and OpenAI models for high availability.",
    },
  ];

  return (
    <section
      id="ai-advisor"
      aria-labelledby="ai-advisor-heading"
      className="reveal-on-scroll py-16 sm:py-20 lg:py-24 bg-[#F5F8FC] border-b border-slate-200/80 scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-14">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-100/80 text-indigo-800 text-xs font-bold border border-indigo-200">
            <Sparkles className="w-3.5 h-3.5 text-indigo-600" />
            <span>AI Security Advisor</span>
          </div>
          <h2
            id="ai-advisor-heading"
            className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-[#071426] tracking-tight leading-tight"
          >
            Turn Technical Findings Into Clear Action Plans
          </h2>
          <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
            SiteSecura&apos;s built-in AI Security Advisor contextualizes scan findings, eliminates technical jargon, and generates verified configuration guidance for your developers.
          </p>
        </div>

        {/* 6 Capability Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mb-12">
          {aiCapabilities.map((cap, idx) => (
            <div
              key={idx}
              className="reveal-card bg-white p-7 rounded-2xl border border-slate-200 shadow-xs hover:border-indigo-400 hover:shadow-md hover:-translate-y-1 transition-all duration-200 space-y-3"
            >
              <div className="flex items-center justify-between">
                <div className="w-9 h-9 rounded-xl bg-indigo-50 text-indigo-600 flex items-center justify-center border border-indigo-100">
                  <Sparkles className="w-4 h-4" />
                </div>
                <span className="font-mono text-[10px] font-bold uppercase tracking-wider text-slate-400 bg-slate-50 px-2 py-0.5 rounded border border-slate-200">
                  {cap.endpoint}
                </span>
              </div>
              <h3 className="text-lg font-bold text-[#071426] tracking-tight">
                {cap.title}
              </h3>
              <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                {cap.description}
              </p>
            </div>
          ))}
        </div>

        {/* Safe, Responsible AI Usage Policy Banner */}
        <div className="p-6 rounded-2xl bg-white border border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="w-8 h-8 rounded-lg bg-emerald-100 text-emerald-700 flex items-center justify-center shrink-0 mt-0.5">
              <CheckCircle2 className="w-4 h-4" />
            </div>
            <div className="space-y-0.5">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-900">
                Safe Engineering Architecture
              </span>
              <p className="text-xs text-slate-500">
                SiteSecura AI provides clear analysis and verified configuration snippets for human review. It does not automatically modify your production code, servers, or DNS zones.
              </p>
            </div>
          </div>

          <Link
            href="/pricing"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-indigo-700 bg-indigo-50 hover:bg-indigo-100 border border-indigo-200 shrink-0 transition-colors"
          >
            <span>Included in Pro & Agency</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </div>
    </section>
  );
}
