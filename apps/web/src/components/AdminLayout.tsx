"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  ShieldAlert,
  BarChart3,
  Users,
  Building2,
  Globe,
  Radio,
  CreditCard,
  BookOpen,
  LifeBuoy,
  TrendingUp,
  Server,
  ShieldCheck,
  ArrowLeft,
  Loader2,
  Lock,
  Handshake,
  GitBranch,
  Receipt,
  Banknote,
  Landmark,
  Layers,
  Menu,
  X,
  ChevronDown,
  ChevronRight,
  LayoutDashboard,
  Settings,
  UserCheck,
  Award,
} from "lucide-react";
import { api } from "@/lib/api";

interface AdminLayoutProps {
  children: React.ReactNode;
}

export function AdminLayout({ children }: AdminLayoutProps) {
  const pathname = usePathname();
  const router = useRouter();
  const [isAdmin, setIsAdmin] = useState<boolean | null>(null);
  const [loading, setLoading] = useState(true);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  // Close mobile drawer on route change
  useEffect(() => {
    setMobileNavOpen(false);
  }, [pathname]);

  // Body scroll lock & Escape handler while mobile sidebar drawer is open
  useEffect(() => {
    if (!mobileNavOpen) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileNavOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [mobileNavOpen]);

  const partnerSubNav = [
    { label: "Overview", href: "/admin/agency-partners", icon: LayoutDashboard, exact: true },
    { label: "Applications", href: "/admin/partner-applications", icon: Handshake },
    { label: "Partners", href: "/admin/partners", icon: UserCheck },
    { label: "Referrals", href: "/admin/partner-referrals", icon: GitBranch },
    { label: "Commissions", href: "/admin/partner-commissions", icon: Receipt },
    {
      label: "Payouts",
      href: "/admin/partner-payouts",
      icon: Banknote,
      excludePrefix: "/admin/partner-payouts/batches",
    },
    { label: "Payout Batches", href: "/admin/partner-payouts/batches", icon: Layers },
    { label: "Payout Profiles", href: "/admin/partner-payout-profiles", icon: Landmark },
    { label: "Analytics", href: "/admin/agency-partners/analytics", icon: TrendingUp },
    { label: "Program Settings", href: "/admin/agency-partners/settings", icon: Settings },
  ];

  const isPartnerRouteActive = partnerSubNav.some(
    (sub) =>
      pathname === sub.href ||
      (!sub.exact &&
        pathname?.startsWith(`${sub.href}/`) &&
        (!sub.excludePrefix || !pathname.startsWith(sub.excludePrefix)))
  );

  const [partnerNavOpen, setPartnerNavOpen] = useState<boolean>(isPartnerRouteActive);

  useEffect(() => {
    if (isPartnerRouteActive) {
      setPartnerNavOpen(true);
    }
  }, [isPartnerRouteActive]);

  useEffect(() => {
    let mounted = true;
    const verifyAdmin = async () => {
      try {
        const authData = await api.getCurrentUser();
        if (mounted) {
          if (authData?.user?.role === "admin") {
            setIsAdmin(true);
          } else {
            setIsAdmin(false);
          }
        }
      } catch (err: any) {
        if (mounted) {
          setIsAdmin(false);
        }
      } finally {
        if (mounted) setLoading(false);
      }
    };
    verifyAdmin();
    return () => {
      mounted = false;
    };
  }, []);

  const navItems = [
    { label: "Overview & Metrics", href: "/admin", icon: BarChart3 },
    { label: "Users & Accounts", href: "/admin/users", icon: Users },
    { label: "Organizations", href: "/admin/organizations", icon: Building2 },
    { label: "Websites", href: "/admin/websites", icon: Globe },
    { label: "Scans & Queues", href: "/admin/scans", icon: Radio },
    { label: "Subscriptions & Plans", href: "/admin/subscriptions", icon: CreditCard },
    { label: "Blog CMS", href: "/admin/blog", icon: BookOpen },
    { label: "Featured On", href: "/admin/featured-badges", icon: Award },
    { label: "Support & Inquiries", href: "/admin/support", icon: LifeBuoy },
  ];

  const postPartnerNavItems = [
    { label: "Analytics", href: "/admin/analytics", icon: TrendingUp },
    { label: "System Health", href: "/admin/system", icon: Server },
    { label: "Audit Logs", href: "/admin/audit-logs", icon: ShieldCheck },
    { label: "Security Badge Policy", href: "/admin/security-badge/policy", icon: ShieldCheck },
  ];

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center text-slate-400 gap-3">
        <Loader2 className="w-8 h-8 animate-spin text-sky-400" />
        <p className="text-xs font-medium tracking-wide">Verifying Administrator Privileges...</p>
      </div>
    );
  }

  if (isAdmin === false) {
    return (
      <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center p-6 text-center">
        <div className="bg-slate-900 border border-red-900/60 p-8 rounded-2xl max-w-md w-full space-y-4 shadow-2xl">
          <div className="w-12 h-12 bg-red-950/80 border border-red-800 text-red-400 rounded-full flex items-center justify-center mx-auto">
            <Lock className="w-6 h-6" />
          </div>
          <h2 className="text-lg font-bold text-white tracking-tight">Access Denied (403 Forbidden)</h2>
          <p className="text-xs text-slate-400 leading-relaxed">
            You do not have administrative permissions to view the SiteSecura Admin Control Center.
            Every admin endpoint strictly enforces backend verification.
          </p>
          <div className="pt-2">
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-700 text-white text-xs font-semibold rounded-xl transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              Return to Customer Dashboard
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 flex flex-col lg:flex-row">
      {/* Mobile Header Bar (< lg) */}
      <header className="lg:hidden sticky top-0 z-30 h-14 px-4 flex items-center justify-between border-b border-slate-800 bg-slate-950 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <ShieldAlert className="w-5 h-5 text-red-500 shrink-0" aria-hidden="true" />
          <span className="font-bold text-sm text-white tracking-wide truncate">SiteSecura Admin</span>
        </div>
        <button
          type="button"
          onClick={() => setMobileNavOpen((prev) => !prev)}
          aria-expanded={mobileNavOpen}
          aria-controls="admin-mobile-sidebar"
          aria-label="Toggle admin navigation"
          className="min-h-[44px] min-w-[44px] inline-flex items-center justify-center p-2 rounded-lg text-slate-300 hover:text-white hover:bg-slate-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
        >
          {mobileNavOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
        </button>
      </header>

      {/* Mobile Backdrop */}
      {mobileNavOpen && (
        <div
          className="fixed inset-0 z-40 bg-slate-950/70 lg:hidden"
          onClick={() => setMobileNavOpen(false)}
          aria-hidden="true"
        />
      )}

      {/* Admin Sidebar */}
      <aside
        id="admin-mobile-sidebar"
        className={`fixed inset-y-0 left-0 z-50 w-64 max-w-[85vw] border-r border-slate-800 bg-slate-950 flex flex-col shrink-0 transition-transform duration-200 lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${
          mobileNavOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="h-16 px-6 flex items-center justify-between border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <ShieldAlert className="w-5 h-5 text-red-500" />
            <span className="font-bold text-sm text-white tracking-wide">
              SiteSecura Admin
            </span>
          </div>
          <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-red-950/80 text-red-400 border border-red-800">
            Root
          </span>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto" aria-label="Admin Navigation">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active =
              pathname === item.href ||
              (item.href !== "/admin" && pathname?.startsWith(`${item.href}/`));
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileNavOpen(false)}
                aria-current={active ? "page" : undefined}
                className={`flex items-center gap-3 px-3 py-2 rounded-xl text-xs font-medium transition-colors ${
                  active
                    ? "bg-slate-800 text-white font-semibold shadow-sm"
                    : "text-slate-400 hover:bg-slate-900 hover:text-white"
                }`}
              >
                <Icon className={`w-4 h-4 ${active ? "text-sky-400" : "text-slate-500"}`} />
                <span>{item.label}</span>
              </Link>
            );
          })}

          {/* Consolidated Agency Partner Management Section */}
          <div className="pt-1">
            <div
              className={`flex items-center justify-between rounded-xl transition-colors ${
                isPartnerRouteActive
                  ? "bg-slate-800/90 text-white"
                  : "text-slate-400 hover:bg-slate-900 hover:text-white"
              }`}
            >
              <Link
                href="/admin/agency-partners"
                onClick={() => {
                  setPartnerNavOpen(true);
                  setMobileNavOpen(false);
                }}
                aria-current={pathname === "/admin/agency-partners" ? "page" : undefined}
                className="flex-1 flex items-center gap-3 px-3 py-2 text-xs font-medium focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 rounded-l-xl"
              >
                <Handshake
                  className={`w-4 h-4 shrink-0 ${
                    isPartnerRouteActive ? "text-sky-400" : "text-slate-500"
                  }`}
                />
                <span>Agency Partner</span>
              </Link>
              <button
                type="button"
                aria-label={
                  partnerNavOpen ? "Collapse Agency Partner menu" : "Expand Agency Partner menu"
                }
                aria-expanded={partnerNavOpen}
                aria-controls="admin-agency-partner-submenu"
                onClick={() => setPartnerNavOpen((prev) => !prev)}
                className="p-2 text-slate-400 hover:text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 rounded-r-xl"
              >
                {partnerNavOpen ? (
                  <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
                ) : (
                  <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
                )}
              </button>
            </div>

            {partnerNavOpen && (
              <div
                id="admin-agency-partner-submenu"
                className="mt-1 ml-3 pl-2.5 border-l border-slate-800 space-y-0.5"
              >
                {partnerSubNav.map((sub) => {
                  const SubIcon = sub.icon;
                  const subActive =
                    pathname === sub.href ||
                    (!sub.exact &&
                      pathname?.startsWith(`${sub.href}/`) &&
                      (!sub.excludePrefix || !pathname.startsWith(sub.excludePrefix)));
                  return (
                    <Link
                      key={sub.href}
                      href={sub.href}
                      onClick={() => setMobileNavOpen(false)}
                      aria-current={subActive ? "page" : undefined}
                      className={`flex items-center gap-2.5 px-2.5 py-1.5 rounded-lg text-[11px] font-medium transition-colors ${
                        subActive
                          ? "bg-sky-600/20 text-sky-300 font-semibold border border-sky-500/30"
                          : "text-slate-400 hover:bg-slate-900 hover:text-white"
                      }`}
                    >
                      <SubIcon
                        className={`w-3.5 h-3.5 shrink-0 ${
                          subActive ? "text-sky-400" : "text-slate-500"
                        }`}
                      />
                      <span>{sub.label}</span>
                    </Link>
                  );
                })}
              </div>
            )}
          </div>

          {postPartnerNavItems.map((item) => {
            const Icon = item.icon;
            const active =
              pathname === item.href ||
              (item.href !== "/admin" && pathname?.startsWith(`${item.href}/`));
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileNavOpen(false)}
                aria-current={active ? "page" : undefined}
                className={`flex items-center gap-3 px-3 py-2 rounded-xl text-xs font-medium transition-colors ${
                  active
                    ? "bg-slate-800 text-white font-semibold shadow-sm"
                    : "text-slate-400 hover:bg-slate-900 hover:text-white"
                }`}
              >
                <Icon className={`w-4 h-4 ${active ? "text-sky-400" : "text-slate-500"}`} />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="p-4 border-t border-slate-800">
          <Link
            href="/dashboard"
            onClick={() => setMobileNavOpen(false)}
            className="min-h-[40px] flex items-center gap-2 text-xs font-semibold text-slate-400 hover:text-white transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Back to Dashboard
          </Link>
        </div>
      </aside>

      {/* Admin Content Area */}
      <div className="flex-1 flex flex-col min-w-0 bg-slate-900 overflow-y-auto">
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
