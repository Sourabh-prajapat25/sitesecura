import React from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  BadgeCheck,
  Bell,
  Clock,
  DownloadCloud,
  FileText,
  FolderKanban,
  GitCompareArrows,
  Headphones,
  Mail,
  Palette,
  ShieldCheck,
  Sparkles,
  UploadCloud,
  Zap,
} from "lucide-react";
import { FEATURE_CATEGORIES, FEATURES_DATA } from "@/data/featuresData";

const ICON_MAP: Record<string, React.ElementType> = {
  Activity,
  Bell,
  Zap,
  Clock,
  GitCompare: GitCompareArrows,
  FileText,
  BadgeCheck,
  Palette,
  Sparkles,
  MailCheck: Mail,
  UploadCloud,
  DownloadCloud,
  FolderKanban,
  Headphones,
};

// Accurate display overrides aligning legacy directory labels with verified backend behavior
const DIRECTORY_DISPLAY_OVERRIDES: Record<string, { name?: string; tagline?: string }> = {
  "change-notifications": {
    tagline:
      "Review configuration changes across headers, DNS records, and SSL posture detected between consecutive scans.",
  },
  "monthly-security-digest": {
    name: "Scheduled Security Digests",
    tagline:
      "Receive scheduled weekly email summaries covering posture scores, active alerts, and certificate countdowns.",
  },
  "client-portfolio-management": {
    name: "Multi-Domain Portfolio Management",
    tagline:
      "Organize, search, and monitor up to 100 registered domains from one workspace with bulk CSV workflows.",
  },
};

export function FeaturesDirectorySection() {
  return (
    <section
      id="feature-directory"
      aria-labelledby="feature-directory-heading"
      className="py-16 sm:py-20 lg:py-24 bg-white border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        <div className="max-w-3xl mx-auto text-center space-y-3.5">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-[#EAF2FF] text-[#0866E9] text-xs font-extrabold tracking-[0.06em] uppercase border border-[#DCE7F5]">
            <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
            <span>FEATURE GUIDES DIRECTORY</span>
          </div>
          <h2
            id="feature-directory-heading"
            className="text-3xl sm:text-4xl font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            Explore SiteSecura Features in Detail
          </h2>
          <p className="text-base sm:text-lg text-[#475569] leading-relaxed">
            Take a closer look at the tools and capabilities available across the SiteSecura platform.
          </p>
        </div>

        <div className="space-y-12">
          {FEATURE_CATEGORIES.map((category) => (
            <div key={category.slug} className="space-y-5">
              <div className="pb-3 border-b border-[#DCE7F5] flex flex-col sm:flex-row sm:items-end justify-between gap-2">
                <div>
                  <h3 className="text-lg sm:text-xl font-bold text-[#0B1733] flex items-center gap-2.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#0866E9]" aria-hidden="true" />
                    <span>{category.title}</span>
                  </h3>
                  <p className="text-xs sm:text-sm text-[#475569] mt-1">
                    {category.description}
                  </p>
                </div>
                <span className="text-xs font-mono font-semibold text-[#64748B]">
                  {category.featureSlugs.length} Capabilities
                </span>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
                {category.featureSlugs.map((slug) => {
                  const feat = FEATURES_DATA[slug];
                  if (!feat) return null;

                  const override = DIRECTORY_DISPLAY_OVERRIDES[slug];
                  const displayName = override?.name ?? feat.name;
                  const displayTagline = override?.tagline ?? feat.tagline;
                  const Icon = ICON_MAP[feat.iconName] ?? ShieldCheck;
                  const recPlan = feat.planAvailability.recommendedPlan;
                  const planBadgeText =
                    recPlan === "agency"
                      ? "Agency Plan"
                      : recPlan === "pro"
                      ? "Pro & Agency"
                      : recPlan === "basic"
                      ? "Basic & Up"
                      : "All Plans";

                  return (
                    <Link
                      key={slug}
                      href={feat.route}
                      className="group p-5 sm:p-6 rounded-2xl bg-[#F8FBFF] hover:bg-white border border-[#DCE7F5] hover:border-[#93BDF8] hover:shadow-[0_12px_28px_-16px_rgba(8,102,233,0.16)] transition-all duration-150 motion-reduce:transition-none flex flex-col justify-between focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
                    >
                      <div className="space-y-3">
                        <div className="flex items-center justify-between gap-2">
                          <div className="w-10 h-10 rounded-xl bg-white border border-[#DCE7F5] text-[#0866E9] flex items-center justify-center shadow-2xs shrink-0">
                            <Icon className="w-5 h-5" aria-hidden="true" />
                          </div>
                          <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-white text-[#475569] border border-[#DCE7F5]">
                            {planBadgeText}
                          </span>
                        </div>

                        <h4 className="text-base font-bold text-[#0B1733] group-hover:text-[#0866E9] transition-colors leading-snug">
                          {displayName}
                        </h4>

                        <p className="text-xs sm:text-[13px] text-[#475569] leading-relaxed line-clamp-3">
                          {displayTagline}
                        </p>
                      </div>

                      <div className="pt-4 mt-4 border-t border-[#DCE7F5] text-xs font-bold text-[#0866E9] flex items-center justify-between">
                        <span>Explore Feature</span>
                        <ArrowRight
                          className="w-3.5 h-3.5 transition-transform group-hover:translate-x-0.5 motion-reduce:transition-none"
                          aria-hidden="true"
                        />
                      </div>
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
