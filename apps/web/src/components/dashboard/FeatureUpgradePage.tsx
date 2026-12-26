"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, CheckCircle2, Lock } from "lucide-react";

export interface FeatureUpgradePageProps {
  icon: React.ComponentType<{ className?: string }>;
  badgeText: string;
  title: string;
  description: string;
  requiredPlanLabel?: string;
  benefits: string[];
  primaryCtaLabel: string;
  onPrimaryCta: () => void;
  secondaryCtaLabel?: string;
  secondaryCtaHref?: string;
  previewTitle?: string;
  previewBadge?: string;
  children: React.ReactNode;
  footnote?: string;
  className?: string;
}

/**
 * Reusable locked-feature experience for gated dashboard routes.
 * Renders a deliberate, unblurred capability summary and clearly labeled illustrative
 * workspace preview rather than an overlay modal on top of blurred UI.
 */
export function FeatureUpgradePage({
  icon: Icon,
  badgeText,
  title,
  description,
  requiredPlanLabel,
  benefits,
  primaryCtaLabel,
  onPrimaryCta,
  secondaryCtaLabel = "Compare Plans",
  secondaryCtaHref = "/dashboard/billing#upgrade-plans-grid",
  previewTitle = "Illustrative Workspace Preview",
  previewBadge = "Sample Preview",
  children,
  footnote,
  className = "",
}: FeatureUpgradePageProps) {
  return (
    <section
      aria-labelledby="locked-feature-title"
      className={`max-w-6xl mx-auto rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] shadow-[var(--dashboard-shadow-sm)] p-5 sm:p-6 lg:p-7 ${className}`}
    >
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 lg:gap-8 items-start">
        {/* Left Column: Feature Explanation, Verified Benefits & Plan CTAs */}
        <div className="xl:col-span-5 space-y-5 min-w-0">
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="w-10 h-10 rounded-xl bg-[var(--dashboard-info-bg)] border border-[var(--dashboard-info-border)] text-[var(--dashboard-cyan)] flex items-center justify-center shrink-0">
              <Icon className="w-5 h-5" aria-hidden="true" />
            </div>

            <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] text-[11px] font-semibold text-[var(--dashboard-cyan)]">
              <Lock className="w-3 h-3 shrink-0" aria-hidden="true" />
              <span>{badgeText}</span>
            </span>
          </div>

          <div className="space-y-2">
            <h1
              id="locked-feature-title"
              className="text-2xl sm:text-[28px] font-bold tracking-tight text-[var(--dashboard-text-primary)] leading-tight"
            >
              {title}
            </h1>
            <p className="text-sm text-[var(--dashboard-text-secondary)] leading-relaxed">
              {description}
            </p>
          </div>

          {benefits.length > 0 && (
            <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] p-4 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
                <p className="text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--dashboard-text-muted)] whitespace-nowrap">
                  Included Capabilities
                </p>
                {requiredPlanLabel && (
                  <span className="text-[11px] font-semibold text-[var(--dashboard-text-secondary)]">
                    {requiredPlanLabel}
                  </span>
                )}
              </div>

              <ul className="space-y-2" aria-label={`${title} capabilities`}>
                {benefits.map((benefit) => (
                  <li
                    key={benefit}
                    className="flex items-start gap-2.5 text-xs sm:text-[13px] text-[var(--dashboard-text-primary)] leading-snug"
                  >
                    <CheckCircle2
                      className="w-4 h-4 text-[var(--dashboard-success)] shrink-0 mt-0.5"
                      aria-hidden="true"
                    />
                    <span>{benefit}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="flex flex-col sm:flex-row flex-wrap items-stretch sm:items-center gap-2.5 pt-1">
            <button
              type="button"
              onClick={onPrimaryCta}
              className="inline-flex items-center justify-center gap-2 min-h-[42px] px-5 py-2.5 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs sm:text-sm font-semibold shadow-xs transition-colors motion-reduce:transition-none cursor-pointer dashboard-focus-ring"
            >
              <span>{primaryCtaLabel}</span>
              <ArrowRight className="w-4 h-4 shrink-0" aria-hidden="true" />
            </button>

            {secondaryCtaHref && (
              <Link
                href={secondaryCtaHref}
                className="inline-flex items-center justify-center gap-1.5 min-h-[42px] px-4 py-2.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs sm:text-sm font-semibold text-[var(--dashboard-text-primary)] transition-colors motion-reduce:transition-none dashboard-focus-ring"
              >
                <span>{secondaryCtaLabel}</span>
              </Link>
            )}
          </div>

          {footnote && (
            <p className="text-[11px] text-[var(--dashboard-text-muted)] leading-relaxed">
              {footnote}
            </p>
          )}
        </div>

        {/* Right Column: Sharp, Unblurred Illustrative Preview */}
        <div className="xl:col-span-7 min-w-0">
          <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] overflow-hidden">
            <div className="px-4 py-2.5 border-b border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] flex flex-wrap items-center justify-between gap-2">
              <span className="text-[11px] font-semibold text-[var(--dashboard-text-secondary)] truncate">
                {previewTitle}
              </span>
              <span className="inline-flex items-center px-2 py-0.5 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[10px] font-semibold uppercase tracking-wider text-[var(--dashboard-text-muted)] shrink-0">
                {previewBadge}
              </span>
            </div>

            <div className="p-4 sm:p-5">{children}</div>
          </div>
        </div>
      </div>
    </section>
  );
}

export default FeatureUpgradePage;
