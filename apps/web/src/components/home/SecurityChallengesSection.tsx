import React from "react";
import { ShieldAlert, Lock, FileCode, MailCheck, Cookie, RefreshCw, AlertTriangle } from "lucide-react";

export function SecurityChallengesSection() {
  const challenges = [
    {
      icon: Lock,
      title: "HTTPS Alone Is Incomplete",
      subtitle: "Transport Encryption ≠ Application Defense",
      description:
        "A padlock icon confirms encrypted transmission between browser and server, but it does not stop attackers from exploiting insecure cookie flags, injection vectors, or missing security headers.",
      impact: "False sense of complete protection",
    },
    {
      icon: FileCode,
      title: "Missing Security Headers",
      subtitle: "Unprotected Browser Execution Contexts",
      description:
        "Without strict Content-Security-Policy, HSTS, and X-Content-Type-Options headers, modern web browsers cannot enforce defensive execution rules, leaving visitors vulnerable to XSS and clickjacking.",
      impact: "Browser-side exploitation & eavesdropping",
    },
    {
      icon: MailCheck,
      title: "Email Spoofing & Domain Phishing",
      subtitle: "Permissive SPF and Unenforced DMARC",
      description:
        "When DNS records lack a strict DMARC enforcement policy (p=reject or p=quarantine) and SPF syntax is permissive, malicious actors can send fraudulent emails appearing directly from your corporate apex domain.",
      impact: "Brand impersonation & phishing risks",
    },
    {
      icon: Cookie,
      title: "Vulnerable Session Cookies",
      subtitle: "Unflagged Authentication Tokens",
      description:
        "Cookies carrying user sessions without HttpOnly, Secure, and SameSite directives can be extracted by injected client-side JavaScript or leaked across unencrypted third-party network transmissions.",
      impact: "Session hijacking & credential theft",
    },
    {
      icon: RefreshCw,
      title: "Certificate Expiration & Drift",
      subtitle: "Unexpected Deployment Breakages",
      description:
        "SSL/TLS certificates expire, automated ACME renewal daemons fail silently, and DNS records drift after infrastructure migrations. Unmonitored certificates lead directly to browser security warnings and downtime.",
      impact: "Outages, broken trust & lost conversions",
    },
    {
      icon: AlertTriangle,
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
      className="reveal-on-scroll py-16 sm:py-20 lg:py-24 bg-[#F5F8FC] border-b border-slate-200/80 scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-14">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-100/80 text-blue-800 text-xs font-bold border border-blue-200">
            <ShieldAlert className="w-3.5 h-3.5 text-[#1677FF]" />
            <span>The Modern Attack Surface</span>
          </div>
          <h2
            id="challenges-heading"
            className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-[#071426] tracking-tight leading-tight"
          >
            Your Website&apos;s Security Is More Than Just HTTPS
          </h2>
          <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
            Many website owners assume an active SSL certificate means their web perimeter is secure. In reality, modern website security depends on defense-in-depth across headers, email records, cookie flags, and server hygiene.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {challenges.map((c, idx) => {
            const Icon = c.icon;
            return (
              <div
                key={idx}
                className="reveal-card bg-white p-7 rounded-2xl border border-slate-200/90 shadow-xs hover:shadow-lg hover:border-blue-400 hover:-translate-y-1 transition-all duration-200 space-y-4 flex flex-col justify-between"
              >
                <div className="space-y-3">
                  <div className="w-11 h-11 rounded-xl bg-blue-50 text-[#1677FF] flex items-center justify-center border border-blue-100 shadow-2xs">
                    <Icon className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="text-lg font-bold text-[#071426] tracking-tight">
                      {c.title}
                    </h3>
                    <span className="text-xs font-bold uppercase tracking-wider text-[#1677FF]">
                      {c.subtitle}
                    </span>
                  </div>
                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                    {c.description}
                  </p>
                </div>

                <div className="pt-3 border-t border-slate-100 flex items-center gap-2">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-slate-400">
                    Risk Impact:
                  </span>
                  <span className="text-xs font-semibold text-rose-600">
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
