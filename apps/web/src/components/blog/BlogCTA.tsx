"use client";

import React from "react";
import Link from "next/link";
import { ShieldCheck, ArrowRight, CheckCircle2, Lock, FileCode, Mail, Award } from "lucide-react";
import { trackContentEvent } from "@/lib/analytics";

export type BlogCTAVariant = "general" | "ssl" | "headers" | "email" | "compliance";

interface BlogCTAProps {
  className?: string;
  variant?: BlogCTAVariant;
  articleSlug?: string;
  source?: string;
  campaign?: string;
  theme?: "light" | "dark";
}

const VARIANT_CONFIGS: Record<
  BlogCTAVariant,
  {
    icon: React.ComponentType<{ className?: string }>;
    badge: string;
    title: string;
    description: string;
    bullets: string[];
    buttonText: string;
    targetPath: string;
  }
> = {
  general: {
    icon: ShieldCheck,
    badge: "SiteSecura Defensive Engine",
    title: "Verify your website's defensive posture today",
    description:
      "Run an instant, passive security inspection to check HTTPS encryption, SSL/TLS certificate expiry, HTTP security headers (CSP, HSTS), cookies, and SPF/DMARC DNS records.",
    bullets: ["Non-intrusive scan", "0–100 score & plain-English fixes", "No software required"],
    buttonText: "Run Free Security Scan",
    targetPath: "/tools/website-security-checker",
  },
  ssl: {
    icon: Lock,
    badge: "SSL / TLS Inspector",
    title: "Check your SSL/TLS certificates and HTTPS status",
    description:
      "Inspect certificate expiration dates, issuing Certificate Authority, Subject Alternative Names (SAN), and TLS version support before visitors hit browser warnings.",
    bullets: ["Certificate expiry check", "SAN & issuer verification", "Zero downtime impact"],
    buttonText: "Check SSL Certificate",
    targetPath: "/tools/ssl-checker",
  },
  headers: {
    icon: FileCode,
    badge: "HTTP Security Headers",
    title: "Audit your Content Security Policy & defensive headers",
    description:
      "Verify whether your domain sends HSTS, Content-Security-Policy, X-Frame-Options, X-Content-Type-Options, and Referrer-Policy to harden browser defenses.",
    bullets: ["HSTS & CSP inspection", "Clickjacking protection check", "Copy-paste server fixes"],
    buttonText: "Check Security Headers",
    targetPath: "/tools/security-headers-checker",
  },
  email: {
    icon: Mail,
    badge: "Email Domain Security",
    title: "Verify your SPF and DMARC domain protection",
    description:
      "Protect your domain reputation from email spoofing and phishing. Inspect published SPF and DMARC DNS records alongside clear DKIM verification guidance.",
    bullets: ["SPF record validation", "DMARC policy inspection", "DNS spoofing defense"],
    buttonText: "Check Email Security",
    targetPath: "/tools/email-security-checker",
  },
  compliance: {
    icon: Award,
    badge: "Defensive Baseline",
    title: "Benchmark your domain's public security configuration",
    description:
      "Review transport encryption, defensive HTTP headers, cookie attributes, and domain email authentication with deterministic 0–100 scoring.",
    bullets: ["Perimeter posture scoring", "Actionable fix guidance", "Non-intrusive checks"],
    buttonText: "Run Website Security Check",
    targetPath: "/tools/website-security-checker",
  },
};

