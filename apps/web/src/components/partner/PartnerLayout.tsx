"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  AlertCircle,
  Banknote,
  ExternalLink,
  Handshake,
  Landmark,
  LayoutDashboard,
  Loader2,
  LogOut,
  Menu,
  ShieldCheck,
  UserCheck,
  UserPlus,
  Users,
  Wallet,
  X,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthProvider";
import { BrandLogo } from "@/components/BrandLogo";
import { ApiHttpError, api } from "@/lib/api";
import type { PartnerMeResponse } from "@/types";

interface PartnerLayoutProps {
  children: React.ReactNode;
}

export function PartnerLayout({ children }: PartnerLayoutProps) {
  const pathname = usePathname();
  const router = useRouter();
  const {
    user,
    isAuthenticated,
    isEmailVerified,
    loading: authLoading,
    logout,
  } = useAuth();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [partnerLoading, setPartnerLoading] = useState(true);
  const [partnerMe, setPartnerMe] = useState<PartnerMeResponse | null>(null);
  const [accessDenied, setAccessDenied] = useState<{
    code?: string;
    message: string;
  } | null>(null);

  const loadPartnerContext = useCallback(async () => {
    try {
      setPartnerLoading(true);
      setAccessDenied(null);
      const data = await api.getPartnerMe();
      setPartnerMe(data);
    } catch (err: unknown) {
      setPartnerMe(null);
      if (err instanceof ApiHttpError) {
        const errBody = (err.body || {}) as Record<string, any>;
        const errCode =
          errBody?.error?.code || errBody?.detail?.error?.code || undefined;
        setAccessDenied({
          code: errCode,
          message:
            err.message ||
            "Active SiteSecura Partner access is required to view this workspace.",
        });
      } else {
        setAccessDenied({
          message:
            err instanceof Error
              ? err.message
              : "Unable to verify partner workspace authorization right now.",
        });
      }
    } finally {
      setPartnerLoading(false);
    }
  }, []);

  useEffect(() => {
    if (authLoading) return;

    if (!isAuthenticated) {
      const target = pathname && pathname.startsWith("/partner") ? pathname : "/partner/dashboard";
      router.push(`/login?redirect=${encodeURIComponent(target)}`);
      return;
    }

    if (!isEmailVerified) {
      router.push("/verify-email");
      return;
    }

    loadPartnerContext();
  }, [authLoading, isAuthenticated, isEmailVerified, pathname, router, loadPartnerContext]);

  const handleSignOut = async () => {
    await logout();
    router.push("/login");
  };

  if (authLoading || (!isAuthenticated && !accessDenied)) {
    return (
      <div className="min-h-screen bg-[#F7FAFC] flex flex-col items-center justify-center p-6 text-[#142238]">
        <div className="flex flex-col items-center gap-3 text-center">
          <Loader2 className="w-8 h-8 text-sky-600 animate-spin" aria-hidden="true" />
          <p className="text-sm font-semibold text-slate-700">Verifying your session...</p>
        </div>
      </div>
    );
  }

  if (isAuthenticated && !isEmailVerified) {
    return null;
  }

  if (partnerLoading) {
    return (
      <div className="min-h-screen bg-[#F7FAFC] flex flex-col items-center justify-center p-6 text-[#142238]">
        <div className="flex flex-col items-center gap-3 text-center">
          <div className="w-12 h-12 rounded-2xl bg-sky-50 border border-sky-200 flex items-center justify-center text-sky-700">
            <Handshake className="w-6 h-6" aria-hidden="true" />
          </div>
          <Loader2 className="w-5 h-5 text-sky-600 animate-spin" aria-hidden="true" />
          <p className="text-sm font-semibold text-slate-700">
            Verifying Partner Workspace access...
          </p>
        </div>
      </div>
    );
  }

  if (accessDenied || !partnerMe || partnerMe.status !== "active") {
    return (
      <div className="min-h-screen bg-[#F7FAFC] flex items-center justify-center p-6 text-[#142238]">
        <div className="max-w-lg w-full bg-white rounded-2xl border border-[#E5EDF5] shadow-sm p-7 space-y-5">
          <div className="flex items-start gap-3.5">
            <div className="w-11 h-11 rounded-xl bg-amber-50 border border-amber-200 flex items-center justify-center text-amber-700 shrink-0">
              <AlertCircle className="w-5 h-5" aria-hidden="true" />
            </div>
            <div className="space-y-1">
              <h1 className="text-lg font-bold text-[#142238]">
                Partner Workspace Access Required
              </h1>
              <p className="text-sm text-slate-600 leading-relaxed">
                {accessDenied?.message ||
                  "Your SiteSecura account does not have an active Agency Partner profile."}
              </p>
            </div>
          </div>

          {user?.email && (
            <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] px-4 py-3 text-xs text-slate-600">
              Signed in as <strong className="text-[#142238]">{user.email}</strong>
            </div>
          )}

          <div className="flex flex-col sm:flex-row flex-wrap gap-2.5 pt-1">
            <Link
              href="/partners"
              className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold transition-colors"
            >
              <span>Partner Program Overview</span>
            </Link>
            <Link
              href="/dashboard"
              className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-white hover:bg-slate-50 text-[#142238] border border-[#E5EDF5] text-xs font-semibold transition-colors"
            >
              <span>Go to Customer Dashboard</span>
            </Link>
            <button
              type="button"
              onClick={handleSignOut}
              className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-white hover:bg-slate-50 text-slate-700 border border-[#E5EDF5] text-xs font-semibold transition-colors"
            >
              <LogOut className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Sign Out</span>
            </button>
          </div>
        </div>
      </div>
    );
  }

  const navItems = [
    {
      label: "Overview",
      href: "/partner/dashboard",
      icon: LayoutDashboard,
    },
    {
      label: "Referrals",
      href: "/partner/referrals",
      icon: Users,
    },
    {
      label: "Refer a Client",
      href: "/partner/referrals/new",
      icon: UserPlus,
    },
    {
      label: "Commissions",
      href: "/partner/commissions",
      icon: Wallet,
    },
    {
      label: "Payouts",
      href: "/partner/payouts",
      icon: Banknote,
    },
    {
      label: "Payout Profile",
      href: "/partner/payout-profile",
      icon: Landmark,
    },
    {
      label: "Partner Profile",
      href: "/partner/profile",
      icon: UserCheck,
    },
  ];

  const isNavActive = (href: string) => {
    if (href === "/partner/referrals") {
      return (
        pathname === "/partner/referrals" ||
        (pathname.startsWith("/partner/referrals/") &&
          pathname !== "/partner/referrals/new")
      );
    }
    return pathname === href || pathname.startsWith(`${href}/`);
  };

  return (
    <div className="min-h-screen bg-[#F7FAFC] text-[#142238]">
      {/* Mobile Header (< lg) */}
      <header className="lg:hidden sticky top-0 z-30 bg-white border-b border-[#E5EDF5] px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-2.5 min-w-0">
          <Link href="/partner/dashboard" className="shrink-0">
            <BrandLogo size="sm" />
          </Link>
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[#EFF7FF] text-sky-800 border border-sky-200 whitespace-nowrap">
            Partner
          </span>
        </div>

        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          aria-label="Open partner navigation"
          className="inline-flex items-center justify-center w-9 h-9 rounded-lg border border-[#E5EDF5] bg-white text-[#142238] hover:bg-slate-50"
        >
          <Menu className="w-5 h-5" aria-hidden="true" />
        </button>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/40"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative w-72 max-w-[85vw] bg-white border-r border-[#E5EDF5] h-full flex flex-col justify-between p-5 shadow-xl">
            <div className="space-y-6">
              <div className="flex items-center justify-between">
                <BrandLogo size="sm" />
                <button
                  type="button"
                  onClick={() => setMobileOpen(false)}
                  aria-label="Close partner navigation"
                  className="p-1.5 rounded-lg text-slate-600 hover:bg-slate-100"
                >
                  <X className="w-5 h-5" aria-hidden="true" />
                </button>
              </div>

              <div className="rounded-xl bg-[#EFF7FF] border border-sky-200/80 p-3.5 space-y-1">
                <p className="text-[11px] font-bold uppercase tracking-wider text-sky-800">
                  Active Partner
                </p>
                <p className="text-sm font-bold text-[#142238] truncate">
                  {partnerMe.business_name}
                </p>
                <p className="text-xs font-mono font-semibold text-sky-800">
                  {partnerMe.partner_reference}
                </p>
              </div>

              <nav aria-label="Partner workspace navigation" className="space-y-1.5">
                {navItems.map((item) => {
                  const Icon = item.icon;
                  const active = isNavActive(item.href);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setMobileOpen(false)}
                      className={`flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl text-sm font-semibold transition-colors ${
                        active
                          ? "bg-sky-700 text-white shadow-sm"
                          : "text-slate-700 hover:bg-slate-100"
                      }`}
                    >
                      <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                      <span>{item.label}</span>
                    </Link>
                  );
                })}
              </nav>
            </div>

            <div className="pt-4 border-t border-[#E5EDF5] space-y-2">
              <Link
                href="/partners/terms"
                onClick={() => setMobileOpen(false)}
                className="flex items-center justify-between px-3 py-2 rounded-lg text-xs font-semibold text-slate-600 hover:bg-slate-100"
              >
                <span>Partner Program Terms</span>
                <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
              </Link>
              <Link
                href="/partners#partner-faq"
                onClick={() => setMobileOpen(false)}
                className="flex items-center justify-between px-3 py-2 rounded-lg text-xs font-semibold text-slate-600 hover:bg-slate-100"
              >
                <span>Support &amp; Partner FAQ</span>
                <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
              </Link>
              <a
                href="mailto:support@sitesecura.com"
                className="flex items-center justify-between px-3 py-2 rounded-lg text-xs font-semibold text-slate-600 hover:bg-slate-100"
              >
                <span>support@sitesecura.com</span>
                <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
              </a>
              <button
                type="button"
                onClick={handleSignOut}
                className="w-full flex items-center gap-2 px-3.5 py-2.5 rounded-xl text-xs font-semibold text-slate-700 bg-[#F7FAFC] hover:bg-slate-100 border border-[#E5EDF5] transition-colors"
              >
                <LogOut className="w-4 h-4" aria-hidden="true" />
                <span>Sign Out</span>
              </button>
            </div>
          </aside>
        </div>
      )}

      {/* Desktop Fixed Sidebar + Main Content */}
      <div className="flex min-h-screen">
        <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 bg-white border-r border-[#E5EDF5] justify-between p-5">
          <div className="space-y-6">
            <div className="flex items-center justify-between gap-2">
              <Link href="/partner/dashboard">
                <BrandLogo size="sm" />
              </Link>
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[#EFF7FF] text-sky-800 border border-sky-200">
                Partner
              </span>
            </div>

            <div className="rounded-xl bg-[#EFF7FF] border border-sky-200/80 p-3.5 space-y-1">
              <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-sky-800">
                <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Active Partner</span>
              </div>
              <p className="text-sm font-bold text-[#142238] truncate">
                {partnerMe.business_name}
              </p>
              <p className="text-xs font-mono font-semibold text-sky-800">
                {partnerMe.partner_reference}
              </p>
            </div>

            <nav aria-label="Partner workspace navigation" className="space-y-1.5">
              {navItems.map((item) => {
                const Icon = item.icon;
                const active = isNavActive(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl text-sm font-semibold transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-600 ${
                      active
                        ? "bg-sky-700 text-white shadow-sm"
                        : "text-slate-700 hover:bg-slate-100"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="pt-4 border-t border-[#E5EDF5] space-y-3">
            <div className="px-1">
              <p className="text-xs font-semibold text-[#142238] truncate">
                {partnerMe.user_name || partnerMe.user_email}
              </p>
              <p className="text-[11px] text-slate-600 truncate">{partnerMe.user_email}</p>
            </div>

            <Link
              href="/partners/terms"
              className="flex items-center justify-between px-3 py-2 rounded-lg text-xs font-semibold text-slate-600 hover:bg-slate-100 transition-colors"
            >
              <span>Partner Program Terms</span>
              <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
            <Link
              href="/partners#partner-faq"
              className="flex items-center justify-between px-3 py-2 rounded-lg text-xs font-semibold text-slate-600 hover:bg-slate-100 transition-colors"
            >
              <span>Support &amp; Partner FAQ</span>
              <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
            <a
              href="mailto:support@sitesecura.com"
              className="flex items-center justify-between px-3 py-2 rounded-lg text-xs font-semibold text-slate-600 hover:bg-slate-100 transition-colors"
            >
              <span>support@sitesecura.com</span>
              <ExternalLink className="w-3.5 h-3.5" aria-hidden="true" />
            </a>

            <button
              type="button"
              onClick={handleSignOut}
              className="w-full flex items-center justify-center gap-2 px-3.5 py-2.5 rounded-xl text-xs font-semibold text-slate-700 bg-[#F7FAFC] hover:bg-slate-100 border border-[#E5EDF5] transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-600"
            >
              <LogOut className="w-4 h-4" aria-hidden="true" />
              <span>Sign Out</span>
            </button>
          </div>
        </aside>

        <main className="flex-1 lg:pl-64 min-w-0">
          <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-6 sm:py-8">
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
