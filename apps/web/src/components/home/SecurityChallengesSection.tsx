import React from "react";
import { ShieldAlert, ShieldCheck, Shield, MailCheck, Cookie, RefreshCw, Server } from "lucide-react";

export function SecurityChallengesSection() {
  const challenges = [
    {
      icon: ShieldCheck,
      layer: "Transport Layer",
      accentBar: "bg-[#0866E9]",
      badgeClass: "bg-[#EAF2FF] text-[#0866E9] border-[#CBDDF4]",
      title: "HTTPS Alone Is Incomplete",
      subtitle: "Transport Encryption ≠ Application Defense",
      description:
        "A padlock icon confirms encrypted transmission between browser and server, but it does not stop attackers from exploiting insecure cookie flags, injection vectors, or missing security headers.",
      impact: "False sense of complete protection",
    },
    {
      icon: Shield,
      layer: "Browser Defense",
      accentBar: "bg-amber-500",
      badgeClass: "bg-amber-50 text-amber-800 border-amber-200",
      title: "Missing Security Headers",
      subtitle: "Unprotected Browser Execution Contexts",
      description:
        "Without strict Content-Security-Policy, HSTS, and X-Content-Type-Options headers, modern web browsers cannot enforce defensive execution rules, leaving visitors vulnerable to XSS and clickjacking.",
      impact: "Browser-side exploitation & eavesdropping",
    },
    {
      icon: MailCheck,
      layer: "Email Authentication",
      accentBar: "bg-sky-600",
      badgeClass: "bg-sky-50 text-sky-800 border-sky-200",
      title: "Email Spoofing & Domain Phishing",
      subtitle: "Permissive SPF and Unenforced DMARC",
      description:
        "When DNS records lack a strict DMARC enforcement policy (p=reject or p=quarantine) and SPF syntax is permissive, malicious actors can send fraudulent emails appearing directly from your corporate apex domain.",
      impact: "Brand impersonation & phishing risks",
    },
    {
      icon: Cookie,
      layer: "Session Integrity",
      accentBar: "bg-rose-500",
      badgeClass: "bg-rose-50 text-rose-800 border-rose-200",
      title: "Vulnerable Session Cookies",
      subtitle: "Unflagged Authentication Tokens",
      description:
        "Cookies carrying user sessions without HttpOnly, Secure, and SameSite directives can be extracted by injected client-side JavaScript or leaked across unencrypted third-party network transmissions.",
      impact: "Session hijacking & credential theft",
    },
    {
      icon: RefreshCw,
      layer: "Lifecycle Drift",
      accentBar: "bg-amber-500",
      badgeClass: "bg-amber-50 text-amber-800 border-amber-200",
      title: "Certificate Expiration & Drift",
      subtitle: "Unexpected Deployment Breakages",
      description:
        "SSL/TLS certificates expire, automated ACME renewal daemons fail silently, and DNS records drift after infrastructure migrations. Unmonitored certificates lead directly to browser security warnings and downtime.",
      impact: "Outages, broken trust & lost conversions",
    },
    {
      icon: Server,
      layer: "Server Exposure",
      accentBar: "bg-slate-600",
      badgeClass: "bg-slate-100 text-slate-700 border-slate-200",
      title: "Technology Version Disclosure",
      subtitle: "Unnecessary Information Fingerprinting",
      description:
        "Default server configuration banners and X-Powered-By response headers broadcast exact runtime and web server versions to automated recon bots, simplifying vulnerability targeting.",
      impact: "Targeted reconnaissance & automated scanning",
    },
  ];

  return (
    <section
      id="security-challenges"
      aria-labelledby="challenges-heading"
      className="reveal-on-scroll relative overflow-hidden py-14 sm:py-20 lg:py-24 bg-[#F5F8FF] border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 home-subtle-grid" />
      <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-10 sm:mb-14">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-white text-[#0866E9] text-xs font-bold border border-[#DCE7F5] shadow-2xs">
            <ShieldAlert className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
            <span>The Modern Attack Surface</span>
          </div>
          <h2
            id="challenges-heading"
            className="text-3xl sm:text-4xl lg:text-[42px] font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            Your Website&apos;s Security Is More Than Just HTTPS
          </h2>
          <p className="text-[#475569] text-base sm:text-lg leading-relaxed">
            Many website owners assume an active SSL certificate means their web perimeter is secure. In reality, modern website security depends on defense-in-depth across headers, email records, cookie flags, and server hygiene.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5 sm:gap-6">
          {challenges.map((c, idx) => {
            const Icon = c.icon;
            return (
              <div
                key={idx}
                className="reveal-card group relative overflow-hidden bg-white p-6 sm:p-7 rounded-2xl border border-[#DCE7F5] shadow-[0_8px_24px_-16px_rgba(11,23,51,0.08)] hover:shadow-[0_16px_36px_-16px_rgba(8,102,233,0.18)] hover:border-[#93BDF8] home-card-interactive space-y-4 flex flex-col justify-between"
              >
                <div aria-hidden="true" className={`absolute top-0 inset-x-0 h-[3px] ${c.accentBar} opacity-80`} />
                <div className="space-y-3.5 pt-1">
                  <div className="flex items-center justify-between gap-2">
                    <div className="w-11 h-11 rounded-xl bg-gradient-to-br from-[#EAF2FF] to-white text-[#0866E9] flex items-center justify-center border border-[#CBDDF4] shadow-2xs group-hover:scale-105 transition-transform duration-200">
                      <Icon className="w-5 h-5" aria-hidden="true" />
                    </div>
                    <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider border ${c.badgeClass}`}>
                      {c.layer}
                    </span>
                  </div>
                  <div>
                    <h3 className="text-lg font-bold text-[#0B1733] tracking-tight">
                      {c.title}
                    </h3>
                    <span className="text-xs font-bold uppercase tracking-wider text-[#0866E9]">
                      {c.subtitle}
                    </span>
                  </div>
                  <p className="text-xs sm:text-sm text-[#475569] leading-relaxed">
                    {c.description}
                  </p>
                </div>

                <div className="pt-3.5 border-t border-[#DCE7F5] flex flex-col items-start gap-1.5">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-[#475569]">
                    Risk Impact
                  </span>
                  <span className="inline-flex items-center px-2.5 py-1 rounded-md bg-rose-50 border border-rose-200/80 text-xs font-semibold text-rose-700 leading-snug">
                    {c.impact}
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