export function BlogCTA({
  className = "",
  variant = "general",
  articleSlug,
  source = "blog",
  campaign,
  theme = "dark",
}: BlogCTAProps) {
  const config = VARIANT_CONFIGS[variant] || VARIANT_CONFIGS.general;
  const Icon = config.icon;
  const isLight = theme === "light";

  const targetCampaign = campaign || `cta-${variant}`;
  const queryParams = new URLSearchParams();
  queryParams.set("utm_source", source);
  queryParams.set("utm_medium", "blog_cta");
  queryParams.set("utm_campaign", targetCampaign);
  if (articleSlug) {
    queryParams.set("utm_content", articleSlug);
  }

  const destinationUrl = `${config.targetPath}?${queryParams.toString()}`;

  const handleClick = () => {
    trackContentEvent({
      event_name: "blog_cta_click",
      content_type: "scanner",
      content_id: articleSlug || "blog_article",
      source,
      campaign: targetCampaign,
    });
  };

  if (isLight) {
    return (
      <aside
        aria-label="Security assessment call to action"
        className={`relative overflow-hidden bg-white rounded-3xl p-6 sm:p-8 lg:p-10 border border-[#DCE7F5] shadow-[0_12px_32px_-16px_rgba(21,94,239,0.14)] ${className}`}
      >
        <div className="max-w-2xl space-y-4">
          <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-[#EFF5FF] text-[#155EEF] border border-[#DCE7F5]">
            <Icon className="w-3.5 h-3.5 text-[#155EEF]" />
            <span>{config.badge}</span>
          </div>

          <h3 className="text-xl sm:text-2xl lg:text-3xl font-extrabold tracking-tight text-[#101828] leading-tight">
            {config.title}
          </h3>

          <p className="text-[#475467] text-sm sm:text-base leading-relaxed">
            {config.description}
          </p>

          <div className="pt-1 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs font-medium text-[#475467]">
            {config.bullets.map((bullet, idx) => (
              <div key={idx} className="flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A]" aria-hidden="true" />
                <span>{bullet}</span>
              </div>
            ))}
          </div>

          <div className="pt-2 flex flex-wrap items-center gap-3">
            <Link
              href={destinationUrl}
              onClick={handleClick}
              className="inline-flex items-center gap-2 min-h-[44px] px-5 py-2.5 bg-[#155EEF] hover:bg-[#1D4ED8] text-white text-sm font-semibold rounded-xl shadow-2xs transition-colors group focus:outline-none focus:ring-2 focus:ring-[#155EEF] focus:ring-offset-2"
            >
              <span>{config.buttonText}</span>
              <ArrowRight className="w-4 h-4 group-hover:translate-x-0.5 transition-transform" aria-hidden="true" />
            </Link>
            <Link
              href="/pricing"
              className="inline-flex items-center gap-1.5 min-h-[44px] px-4 py-2.5 bg-[#F8FAFC] hover:bg-[#EFF5FF] text-[#101828] border border-[#DCE7F5] text-sm font-semibold rounded-xl transition-colors"
            >
              <span>View Monitoring Plans</span>
            </Link>
          </div>
        </div>
      </aside>
    );
  }

  return (
    <aside
      aria-label="Security assessment call to action"
      className={`relative overflow-hidden bg-slate-950 rounded-3xl p-6 sm:p-8 lg:p-10 border border-slate-800 text-white shadow-xl ${className}`}
    >
      {/* Decorative Grid Pattern */}
      <div className="absolute inset-0 bg-[radial-gradient(#0ea5e9_1px,transparent_1px)] [background-size:20px_20px] opacity-10 pointer-events-none" />

      <div className="relative z-10 max-w-2xl space-y-4">
        <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-sky-950/80 text-sky-400 border border-sky-800">
          <Icon className="w-3.5 h-3.5 text-sky-400" />
          <span>{config.badge}</span>
        </div>

        <h3 className="text-xl sm:text-2xl lg:text-3xl font-extrabold tracking-tight text-white leading-tight">
          {config.title}
        </h3>

        <p className="text-slate-300 text-xs sm:text-sm leading-relaxed">
          {config.description}
        </p>

        <div className="pt-2 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-slate-400">
          {config.bullets.map((bullet, idx) => (
            <div key={idx} className="flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
              <span>{bullet}</span>
            </div>
          ))}
        </div>

        <div className="pt-3">
          <Link
            href={destinationUrl}
            onClick={handleClick}
            className="inline-flex items-center gap-2 px-5 py-3 bg-sky-600 hover:bg-sky-500 text-white text-xs sm:text-sm font-bold rounded-xl shadow-lg shadow-sky-600/20 hover:shadow-sky-600/30 transition-all group"
          >
            <span>{config.buttonText}</span>
            <ArrowRight className="w-4 h-4 group-hover:translate-x-0.5 transition-transform" />
          </Link>
        </div>
      </div>
    </aside>
  );
}
