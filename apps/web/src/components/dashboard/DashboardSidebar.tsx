"use client";

import React from "react";
import Link from "next/link";
import { Lock, LogOut, Sparkles, ArrowRight, X, ChevronRight } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { ThemeToggle } from "@/components/theme/ThemeToggle";
import { normalizePlan } from "@/lib/entitlements";
import { getDashboardNavGroups, isDashboardNavActive } from "@/components/dashboard/navigation";
import type { Organization, UserProfile } from "@/types";

export interface DashboardSidebarProps {
  pathname: string | null;
  plan?: string | null;
  planLoading?: boolean;
  planUnavailable?: boolean;
  profile: UserProfile | null;
  organization: Organization | null;
  fallbackDisplayName?: string | null;
  fallbackEmail?: string | null;
  onSignOut: () => void | Promise<void>;
  onNavigate?: () => void;
  isMobileDrawer?: boolean;
  onCloseDrawer?: () => void;
  closeButtonRef?: React.RefObject<HTMLButtonElement>;
}

const PLAN_BADGE_LABELS: Record<string, string> = {
  free: "FREE",
  basic: "BASIC",
  pro: "PRO",
  agency: "AGENCY",
  admin: "ADMIN",
};

export function DashboardSidebar({
  pathname,
  plan,
  planLoading = false,
  planUnavailable = false,
  profile,
  organization,
  fallbackDisplayName,
  fallbackEmail,
  onSignOut,
  onNavigate,
  isMobileDrawer = false,
  onCloseDrawer,
  closeButtonRef,
}: DashboardSidebarProps) {
  const normalizedPlan = normalizePlan(plan);
  const navGroups = getDashboardNavGroups(normalizedPlan);

  const planBadgeLabel = planUnavailable && !profile
    ? "UNAVAILABLE"
    : PLAN_BADGE_LABELS[normalizedPlan] || "FREE";

  const isPaidTier = normalizedPlan !== "free" && !planUnavailable;
  const upgradeConfig =
    !planLoading && !planUnavailable
      ? normalizedPlan === "free"
        ? {
            title: "Upgrade Plan",
            description: "Unlock more security features",
            cta: "View Plans",
            href: "/dashboard/billing#upgrade-plans-grid",
          }
        : normalizedPlan === "basic"
        ? {
            title: "Upgrade to Pro",
            description: "Daily scans, AI & team seats",
            cta: "View Plans",
            href: "/dashboard/billing#upgrade-plans-grid",
          }
        : normalizedPlan === "pro"
        ? {
            title: "Agency Scale",
            description: "White Label & 100 websites",
            cta: "View Plans",
            href: "/dashboard/billing#upgrade-plans-grid",
          }
        : null
      : null;

  const displayName =
    profile?.name ||
    fallbackDisplayName ||
    fallbackEmail?.split("@")[0] ||
    "Workspace User";
  const displayEmail =
    profile?.email ||
    fallbackEmail ||
    "Email unavailable";
  const avatarLetter = (displayName || displayEmail || "U").trim().charAt(0).toUpperCase() || "U";

  return (
    <div className="flex flex-col h-full min-h-0 select-none">
      {/* Sidebar Brand Header + Actual Plan Badge */}
      <div className="h-16 px-4 flex items-center justify-between gap-2 border-b border-[var(--dashboard-border-subtle)] shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <Link
            href="/dashboard"
            onClick={onNavigate}
            className="rounded-lg dashboard-focus-ring inline-flex items-center shrink-0"
            aria-label="SiteSecura Security Overview"
          >
            <BrandLogo size="sm" />
          </Link>

          {planLoading ? (
            <span
              className="h-5 w-12 rounded-full bg-[var(--dashboard-card-elevated)] border border-[var(--dashboard-border)] animate-pulse shrink-0"
              aria-label="Loading subscription plan"
            />
          ) : (
            <span
              aria-label={`Current plan: ${planBadgeLabel}`}
              className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-extrabold tracking-wider uppercase border shrink-0 ${
                isPaidTier
                  ? "bg-[#0969F5]/15 text-[#0969F5] dark:text-[#5DD8F5] border-[#0969F5]/30 dark:border-[#19B9E8]/35"
                  : "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] border-[var(--dashboard-border)]"
              }`}
            >
              {planBadgeLabel}
            </span>
          )}
        </div>

        {isMobileDrawer && onCloseDrawer && (
          <button
            ref={closeButtonRef}
            type="button"
            onClick={onCloseDrawer}
            aria-label="Close navigation menu"
            className="min-h-[44px] min-w-[44px] inline-flex items-center justify-center rounded-xl text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors motion-reduce:transition-none dashboard-focus-ring cursor-pointer shrink-0"
          >
            <X className="w-5 h-5" aria-hidden="true" />
          </button>
        )}
      </div>

      {/* Scrollable Grouped Navigation */}
      <nav
        aria-label="Dashboard primary navigation"
        className="flex-1 overflow-y-auto min-h-0 px-3 py-2.5 space-y-2.5 [scrollbar-width:thin]"
      >
        {navGroups.map((group) => (
          <div key={group.id} role="group" aria-labelledby={`nav-group-${isMobileDrawer ? "mobile" : "desktop"}-${group.id}`} className="space-y-0.5">
            <p
              id={`nav-group-${isMobileDrawer ? "mobile" : "desktop"}-${group.id}`}
              className="px-3 pb-0.5 text-[10.5px] font-bold uppercase tracking-[0.08em] text-[var(--dashboard-text-muted)]"
            >
              {group.title}
            </p>

            <div className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const active = isDashboardNavActive(pathname, item.href);

                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={onNavigate}
                    data-tour={
                      item.id === "monitoring"
                        ? "monitoring-nav"
                        : item.id === "reports"
                        ? "reports-nav"
                        : item.id === "team"
                        ? "team-nav"
                        : item.id === "white-label"
                        ? "white-label-nav"
                        : undefined
                    }
                    aria-current={active ? "page" : undefined}
                    aria-label={item.locked ? `${item.label} (Upgrade required)` : item.label}
                    title={item.locked ? item.lockTooltip : undefined}
                    className={`group relative min-h-[36px] px-3 py-1.5 rounded-xl flex items-center justify-between gap-2.5 text-[13.5px] transition-all duration-150 motion-reduce:transition-none dashboard-focus-ring ${
                      active
                        ? "bg-[#0969F5]/12 dark:bg-[#0969F5]/18 text-[#0969F5] dark:text-[#F4F7FC] font-semibold border border-[#0969F5]/25 dark:border-[#0969F5]/40 shadow-2xs"
                        : "text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] font-medium border border-transparent"
                    }`}
                  >
                    {/* Active visual bar indicator (non-color-only active cue) */}
                    {active && (
                      <span
                        aria-hidden="true"
                        className="absolute left-0 top-2 bottom-2 w-1 rounded-r-full bg-[var(--dashboard-primary)]"
                      />
                    )}

                    <div className="flex items-center gap-3 min-w-0">
                      <Icon
                        className={`w-[18px] h-[18px] shrink-0 transition-colors motion-reduce:transition-none ${
                          active
                            ? "text-[#0969F5] dark:text-[#19B9E8]"
                            : "text-[var(--dashboard-text-muted)] group-hover:text-[var(--dashboard-text-primary)]"
                        }`}
                        aria-hidden="true"
                      />
                      <span className="truncate">{item.label}</span>
                    </div>

                    {item.locked && (
                      <span
                        className="inline-flex items-center justify-center shrink-0 text-[var(--dashboard-text-muted)]"
                        aria-hidden="true"
                      >
                        <Lock className="w-3.5 h-3.5" />
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Bottom Sticky Area: Compact Context-Aware Upgrade Card + Theme Toggle + User Profile */}
      <div className="p-2.5 border-t border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-sidebar)] shrink-0 space-y-2">
        {upgradeConfig && (
          <div
            data-testid="sidebar-upgrade-card"
            className="rounded-xl p-2.5 border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] space-y-2"
          >
            <div className="flex items-center gap-2 min-w-0">
              <div className="w-6 h-6 rounded-lg bg-[#0969F5]/15 dark:bg-[#0969F5]/25 text-[#0969F5] dark:text-[#5DD8F5] flex items-center justify-center shrink-0">
                <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs font-bold text-[var(--dashboard-text-primary)] leading-tight truncate">
                  {upgradeConfig.title}
                </p>
                <p className="text-[11px] text-[var(--dashboard-text-secondary)] leading-tight truncate">
                  {upgradeConfig.description}
                </p>
              </div>
            </div>
            <Link
              href={upgradeConfig.href}
              onClick={onNavigate}
              className="w-full h-8 inline-flex items-center justify-center gap-1.5 px-2.5 rounded-lg bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-[11px] font-semibold transition-colors motion-reduce:transition-none dashboard-focus-ring"
            >
              <span>{upgradeConfig.cta}</span>
              <ArrowRight className="w-3 h-3 shrink-0" aria-hidden="true" />
            </Link>
          </div>
        )}

        {/* Phase 2A Theme Switcher */}
        <ThemeToggle />

        {/* Authenticated User Profile Row */}
        <div className="pt-0.5 flex items-center gap-1.5">
          <Link
            href="/dashboard/settings"
            onClick={onNavigate}
            title="Account settings"
            className="flex-1 min-w-0 min-h-[40px] flex items-center gap-2 p-1 rounded-xl hover:bg-[var(--dashboard-card-hover)] transition-colors motion-reduce:transition-none dashboard-focus-ring group"
          >
            <div
              aria-hidden="true"
              className="w-7 h-7 rounded-full bg-gradient-to-br from-[#0969F5] to-[#19B9E8] text-white flex items-center justify-center font-bold text-xs uppercase shadow-xs shrink-0"
            >
              {avatarLetter}
            </div>
            <div className="flex-1 min-w-0">
              <p className="text-xs font-bold text-[var(--dashboard-text-primary)] truncate">
                {displayName}
              </p>
              <p className="text-[11px] text-[var(--dashboard-text-muted)] truncate">
                {displayEmail}
              </p>
            </div>
            <ChevronRight
              className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)] group-hover:text-[var(--dashboard-text-primary)] shrink-0"
              aria-hidden="true"
            />
          </Link>

          <button
            type="button"
            onClick={onSignOut}
            aria-label="Sign out"
            title="Sign out"
            className="min-h-[40px] min-w-[40px] inline-flex items-center justify-center rounded-xl text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-critical)] hover:bg-[var(--dashboard-critical-bg)] transition-colors motion-reduce:transition-none dashboard-focus-ring cursor-pointer shrink-0"
          >
            <LogOut className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>
      </div>
    </div>
  );
}
