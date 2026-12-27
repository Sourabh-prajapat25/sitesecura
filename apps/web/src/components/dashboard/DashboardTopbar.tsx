"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ChevronDown,
  Compass,
  CreditCard,
  LogOut,
  Menu,
  Search,
  Settings,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { ThemeToggle } from "@/components/theme/ThemeToggle";
import { GlobalSearchPalette } from "./GlobalSearchPalette";
import { NotificationCenter } from "./NotificationCenter";
import { useDashboardTour } from "./tour/DashboardTourContext";
import type { Organization, UserProfile } from "@/types";

export interface DashboardTopbarProps {
  profile: UserProfile | null;
  organization: Organization | null;
  fallbackDisplayName?: string | null;
  fallbackEmail?: string | null;
  isAuthenticated: boolean;
  mobileNavOpen: boolean;
  onOpenMobileNav: () => void;
  mobileTriggerRef: React.RefObject<HTMLButtonElement>;
  onSignOut: () => void;
}

const SECTION_LABELS: Array<{ prefix: string; exact?: boolean; title: string; subtitle: string }> = [
  { prefix: "/dashboard", exact: true, title: "Security Overview", subtitle: "Workspace posture & quick actions" },
  { prefix: "/dashboard/websites", title: "Websites", subtitle: "Tracked domains & scan history" },
  { prefix: "/dashboard/reports", title: "Reports", subtitle: "Audit reports & exports" },
  { prefix: "/dashboard/monitoring", title: "Monitoring", subtitle: "Continuous uptime & SSL checks" },
  { prefix: "/dashboard/alerts", title: "Security Alerts", subtitle: "Real-time threat & renewal notifications" },
  { prefix: "/dashboard/security-badge", title: "Security Badge", subtitle: "Trust seals & verification status" },
  { prefix: "/dashboard/team", title: "Team", subtitle: "Members & role access" },
  { prefix: "/dashboard/white-label", title: "White Label", subtitle: "Custom branding & agency reports" },
  { prefix: "/dashboard/billing", title: "Billing & Plan", subtitle: "Subscriptions, usage & invoices" },
  { prefix: "/dashboard/settings", title: "Settings", subtitle: "Preferences & security profile" },
];

function getSectionMeta(pathname: string | null) {
  if (!pathname) {
    return { title: "Security Workspace", subtitle: "SiteSecura Dashboard" };
  }
  const match = SECTION_LABELS.find((entry) =>
    entry.exact ? pathname === entry.prefix : pathname === entry.prefix || pathname.startsWith(`${entry.prefix}/`)
  );
  return match || { title: "Security Workspace", subtitle: "SiteSecura Dashboard" };
}

