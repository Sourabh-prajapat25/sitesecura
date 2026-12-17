"use client";

import React, { useState, useEffect, useRef, useCallback } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Shield,
  ShieldAlert,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthProvider";
import { normalizePlan } from "@/lib/entitlements";
import { DashboardLoadErrorBanner } from "@/components/dashboard/DashboardLoadErrorBanner";
import { DashboardSidebar } from "@/components/dashboard/DashboardSidebar";
import { DashboardTopbar } from "@/components/dashboard/DashboardTopbar";
import { DashboardTourProvider } from "@/components/dashboard/tour/DashboardTourContext";

interface DashboardLayoutProps {
  children: React.ReactNode;
}

export function DashboardLayout({ children }: DashboardLayoutProps) {
  const pathname = usePathname();
  const router = useRouter();
  const {
    user,
    profile: authProfile,
    organization: authOrg,
    plan,
    onboardingStatus,
    authError,
    loading: authLoading,
    isAuthenticated,
    logout,
    refreshProfile,
  } = useAuth();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [tourActive, setTourActive] = useState(false);

  const mobileTriggerRef = useRef<HTMLButtonElement | null>(null);
  const drawerCloseButtonRef = useRef<HTMLButtonElement | null>(null);
  const drawerContainerRef = useRef<HTMLDivElement | null>(null);

  const closeMobileDrawer = useCallback((restoreFocus = false) => {
    setMobileOpen(false);
    if (restoreFocus) {
      requestAnimationFrame(() => {
        mobileTriggerRef.current?.focus();
      });
    }
  }, []);

  // Close mobile drawer on route navigation
  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  // Body scroll lock, initial focus management, focus trap & Escape handling when drawer is open
  // Yield Escape & focus trap when the guided onboarding tour owns the viewport overlay
  useEffect(() => {
    if (!mobileOpen || tourActive) return;

    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const rafId = requestAnimationFrame(() => {
      drawerCloseButtonRef.current?.focus();
    });

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        closeMobileDrawer(true);
        return;
      }

      if (e.key === "Tab" && drawerContainerRef.current) {
        const focusable = drawerContainerRef.current.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
        );
        if (focusable.length === 0) return;

        const first = focusable[0];
        const last = focusable[focusable.length - 1];

        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => {
      cancelAnimationFrame(rafId);
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [mobileOpen, tourActive, closeMobileDrawer]);

  // Client-side route protection & Onboarding guard
  useEffect(() => {
    if (!authLoading) {
      if (!isAuthenticated) {
        router.push("/login");
      } else if (onboardingStatus === "pending_plan_selection") {
        router.push("/onboarding/plan");
      }
    }
  }, [authLoading, isAuthenticated, onboardingStatus, router]);

  const handleSignOut = async () => {
    await logout();
    router.push("/login");
  };

  // Theme classes (dark, dashboard-theme-dark / dashboard-theme-light) live on <html>
  // via blocking <head> script + ThemeProvider so auth loading never flashes dark when light is saved.
  if (authLoading) {
    return (
      <div className="dashboard-theme min-h-screen dashboard-page-surface flex flex-col items-center justify-center p-6">
        <div className="flex flex-col items-center gap-4 text-center">
          <div className="relative w-12 h-12">
            <div className="w-12 h-12 border-4 border-[var(--dashboard-border)] border-t-[var(--dashboard-primary)] rounded-full animate-spin" />
            <Shield className="w-5 h-5 text-[var(--dashboard-primary)] absolute inset-0 m-auto" />
          </div>
          <p className="text-xs font-semibold text-[var(--dashboard-text-secondary)]">Loading your workspace...</p>
        </div>
      </div>
    );
  }

  // Unauthenticated state (Redirecting to /login)
  if (!isAuthenticated) {
    return null;
  }

  const normalizedPlan = normalizePlan(plan);
  const planLoading = Boolean(isAuthenticated && !authProfile && !authError);
  const planUnavailable = Boolean(authError && !authProfile);

  return (
    <DashboardTourProvider
      mobileDrawerOpen={mobileOpen}
      onSetMobileDrawer={setMobileOpen}
      onTourActiveChange={setTourActive}
    >
      <div className="dashboard-theme min-h-screen dashboard-page-surface transition-colors duration-150 motion-reduce:transition-none">
      {/* Desktop Fixed Sidebar (1024px+) */}
      <aside className="hidden lg:flex flex-col w-[280px] fixed inset-y-0 left-0 z-30 border-r dashboard-sidebar-surface h-screen transition-colors duration-150 motion-reduce:transition-none">
        <DashboardSidebar
          pathname={pathname}
          plan={normalizedPlan}
          planLoading={planLoading}
          planUnavailable={planUnavailable}
          profile={authProfile}
          organization={authOrg}
          fallbackDisplayName={user?.displayName}
          fallbackEmail={user?.email}
          onSignOut={handleSignOut}
        />
      </aside>

      {/* Main Content Area (offset matches 280px sidebar width) */}
      <div className="lg:pl-[280px] flex flex-col min-h-screen min-w-0">
        {/* Shared Dashboard Topbar (Desktop + Mobile/Tablet) */}
        <DashboardTopbar
          profile={authProfile}
          organization={authOrg}
          fallbackDisplayName={user?.displayName}
          fallbackEmail={user?.email}
          isAuthenticated={isAuthenticated}
          mobileNavOpen={mobileOpen}
          onOpenMobileNav={() => setMobileOpen((prev) => !prev)}
          mobileTriggerRef={mobileTriggerRef}
          onSignOut={handleSignOut}
        />

        {/* Mobile & Tablet Slide-Over Drawer (<1024px) */}
        {mobileOpen && (
          <>
            <div
              className="lg:hidden fixed inset-0 z-40 bg-[var(--dashboard-overlay)] backdrop-blur-[2px] animate-in fade-in duration-150 motion-reduce:animate-none"
              onClick={() => closeMobileDrawer(true)}
              aria-hidden="true"
            />
            <div
              ref={drawerContainerRef}
              id="dashboard-mobile-drawer"
              role="dialog"
              aria-modal="true"
              aria-label="Dashboard navigation"
              className="lg:hidden fixed inset-y-0 left-0 z-50 w-[min(300px,calc(100vw-2rem))] max-w-full border-r dashboard-sidebar-surface shadow-2xl flex flex-col animate-in slide-in-from-left duration-200 motion-reduce:animate-none"
            >
              <DashboardSidebar
                pathname={pathname}
                plan={normalizedPlan}
                planLoading={planLoading}
                planUnavailable={planUnavailable}
                profile={authProfile}
                organization={authOrg}
                fallbackDisplayName={user?.displayName}
                fallbackEmail={user?.email}
                onSignOut={handleSignOut}
                onNavigate={() => setMobileOpen(false)}
                isMobileDrawer
                onCloseDrawer={() => closeMobileDrawer(true)}
                closeButtonRef={drawerCloseButtonRef}
              />
            </div>
          </>
        )}

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto space-y-6">
          {isAuthenticated && authError && (
            <DashboardLoadErrorBanner
              title="Account session verification issue"
              error={authError}
              onRetry={() => {
                void refreshProfile();
              }}
            />
          )}
          {isAuthenticated && user && !user.emailVerified && (
            <div className="p-4 rounded-2xl bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800/60 text-amber-900 dark:text-amber-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-xs">
              <div className="flex items-start gap-3">
                <ShieldAlert className="w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
                <div className="text-xs">
                  <p className="font-bold">Email verification pending</p>
                  <p className="text-amber-700 dark:text-amber-300 mt-0.5">
                    Please confirm your email address to ensure continuous background monitoring and uninterrupted security alerts.
                  </p>
                </div>
              </div>
              <Link
                href="/verify-email"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-amber-600 hover:bg-amber-700 text-white font-semibold text-xs shrink-0 shadow-xs transition-colors self-start sm:self-auto"
              >
                <span>Verify Email</span>
              </Link>
            </div>
          )}
          {children}
        </main>
      </div>
      </div>
    </DashboardTourProvider>
  );
}
