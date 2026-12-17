import React from "react";
import { Lock, FileCode, Mail, ShieldCheck, Globe } from "lucide-react";

type FallbackTopic = "ssl" | "headers" | "email" | "general";

function resolveTopic(categorySlug?: string | null, slug?: string, title?: string): FallbackTopic {
  const hay = `${categorySlug || ""} ${slug || ""} ${title || ""}`.toLowerCase();
  if (hay.includes("ssl") || hay.includes("tls") || hay.includes("https") || hay.includes("certificate") || hay.includes("redirect")) {
    return "ssl";
  }
  if (hay.includes("header") || hay.includes("csp") || hay.includes("hsts") || hay.includes("cookie") || hay.includes("x-content-type")) {
    return "headers";
  }
  if (hay.includes("email") || hay.includes("dmarc") || hay.includes("spf") || hay.includes("dkim") || hay.includes("dns")) {
    return "email";
  }
  return "general";
}

interface CategoryFallbackIllustrationProps {
  categorySlug?: string | null;
  categoryName?: string | null;
  slug?: string;
  title?: string;
  variant?: "card" | "hero";
}

export function CategoryFallbackIllustration({
  categorySlug,
  categoryName,
  slug,
  title,
  variant = "card",
}: CategoryFallbackIllustrationProps) {
  const topic = resolveTopic(categorySlug, slug, title);
  const isHero = variant === "hero";

  const config: Record<
    FallbackTopic,
    {
      label: string;
      chips: string[];
      accentBg: string;
      accentText: string;
      accentBorder: string;
      Icon: React.ComponentType<{ className?: string }>;
    }
  > = {
    ssl: {
      label: categoryName || "SSL & HTTPS Security",
      chips: ["TLS 1.3", "Valid Cert", "HTTPS"],
      accentBg: "bg-emerald-50",
      accentText: "text-[#16A34A]",
      accentBorder: "border-emerald-200",
      Icon: Lock,
    },
    headers: {
      label: categoryName || "HTTP Security Headers",
      chips: ["HSTS", "CSP", "X-Frame"],
      accentBg: "bg-blue-50",
      accentText: "text-[#155EEF]",
      accentBorder: "border-blue-200",
      Icon: FileCode,
    },
    email: {
      label: categoryName || "DNS & Email Authentication",
      chips: ["DMARC", "SPF", "DNSSEC"],
      accentBg: "bg-sky-50",
      accentText: "text-[#2563EB]",
      accentBorder: "border-sky-200",
      Icon: Mail,
    },
    general: {
      label: categoryName || "Website Security Guide",
      chips: ["HTTPS", "Headers", "DNS"],
      accentBg: "bg-blue-50",
      accentText: "text-[#155EEF]",
      accentBorder: "border-blue-200",
      Icon: ShieldCheck,
    },
  };

  const { label, chips, accentBg, accentText, accentBorder, Icon } = config[topic];

  return (
    <div
      aria-hidden="true"
      className="relative w-full h-full bg-gradient-to-br from-[#F8FAFC] via-[#EFF5FF] to-[#E6F0FF] flex items-center justify-center p-4 sm:p-6 overflow-hidden select-none"
    >
      {/* Subtle blueprint grid */}
      <div
        className="absolute inset-0 opacity-45"
        style={{
          backgroundImage:
            "radial-gradient(circle at 1px 1px, #CBD5E1 1px, transparent 0)",
          backgroundSize: "18px 18px",
        }}
      />

      {/* Lightweight vector browser frame */}
      <div
        className={`relative z-10 w-full ${
          isHero ? "max-w-md p-5" : "max-w-[270px] p-3.5"
        } rounded-2xl bg-white border border-[#DCE7F5] shadow-[0_8px_24px_-12px_rgba(16,24,40,0.12)] space-y-3`}
      >
        {/* Top window chrome */}
        <div className="flex items-center justify-between border-b border-[#DCE7F5]/70 pb-2">
          <div className="flex items-center gap-1.5">
            <span className="w-2 h-2 rounded-full bg-slate-200" />
            <span className="w-2 h-2 rounded-full bg-slate-200" />
            <span className="w-2 h-2 rounded-full bg-slate-200" />
          </div>
          <div className="flex items-center gap-1.5">
            <Globe className="w-3 h-3 text-[#155EEF]" />
            <span className="h-1.5 w-16 rounded-full bg-[#DCE7F5]" />
          </div>
        </div>

        {/* Central technical motif */}
        <div className="flex items-center gap-3">
          <div
            className={`${
              isHero ? "w-12 h-12 rounded-xl" : "w-10 h-10 rounded-xl"
            } ${accentBg} border ${accentBorder} ${accentText} flex items-center justify-center shrink-0`}
          >
            <Icon className={isHero ? "w-6 h-6" : "w-5 h-5"} />
          </div>
          <div className="min-w-0 flex-1 space-y-1.5">
            <div className="h-2.5 w-2/3 rounded-full bg-[#101828]/80" />
            <div className="h-1.5 w-4/5 rounded-full bg-[#155EEF]/55" />
          </div>
        </div>

        {/* Stylized defensive badges */}
        <div className="flex items-center gap-1.5 flex-wrap pt-0.5">
          {chips.map((chip, idx) => (
            <span
              key={chip}
              className={`h-4 rounded-md bg-[#F8FAFC] border border-[#DCE7F5] inline-block ${
                idx === 0 ? "w-12" : idx === 1 ? "w-14" : "w-10"
              }`}
            />
          ))}
        </div>
        <span className="sr-only">{label}</span>
      </div>
    </div>
  );
}
