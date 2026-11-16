import React from "react";
import { Building2, Store, Code2, Rocket, ShoppingCart, CheckCircle2 } from "lucide-react";

export function AudienceSection() {
  const audiences = [
    {
      icon: Building2,
      title: "Digital & Web Agencies",
      tagline: "Client Audits & White-Label Reporting",
      description:
        "Deliver professional, branded PDF security assessments to prospects and retainers. Monitor multi-client portfolios from one central dashboard.",
      benefits: [
        "White-label PDF reports with your agency logo",
        "Multi-domain client folders (up to 100 sites)",
        "Demonstrate security value to clients on retainers",
      ],
    },
    {
      icon: Store,
      title: "Small Business Owners",
      tagline: "Jargon-Free Website Protection",
      description:
        "Protect your company website and reputation without hiring a full-time cybersecurity consultant. Receive simple, plain-English guidance and timely SSL renewal alerts.",
      benefits: [
        "Zero technical security jargon",
        "Automated alerts before SSL certificates expire",
        "Embeddable Verified Security Badge builds trust",
      ],
    },
    {
      icon: Code2,
      title: "Developers & DevOps",
      tagline: "Config-Ready Fixes for Your Stack",
      description:
        "Validate server response headers and TLS configurations across staging and production. Copy tested configuration blocks for Nginx, Apache, Caddy, and Cloudflare.",
      benefits: [
        "Tested server directives ready to copy-paste",
        "Quick verification after new releases & deployments",
        "Deterministic scores eliminate subjective debates",
      ],
    },
    {
      icon: Rocket,
      title: "SaaS Startups",
      tagline: "Compliance Readiness & Vendor Confidence",
      description:
        "Establish an authoritative security posture baseline for enterprise vendor questionnaires, security assessments, and investor diligence.",
      benefits: [
        "Enforce HSTS and CSP browser boundaries",
        "DMARC & SPF protection against domain spoofing",
        "Historical audit trails for compliance validation",
      ],
    },
    {
      icon: ShoppingCart,
      title: "E-Commerce Businesses",
      tagline: "Customer Trust & Session Integrity",
      description:
        "Safeguard customer checkout flows and session tokens. Ensure payment pages enforce strict transport encryption and cookies cannot be intercepted.",
      benefits: [
        "Rigorous cookie flag inspection (Secure, HttpOnly)",
        "Strict HTTPS enforcement on checkout routes",
        "Prevent brand hijacking via email spoofing",
      ],
    },
  ];

  return (
    <section
      id="who-its-for"
      aria-labelledby="audiences-heading"
      className="reveal-on-scroll py-16 sm:py-20 lg:py-24 bg-white border-b border-slate-200/80 scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-14">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-100/80 text-blue-800 text-xs font-bold border border-blue-200">
            <span className="font-mono font-bold">SOLUTIONS</span>
          </div>
          <h2
            id="audiences-heading"
            className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-[#071426] tracking-tight leading-tight"
          >
            Built for Teams That Need Security Clarity
          </h2>
          <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
            From single entrepreneurs to enterprise web agencies, SiteSecura adapts to your security workflow with practical tools and clear findings.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
          {audiences.map((aud, idx) => {
            const Icon = aud.icon;
            return (
              <div
                key={idx}
                className="reveal-card bg-[#F5F8FC] p-8 rounded-2xl border border-slate-200 shadow-xs hover:border-blue-400 hover:shadow-lg hover:-translate-y-1 transition-all duration-200 space-y-5 flex flex-col justify-between"
              >
                <div className="space-y-4">
                  <div className="w-12 h-12 rounded-xl bg-white text-[#1677FF] flex items-center justify-center border border-slate-200 shadow-2xs">
                    <Icon className="w-6 h-6" />
                  </div>

                  <div>
                    <h3 className="text-xl font-bold text-[#071426] tracking-tight">
                      {aud.title}
                    </h3>
                    <span className="text-xs font-bold uppercase tracking-wider text-[#1677FF]">
                      {aud.tagline}
                    </span>
                  </div>

                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                    {aud.description}
                  </p>

                  <div className="space-y-2 pt-2 border-t border-slate-200/80">
                    {aud.benefits.map((b, bIdx) => (
                      <div key={bIdx} className="flex items-start gap-2 text-xs text-slate-700">
                        <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                        <span>{b}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
