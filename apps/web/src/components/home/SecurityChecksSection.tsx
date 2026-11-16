import React from "react";
import {
  Lock,
  ShieldCheck,
  FileCode,
  Globe,
  Cookie,
  Server,
  ArrowRight,
  CheckCircle2,
} from "lucide-react";
import Link from "next/link";

export function SecurityChecksSection() {
  const checkLayers = [
    {
      id: "https-enforcement",
      icon: Lock,
      number: "01",
      layer: "HTTPS Enforcement",
      tagline: "Unbreakable Transport Redirection",
      checks: "Verifies HTTP port 80 strictly issues a 301/308 permanent redirect to HTTPS on port 443 across apex and www hosts.",
      meaning: "A passing result confirms unencrypted requests are immediately upgraded to secure transport before content is served.",
      matters: "Without mandatory HTTPS redirection, visitors on public Wi-Fi can be intercepted via SSL-stripping and downgrade attacks.",
      nextStep: "Configure automated web server redirection in Nginx, Apache, or Cloudflare Page Rules to enforce HTTPS globally.",
      toolLink: "/tools/ssl-checker",
      toolText: "Test SSL & HTTPS",
    },
    {
      id: "ssl-tls-certificates",
      icon: ShieldCheck,
      number: "02",
      layer: "SSL / TLS Certificates",
      tagline: "Cryptographic Trust & Expiry Vigilance",
      checks: "Inspects certificate chain of trust, root CA signature, Subject Alternative Names (SAN), remaining validity days, and modern TLS protocol versions.",
      meaning: "Confirms your certificate is valid, recognized by standard root stores, and not approaching imminent expiration.",
      matters: "Expired or untrusted certificates trigger browser interstitial warnings, breaking visitor trust, SEO rankings, and revenue.",
      nextStep: "Set up automated renewal hooks (Let's Encrypt / Certbot) and configure 30-day early expiration notifications in SiteSecura.",
      toolLink: "/tools/ssl-checker",
      toolText: "SSL Certificate Tool",
    },
    {
      id: "security-headers",
      icon: FileCode,
      number: "03",
      layer: "HTTP Security Headers",
      tagline: "Browser Execution & Framing Protections",
      checks: "Evaluates Strict-Transport-Security (HSTS), Content-Security-Policy (CSP), X-Frame-Options, X-Content-Type-Options, and Referrer-Policy.",
      meaning: "Measures whether your HTTP response headers instruct the visitor's browser to restrict malicious framing, script injection, and MIME sniffing.",
      matters: "Missing headers are the most common web configuration vulnerability, enabling clickjacking and cross-site scripting (XSS).",
      nextStep: "Add the recommended header directives directly into your reverse proxy configuration or CDN edge headers.",
      toolLink: "/tools/security-headers-checker",
      toolText: "Headers Checker",
    },
    {
      id: "dns-email",
      icon: Globe,
      number: "04",
      layer: "DNS & Email Authentication",
      tagline: "Anti-Spoofing & Domain Reputation",
      checks: "Validates SPF (Sender Policy Framework) syntax, DMARC policy enforcement mode (p=none vs p=quarantine/reject), DKIM presence, and DNSSEC cryptographic signing.",
      meaning: "Determines whether receiving mail servers can verify that emails sent from your domain are authentic and authorized.",
      matters: "Permissive SPF records and unenforced DMARC policies allow phishers to spoof your domain name in executive or customer scams.",
      nextStep: "Publish a strict DMARC TXT record in your DNS zone and update your SPF include mechanisms to match legitimate senders.",
      toolLink: "/tools/email-security-checker",
      toolText: "Email Security Checker",
    },
    {
      id: "cookie-security",
      icon: Cookie,
      number: "05",
      layer: "Cookie Security",
      tagline: "Session Integrity & Token Isolation",
      checks: "Inspects all Set-Cookie response headers for HttpOnly, Secure, SameSite (Strict/Lax), and partitioned storage attributes.",
      meaning: "Verifies whether authentication tokens and session identifiers are isolated from client-side JavaScript access and cross-site leaks.",
      matters: "Cookies lacking HttpOnly can be stolen via XSS, while cookies without the Secure flag transmit in plaintext over insecure connections.",
      nextStep: "Set the Secure, HttpOnly, and SameSite=Lax flags in your application framework or web session middleware.",
      toolLink: "/tools/website-security-checker",
      toolText: "Website Security Checker",
    },
    {
      id: "server-hygiene",
      icon: Server,
      number: "06",
      layer: "Server Hygiene & Technology",
      tagline: "Banner Suppression & Attack Surface Reduction",
      checks: "Detects exposed Server header banners, X-Powered-By software signatures, directory index listings, and technology stack fingerprints.",
      meaning: "Identifies whether your web server leaks specific version numbers and underlying frameworks to automated reconnaissance scanners.",
      matters: "Broadcasting exact software versions (e.g. Apache/2.4.41 or PHP/7.4) makes it trivial for automated bots to target unpatched CVEs.",
      nextStep: "Disable server signature tokens (`server_tokens off;` in Nginx, `ServerTokens Prod` in Apache) and remove X-Powered-By headers.",
      toolLink: "/tools/http-status-checker",
      toolText: "HTTP Status Checker",
    },
  ];

  return (
    <section
      id="security-coverage"
      aria-labelledby="coverage-heading"
      className="reveal-on-scroll py-16 sm:py-20 lg:py-24 bg-white border-b border-slate-200/80 scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-14">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-100/80 text-blue-800 text-xs font-bold border border-blue-200">
            <ShieldCheck className="w-3.5 h-3.5 text-[#1677FF]" />
            <span>Defensive Layer Breakdown</span>
          </div>
          <h2
            id="coverage-heading"
            className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-[#071426] tracking-tight leading-tight"
          >
            Understand Every Important Layer of Your Website Security
          </h2>
          <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
            SiteSecura performs deep, passive reconnaissance across six critical defensive disciplines. Every check provides clear meaning, verified risk rationale, and immediate engineering next steps.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
          {checkLayers.map((layer) => {
            const Icon = layer.icon;
            return (
              <div
                key={layer.id}
                className="reveal-card bg-[#F5F8FC] rounded-2xl border border-slate-200 p-7 flex flex-col justify-between hover:border-blue-400 hover:shadow-lg hover:-translate-y-1 transition-all duration-200"
              >
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <div className="w-11 h-11 rounded-xl bg-white text-[#1677FF] flex items-center justify-center shadow-xs border border-slate-200">
                      <Icon className="w-5 h-5" />
                    </div>
                    <span className="font-mono text-xs font-black text-slate-400 bg-white px-2.5 py-1 rounded-md border border-slate-200">
                      LAYER {layer.number}
                    </span>
                  </div>

                  <div>
                    <h3 className="text-xl font-bold text-[#071426] tracking-tight">
                      {layer.layer}
                    </h3>
                    <span className="text-xs font-bold uppercase tracking-wider text-[#1677FF]">
                      {layer.tagline}
                    </span>
                  </div>

                  <div className="space-y-3 pt-2 text-xs leading-relaxed">
                    <div className="p-3 bg-white rounded-xl border border-slate-200/80 space-y-1">
                      <span className="font-bold text-slate-900 block uppercase tracking-wider text-[10px]">
                        What SiteSecura Checks:
                      </span>
                      <p className="text-slate-600">{layer.checks}</p>
                    </div>

                    <div className="p-3 bg-white rounded-xl border border-slate-200/80 space-y-1">
                      <span className="font-bold text-slate-900 block uppercase tracking-wider text-[10px]">
                        What The Finding Means:
                      </span>
                      <p className="text-slate-600">{layer.meaning}</p>
                    </div>

                    <div className="p-3 bg-blue-50/60 rounded-xl border border-blue-100 space-y-1">
                      <span className="font-bold text-blue-900 block uppercase tracking-wider text-[10px]">
                        Why It Matters:
                      </span>
                      <p className="text-slate-700">{layer.matters}</p>
                    </div>

                    <div className="p-3 bg-emerald-50/60 rounded-xl border border-emerald-100 space-y-1">
                      <span className="font-bold text-emerald-900 block uppercase tracking-wider text-[10px]">
                        What You Can Do Next:
                      </span>
                      <p className="text-slate-700">{layer.nextStep}</p>
                    </div>
                  </div>
                </div>

                <div className="pt-5 mt-4 border-t border-slate-200/80">
                  <Link
                    href={layer.toolLink}
                    className="inline-flex items-center gap-1.5 text-xs font-bold text-[#1677FF] hover:text-blue-700 transition-colors"
                  >
                    <span>{layer.toolText}</span>
                    <ArrowRight className="w-3.5 h-3.5" />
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