export function DashboardTopbar({
  profile,
  organization,
  fallbackDisplayName,
  fallbackEmail,
  isAuthenticated,
  mobileNavOpen,
  onOpenMobileNav,
  mobileTriggerRef,
  onSignOut,
}: DashboardTopbarProps) {
  const pathname = usePathname();
  const { startTour } = useDashboardTour();
  const [searchOpen, setSearchOpen] = useState(false);
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const [shortcutLabel, setShortcutLabel] = useState("Ctrl K");

  const accountMenuRef = useRef<HTMLDivElement>(null);

  // Detect Mac platform after mount to preserve SSR/client hydration match
  useEffect(() => {
    if (typeof navigator !== "undefined" && /Mac|iPhone|iPad|iPod/i.test(navigator.platform)) {
      setShortcutLabel("⌘K");
    }
  }, []);

  // Scoped Dashboard Cmd+K / Ctrl+K shortcut listener
  useEffect(() => {
    const handleGlobalKeyDown = (e: KeyboardEvent) => {
      if (e.isComposing) return;
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setAccountMenuOpen(false);
        setSearchOpen((prev) => !prev);
      }
    };

    window.addEventListener("keydown", handleGlobalKeyDown);
    return () => window.removeEventListener("keydown", handleGlobalKeyDown);
  }, []);

  // Close account dropdown on outside click or Escape
  useEffect(() => {
    if (!accountMenuOpen) return;

    const handlePointerDown = (e: MouseEvent) => {
      if (accountMenuRef.current && !accountMenuRef.current.contains(e.target as Node)) {
        setAccountMenuOpen(false);
      }
    };

    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setAccountMenuOpen(false);
      }
    };

    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleEsc);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleEsc);
    };
  }, [accountMenuOpen]);

  const section = getSectionMeta(pathname);
  const displayName =
    profile?.name ||
    fallbackDisplayName ||
    organization?.name ||
    fallbackEmail?.split("@")[0] ||
    "Account";
  const displayEmail = profile?.email || fallbackEmail || "Email unavailable";
  const avatarLetter = (displayName || displayEmail || "U").trim().charAt(0).toUpperCase() || "U";

  return (
    <>
      <header className="sticky top-0 z-30 h-16 border-b border-[var(--dashboard-border)] bg-[var(--dashboard-topbar)] backdrop-blur-md">
        <div className="h-full max-w-[1440px] mx-auto px-2.5 sm:px-6 lg:px-8 flex items-center justify-between gap-1.5 sm:gap-4">
          {/* Left: Mobile drawer trigger + brand on <lg OR section context on lg+ */}
          <div className="flex items-center gap-2 sm:gap-3 min-w-0">
            <button
              ref={mobileTriggerRef}
              type="button"
              onClick={onOpenMobileNav}
              aria-label="Open navigation menu"
              aria-expanded={mobileNavOpen}
              aria-controls="dashboard-mobile-drawer"
              className="lg:hidden inline-flex items-center justify-center w-9 h-9 sm:w-10 sm:h-10 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)] shrink-0"
            >
              <Menu className="w-5 h-5" aria-hidden="true" />
            </button>

            <Link
              href="/dashboard"
              aria-label="SiteSecura Dashboard"
              className="lg:hidden inline-flex items-center min-h-[36px] rounded-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)] shrink-0"
            >
              <BrandLogo
                size="sm"
                variant="default"
                className="max-[409px]:[&_span]:hidden sm:[&_span]:text-lg"
              />
            </Link>

            <div className="hidden lg:flex flex-col min-w-0">
              <span className="text-sm font-semibold text-[var(--dashboard-text-primary)] leading-tight truncate">
                {section.title}
              </span>
              <span className="text-[11px] text-[var(--dashboard-text-muted)] leading-tight truncate">
                {organization?.name || section.subtitle}
              </span>
            </div>
          </div>

          {/* Right: Search trigger + Notification center + Theme toggle + Compact account menu */}
          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
            {/* Desktop / Tablet Search Bar Trigger */}
            <button
              type="button"
              onClick={() => setSearchOpen(true)}
              aria-label="Search websites, reports, and security issues (Ctrl+K)"
              className="hidden md:flex items-center justify-between gap-3 w-56 lg:w-72 xl:w-80 h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-[var(--dashboard-text-muted)] hover:border-[var(--dashboard-border-strong)] hover:text-[var(--dashboard-text-secondary)] transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
            >
              <span className="flex items-center gap-2 min-w-0">
                <Search className="w-4 h-4 shrink-0 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
                <span className="text-xs truncate">Search sites, reports, issues...</span>
              </span>
              <kbd className="shrink-0 px-1.5 py-0.5 rounded-md border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] text-[10px] font-mono font-semibold text-[var(--dashboard-text-muted)]">
                {shortcutLabel}
              </kbd>
            </button>

            {/* Mobile Icon Search Trigger */}
            <button
              type="button"
              onClick={() => setSearchOpen(true)}
              aria-label="Open global search"
              className="md:hidden inline-flex h-9 w-9 sm:h-10 sm:w-10 items-center justify-center rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
            >
              <Search className="w-4 h-4" aria-hidden="true" />
            </button>

            {/* Live Notification Center */}
            <NotificationCenter isAuthenticated={isAuthenticated} />

            {/* Compact Theme Toggle */}
            <ThemeToggle compact className="h-9 w-9 sm:h-10 sm:w-10" />

            {/* Compact User Profile Menu (available on desktop & mobile) */}
            <div ref={accountMenuRef} className="relative">
              <button
                type="button"
                onClick={() => setAccountMenuOpen((prev) => !prev)}
                aria-label="Account menu"
                aria-expanded={accountMenuOpen}
                aria-haspopup="menu"
                className="inline-flex items-center justify-center sm:justify-start gap-2 w-9 h-9 sm:w-auto sm:h-10 sm:pl-1.5 sm:pr-2.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] hover:border-[var(--dashboard-border-strong)] transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
              >
                <span className="w-7 h-7 rounded-lg bg-gradient-to-br from-[#0969F5] to-[#19B9E8] text-white text-xs font-bold flex items-center justify-center">
                  {avatarLetter}
                </span>
                <span className="hidden xl:block max-w-[110px] text-xs font-medium text-[var(--dashboard-text-primary)] truncate">
                  {displayName}
                </span>
                <ChevronDown
                  className={`hidden sm:block w-3.5 h-3.5 text-[var(--dashboard-text-muted)] transition-transform ${
                    accountMenuOpen ? "rotate-180" : ""
                  }`}
                  aria-hidden="true"
                />
              </button>

              {accountMenuOpen && (
                <div
                  role="menu"
                  aria-label="User account actions"
                  className="absolute right-0 mt-2 w-60 max-w-[calc(100vw-1rem)] z-50 rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)] shadow-[var(--dashboard-shadow)] overflow-hidden"
                >
                  <div className="px-3.5 py-3 border-b border-[var(--dashboard-border)] bg-[var(--dashboard-card)]">
                    <p className="text-xs font-semibold text-[var(--dashboard-text-primary)] truncate">
                      {displayName}
                    </p>
                    <p className="text-[11px] text-[var(--dashboard-text-muted)] truncate">
                      {displayEmail}
                    </p>
                  </div>

                  <div className="p-1.5 space-y-0.5">
                    <Link
                      href="/dashboard/settings"
                      role="menuitem"
                      onClick={() => setAccountMenuOpen(false)}
                      className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-text-secondary)] hover:bg-[var(--dashboard-card-hover)] hover:text-[var(--dashboard-text-primary)] transition-colors"
                    >
                      <Settings className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" />
                      Workspace Settings
                    </Link>
                    <Link
                      href="/dashboard/billing"
                      role="menuitem"
                      onClick={() => setAccountMenuOpen(false)}
                      className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-text-secondary)] hover:bg-[var(--dashboard-card-hover)] hover:text-[var(--dashboard-text-primary)] transition-colors"
                    >
                      <CreditCard className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" />
                      Billing &amp; Plan
                    </Link>
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setAccountMenuOpen(false);
                        startTour();
                      }}
                      className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-text-secondary)] hover:bg-[var(--dashboard-card-hover)] hover:text-[var(--dashboard-text-primary)] transition-colors cursor-pointer"
                    >
                      <Compass className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" />
                      Take Dashboard Tour
                    </button>
                  </div>

                  <div className="p-1.5 border-t border-[var(--dashboard-border)]">
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setAccountMenuOpen(false);
                        onSignOut();
                      }}
                      className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-critical)] hover:bg-[var(--dashboard-critical)]/10 transition-colors cursor-pointer"
                    >
                      <LogOut className="w-3.5 h-3.5" />
                      Sign out
                    </button>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </header>

      <GlobalSearchPalette open={searchOpen} onClose={() => setSearchOpen(false)} />
    </>
  );
}
