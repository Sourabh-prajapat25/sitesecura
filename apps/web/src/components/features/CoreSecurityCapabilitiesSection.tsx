import React from "react";
import Link from "next/link";
import { ArrowRight, Code2, Cookie, Globe, Lock, Mail, ShieldCheck } from "lucide-react";

const CORE_CAPABILITIES = [
  {
    id: "ssl",
    icon: Lock,
    iconBg: "bg-[#EAF2FF] text-[#0866E9] border-[#DCE7F5]",
    title: "SSL/TLS Analysis",
    description:
      "Verify certificate validity, certificate expiry, HTTPS availability and modern TLS configuration.",
    href: "/tools/ssl-checker",
    ctaLabel: "Try SSL Checker",
  },
  {
    id: "headers",
    icon: Code2,
    iconBg: "bg-sky-50 text-[#0284C7] border-sky-200/80",
    title: "Security Headers",
    description:
      "Inspect essential website security headers such as CSP, HSTS, X-Frame-Options and more.",
    href: "/tools/security-headers-checker",
    ctaLabel: "Check Security Headers",
  },
  {
    id: "email",
    icon: Mail,
    iconBg: "bg-emerald-50 text-[#16A34A] border-emerald-200/80",
    title: "Email Authentication",
    description:
      "Review SPF and DMARC DNS configuration, DNSSEC status, and receive DKIM configuration guidance to reduce domain spoofing risks.",
    href: "/tools/email-security-checker",
    ctaLabel: "Check Email Security",
  },
  {
    id: "dns",
    icon: Globe,
    iconBg: "bg-[#EAF2FF] text-[#0866E9] border-[#DCE7F5]",
    title: "DNS Security",
    description:
      "Inspect DNS records, nameserver configuration, SPF, DMARC and DNSSEC-related security signals.",
    href: "/tools/dns-checker",
    ctaLabel: "Explore DNS Checker",
  },
  {
    id: "cookies",
    icon: Cookie,
    iconBg: "bg-amber-50 text-[#D97706] border-amber-200/80",
    title: "Cookie Security",
    description:
      "Review cookie security attributes such as Secure, HttpOnly and SameSite.",
    href: "/tools/website-security-checker",
    ctaLabel: "Check Website Security",
  },
  {
    id: "scoring",
    icon: ShieldCheck,
    iconBg: "bg-emerald-50 text-[#16A34A] border-emerald-200/80",
    title: "Security Score & Reports",
    description:
      "Understand your website security posture through a deterministic 0–100 score, prioritized findings and actionable reports.",
    href: "/tools/website-security-checker",
    ctaLabel: "Run Free Security Scan",
  },
] as const;

export function CoreSecurityCapabilitiesSection() {
  return (
    <section
      id="core-capabilities"
      aria-labelledby="core-capabilities-heading"
      className="py-16 sm:py-20 lg:py-24 bg-white border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        {/* Section Heading */}
        <div className="max-w-3xl mx-auto text-center space-y-3.5">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-[#EAF2FF] text-[#0866E9] text-xs font-extrabold tracking-[0.06em] uppercase border border-[#DCE7F5]">
            <span>CORE CAPABILITIES</span>
          </div>
          <h2
            id="core-capabilities-heading"
            className="text-3xl sm:text-4xl font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            Everything You Need to Assess &amp; Improve Website Security
          </h2>
          <p className="text-base sm:text-lg text-[#475569] leading-relaxed">
            Comprehensive security checks, clear insights, and actionable recommendations.
          </p>
        </div>

        {/* 6 Balanced Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 items-stretch">
          {CORE_CAPABILITIES.map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.id}
                className="group p-6 sm:p-7 rounded-2xl bg-white border border-[#DCE7F5] shadow-[0_10px_28px_-16px_rgba(11,23,51,0.08)] hover:border-[#93BDF8] hover:shadow-[0_16px_36px_-16px_rgba(8,102,233,0.16)] hover:-translate-y-0.5 transition-all duration-200 motion-reduce:transition-none flex flex-col justify-between"
              >
                <div className="space-y-4">
                  <div
                    className={`w-12 h-12 rounded-xl border flex items-center justify-center transition-transform duration-200 group-hover:scale-105 motion-reduce:transition-none ${item.iconBg}`}
                  >
                    <Icon className="w-6 h-6" aria-hidden="true" />
                  </div>
                  <h3 className="text-lg sm:text-xl font-bold text-[#0B1733] tracking-tight">
                    {item.title}
                  </h3>
                  <p className="text-sm text-[#475569] leading-relaxed">
                    {item.description}
                  </p>
                </div>

                <div className="pt-5 mt-6 border-t border-[#DCE7F5]">
                  <Link
                    href={item.href}
                    className="min-h-[44px] inline-flex items-center gap-1.5 text-sm font-bold text-[#0866E9] hover:text-[#0652BD] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2 rounded-lg"
                  >
                    <span>{item.ctaLabel}</span>
                    <ArrowRight
                      className="w-4 h-4 transition-transform group-hover:translate-x-0.5 motion-reduce:transition-none"
                      aria-hidden="true"
                    />
                  </Link>
                </div>
              </div>
            );
          })}
        </div>

        {/* Tools Directory Link */}
        <div className="text-center pt-1">
          <Link
            href="/tools"
            className="min-h-[44px] inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-[#F3F7FF] hover:bg-[#EAF2FF] border border-[#DCE7F5] text-sm font-bold text-[#0866E9] hover:text-[#0652BD] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
          >
            <span>Explore All Free Security Tools</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
        </div>
      </div>
    </section>
  );
}
