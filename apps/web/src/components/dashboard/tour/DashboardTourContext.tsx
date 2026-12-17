"use client";

import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useAuth } from "@/components/auth/AuthProvider";
import {
  DASHBOARD_TOUR_STEPS,
  saveTourState,
  shouldShowWelcomeTour,
} from "@/lib/dashboardTour";
import { TourWelcomeModal } from "./TourWelcomeModal";
import { TourSpotlightOverlay } from "./TourSpotlightOverlay";

type TourPhase = "idle" | "welcome" | "active";

interface DashboardTourContextValue {
  phase: TourPhase;
  stepIndex: number;
  startTour: () => void;
  openWelcome: () => void;
  skipTour: () => void;
}

interface DashboardTourProviderProps {
  children: React.ReactNode;
  mobileDrawerOpen?: boolean;
  onSetMobileDrawer?: (open: boolean) => void;
  onTourActiveChange?: (active: boolean) => void;
}

const DashboardTourContext = createContext<DashboardTourContextValue>({
  phase: "idle",
  stepIndex: 0,
  startTour: () => {},
  openWelcome: () => {},
  skipTour: () => {},
});

export function useDashboardTour() {
  return useContext(DashboardTourContext);
}

export function DashboardTourProvider({
  children,
  mobileDrawerOpen = false,
  onSetMobileDrawer,
  onTourActiveChange,
}: DashboardTourProviderProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, profile, loading: authLoading, isAuthenticated, onboardingStatus } = useAuth();

  const stableUserId = profile?.id || user?.uid || null;

  const [phase, setPhase] = useState<TourPhase>("idle");
  const [stepIndex, setStepIndex] = useState(0);

  const autoCheckedUserRef = useRef<string | null>(null);
  const pendingManualStartRef = useRef(false);
  const priorDrawerOpenRef = useRef<boolean | null>(null);
  const mobileDrawerOpenRef = useRef(mobileDrawerOpen);
  mobileDrawerOpenRef.current = mobileDrawerOpen;

  const restoreDrawerIfManaged = useCallback(() => {
    if (priorDrawerOpenRef.current !== null && onSetMobileDrawer) {
      onSetMobileDrawer(priorDrawerOpenRef.current);
      priorDrawerOpenRef.current = null;
    }
  }, [onSetMobileDrawer]);

  // Clear tour state cleanly on sign-out or user switch
  useEffect(() => {
    if (!isAuthenticated || !stableUserId) {
      setPhase("idle");
      setStepIndex(0);
      autoCheckedUserRef.current = null;
      restoreDrawerIfManaged();
    }
  }, [isAuthenticated, stableUserId, restoreDrawerIfManaged]);

  // Notify parent layout whether tour owns Escape/focus interactions
  useEffect(() => {
    onTourActiveChange?.(phase !== "idle");
  }, [phase, onTourActiveChange]);

  // Coordinate mobile drawer visibility for sidebar tour steps on viewports < 1024px
  useEffect(() => {
    if (!onSetMobileDrawer) return;
    if (phase !== "active") {
      restoreDrawerIfManaged();
      return;
    }

    const currentStep = DASHBOARD_TOUR_STEPS[stepIndex];
    const isMobileViewport = typeof window !== "undefined" && window.innerWidth < 1024;
    if (currentStep?.isSidebarTarget && isMobileViewport) {
      if (priorDrawerOpenRef.current === null) {
        priorDrawerOpenRef.current = mobileDrawerOpenRef.current;
      }
      if (!mobileDrawerOpenRef.current) {
        onSetMobileDrawer(true);
      }
    } else {
      restoreDrawerIfManaged();
    }
  }, [phase, stepIndex, onSetMobileDrawer, restoreDrawerIfManaged]);

  // First-time authenticated V2 eligibility check (strictly post auth resolution)
  useEffect(() => {
    if (authLoading || !isAuthenticated || !stableUserId) return;

    if (pendingManualStartRef.current && pathname === "/dashboard") {
      pendingManualStartRef.current = false;
      setStepIndex(0);
      setPhase("active");
      return;
    }

    if (autoCheckedUserRef.current === stableUserId) return;

    if (
      shouldShowWelcomeTour({
        authLoading,
        isAuthenticated,
        userId: stableUserId,
        onboardingStatus,
        pathname,
      })
    ) {
      autoCheckedUserRef.current = stableUserId;
      setPhase("welcome");
    } else if (pathname === "/dashboard") {
      autoCheckedUserRef.current = stableUserId;
    }
  }, [authLoading, isAuthenticated, stableUserId, onboardingStatus, pathname]);

  const startTour = useCallback(() => {
    if (!isAuthenticated || authLoading) return;
    autoCheckedUserRef.current = stableUserId;
    if (pathname !== "/dashboard") {
      pendingManualStartRef.current = true;
      router.push("/dashboard");
      return;
    }
    setStepIndex(0);
    setPhase("active");
  }, [isAuthenticated, authLoading, stableUserId, pathname, router]);

  const openWelcome = useCallback(() => {
    if (!isAuthenticated || authLoading) return;
    setPhase("welcome");
  }, [isAuthenticated, authLoading]);

  const handleTakeTour = useCallback(() => {
    autoCheckedUserRef.current = stableUserId;
    setStepIndex(0);
    setPhase("active");
  }, [stableUserId]);

  const skipTour = useCallback(() => {
    saveTourState(stableUserId, "dismissed");
    autoCheckedUserRef.current = stableUserId;
    setPhase("idle");
    setStepIndex(0);
    restoreDrawerIfManaged();
  }, [stableUserId, restoreDrawerIfManaged]);

  const finishTour = useCallback(() => {
    saveTourState(stableUserId, "completed");
    autoCheckedUserRef.current = stableUserId;
    setPhase("idle");
    setStepIndex(0);
    restoreDrawerIfManaged();
  }, [stableUserId, restoreDrawerIfManaged]);

  const nextStep = useCallback(() => {
    setStepIndex((prev) => Math.min(DASHBOARD_TOUR_STEPS.length - 1, prev + 1));
  }, []);

  const prevStep = useCallback(() => {
    setStepIndex((prev) => Math.max(0, prev - 1));
  }, []);

  return (
    <DashboardTourContext.Provider
      value={{
        phase,
        stepIndex,
        startTour,
        openWelcome,
        skipTour,
      }}
    >
      {children}

      <TourWelcomeModal
        open={isAuthenticated && !authLoading && phase === "welcome"}
        onTakeTour={handleTakeTour}
        onSkip={skipTour}
      />

      <TourSpotlightOverlay
        active={isAuthenticated && !authLoading && phase === "active"}
        stepIndex={stepIndex}
        onNext={nextStep}
        onPrevious={prevStep}
        onSkip={skipTour}
        onFinish={finishTour}
      />
    </DashboardTourContext.Provider>
  );
}
