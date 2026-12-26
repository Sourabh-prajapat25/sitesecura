import React from "react";
import Link from "next/link";
import { Building2, Store, Code2, Rocket, ShoppingCart, CheckCircle2, ArrowRight, Users } from "lucide-react";

export function AudienceSection() {
  const audiences = [
    {
      icon: Building2,
      category: "Agency",
      title: "Digital & Web Agencies",
      tagline: "Client Audits & White-Label Reporting",
      href: "/solutions/agencies",
      linkLabel: "Explore Agency Solutions",
      accentBar: "border-t-[#0866E9]",
      tagStyle: "bg-[#EAF2FF] text-[#0866E9] border-[#BFD7FA]",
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
      category: "SMB",
      title: "Small Business Owners",
      tagline: "Jargon-Free Website Protection",
      href: "/solutions/small-businesses",
      linkLabel: "Explore Small Business Security",
      accentBar: "border-t-[#0284C7]/75",
      tagStyle: "bg-sky-50 text-[#0369A1] border-sky-200",
      iconBox: "bg-sky-50 text-[#0284C7] border-sky-200",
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
      category: "Engineering",
      title: "Developers & DevOps",
      tagline: "Config-Ready Fixes for Your Stack",
      href: "/solutions/developers",
      linkLabel: "Explore Developer Tools",
      accentBar: "border-t-indigo-500/75",
      tagStyle: "bg-indigo-50 text-indigo-700 border-indigo-200",
      iconBox: "bg-indigo-50 text-indigo-700 border-indigo-200",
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
      category: "SaaS",
      title: "SaaS Startups",
      tagline: "Compliance Readiness & Vendor Confidence",
      href: "/solutions/saas-startups",
      linkLabel: "Explore SaaS Solutions",
      accentBar: "border-t-purple-500/75",
      tagStyle: "bg-purple-50 text-purple-700 border-purple-200",
      iconBox: "bg-purple-50 text-purple-700 border-purple-200",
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
      category: "Commerce",
      title: "E-Commerce Businesses",
      tagline: "Customer Trust & Session Integrity",
      href: "/solutions/ecommerce",
      linkLabel: "Explore E-Commerce Security",
      accentBar: "border-t-emerald-500/75",
      tagStyle: "bg-emerald-50 text-[#15803D] border-emerald-200",
      iconBox: "bg-emerald-50 text-[#15803D] border-emerald-200",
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
      className="reveal-on-scroll relative overflow-hidden py-14 sm:py-20 lg:py-24 bg-[#F5F8FF] border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 home-subtle-grid" />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 w-[760px] h-[320px] rounded-full bg-[#0866E9]/[0.05] blur-3xl"
      />
      <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-10 sm:mb-14">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-white text-[#0866E9] text-xs font-bold border border-[#CBDDF4] shadow-2xs">
            <Users className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
            <span className="font-mono font-bold">SOLUTIONS</span>
          </div>
          <h2
            id="audiences-heading"
            className="text-3xl sm:text-4xl lg:text-[42px] font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            Built for Teams That Need Security Clarity
          </h2>
          <p className="text-[#475569] text-base sm:text-lg leading-relaxed">
            From single entrepreneurs to enterprise web agencies, SiteSecura adapts to your security workflow with practical tools and clear findings.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-6 gap-5 sm:gap-6 lg:gap-7">
          {audiences.map((aud, idx) => {
            const Icon = aud.icon;
            const isPrimarySpotlight = idx === 0;
            const isWideRow = idx >= 3;
            const spanClass =
              idx < 3
                ? "lg:col-span-2"
                : idx === 4
                ? "md:col-span-2 lg:col-span-3"
                : "lg:col-span-3";
            return (
              <div
                key={idx}
                className={`reveal-card group bg-white p-6 sm:p-7 rounded-2xl border border-t-2 ${aud.accentBar} home-card-interactive flex flex-col justify-between ${spanClass} ${
                  isPrimarySpotlight
                    ? "border-[#93BDF8] shadow-[0_14px_34px_-16px_rgba(8,102,233,0.16)]"
                    : "border-[#DCE7F5] shadow-[0_8px_24px_-16px_rgba(11,23,51,0.08)] hover:border-[#93BDF8] hover:shadow-[0_16px_36px_-16px_rgba(8,102,233,0.16)]"
                }`}
              >
                <div className={isWideRow ? "grid grid-cols-1 sm:grid-cols-12 gap-5 items-start" : "space-y-4"}>
                  <div className={isWideRow ? "sm:col-span-7 space-y-3" : "space-y-3.5"}>
                    <div className="flex items-center justify-between gap-2">
                      <div
                        className={`w-11 h-11 rounded-xl flex items-center justify-center border shadow-2xs group-hover:scale-105 transition-transform duration-200 ${
                          isPrimarySpotlight
                            ? "bg-[#0866E9] text-white border-[#0866E9]"
                            : aud.iconBox || "bg-[#EAF2FF] text-[#0866E9] border-[#DCE7F5]"
                        }`}
                      >
                        <Icon className="w-5 h-5" aria-hidden="true" />
                      </div>
                      <span
                        className={`font-mono text-[10px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full border ${aud.tagStyle}`}
                      >
                        {aud.category}
                      </span>
                    </div>

                    <div>
                      <h3 className="text-xl font-bold text-[#0B1733] tracking-tight">
                        {aud.title}
                      </h3>
                      <span className="text-xs font-bold uppercase tracking-wider text-[#0866E9] block mt-0.5">
                        {aud.tagline}
                      </span>
                    </div>

                    <p className="text-xs sm:text-sm text-[#475569] leading-relaxed">
                      {aud.description}
                    </p>
                  </div>

                  <div
                    className={
                      isWideRow
                        ? "sm:col-span-5 bg-[#F8FBFF] p-4 rounded-xl border border-[#DCE7F5] space-y-2.5"
                        : "space-y-2 pt-3 border-t border-[#DCE7F5]"
                    }
                  >
                    {aud.benefits.map((b, bIdx) => (
                      <div key={bIdx} className="flex items-start gap-2 text-xs text-[#0B1733]">
                        <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-0.5" aria-hidden="true" />
                        <span>{b}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="pt-4 mt-5 border-t border-[#DCE7F5]">
                  <Link
                    href={aud.href}
                    className="min-h-[44px] inline-flex items-center gap-1.5 text-xs font-bold text-[#0866E9] hover:text-[#0652BD] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:rounded-lg px-1 -mx-1"
                  >
                    <span>{aud.linkLabel}</span>
                    <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" aria-hidden="true" />
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
