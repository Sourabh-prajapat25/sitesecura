"use client";

import React, { createContext, useContext, useEffect, useState, useCallback, useRef } from "react";
import { User } from "firebase/auth";
import {
  subscribeToAuthState,
  signOutUser,
  getFirebaseIdToken,
  reloadCurrentUser,
} from "@/lib/auth";
import { api } from "@/lib/api";
import { UserProfile, Organization, SubscriptionPlan, OnboardingStatus } from "@/types";
import { normalizePlan } from "@/lib/entitlements";
import { captureUtmAttribution } from "@/lib/analytics";
import { DashboardLoadError, extractDashboardLoadError } from "@/components/dashboard/DashboardLoadErrorBanner";

interface AuthContextType {
  user: User | null;
  profile: UserProfile | null;
  organization: Organization | null;
  plan: SubscriptionPlan;
  onboardingStatus: OnboardingStatus | null;
  authError: DashboardLoadError | null;
  loading: boolean;
  isAuthenticated: boolean;
  isEmailVerified: boolean;
  reloadUser: () => Promise<User | null>;
  logout: () => Promise<void>;
  getIdToken: (forceRefresh?: boolean) => Promise<string | null>;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType>({
  user: null,
  profile: null,
  organization: null,
  plan: "free",
  onboardingStatus: null,
  authError: null,
  loading: true,
  isAuthenticated: false,
  isEmailVerified: false,
  reloadUser: async () => null,
  logout: async () => {},
  getIdToken: async () => null,
  refreshProfile: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [plan, setPlan] = useState<SubscriptionPlan>("free");
  const [onboardingStatus, setOnboardingStatus] = useState<OnboardingStatus | null>(null);
  const [authError, setAuthError] = useState<DashboardLoadError | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const fetchProfile = useCallback(async (_firebaseUser: User) => {
    setAuthError(null);
    try {
      const syncRes = await api.syncUser();
      setProfile(syncRes.user);
      setOrganization(syncRes.organization);
      setPlan(normalizePlan(syncRes.plan));
      setOnboardingStatus(syncRes.onboarding_status || "completed");
    } catch {
      try {
        const res = await api.getCurrentUser();
        setProfile(res.user);
        setOrganization(res.organization);
        setPlan(normalizePlan(res.plan));
        setOnboardingStatus((res as any).onboarding_status || "completed");
      } catch (e) {
        // Never mask API/Firebase token failures with a synthetic 'free' profile
        setProfile(null);
        setOrganization(null);
        setOnboardingStatus(null);
        setAuthError(
          extractDashboardLoadError(
            e,
            "Unable to verify your workspace account with the SiteSecura backend."
          )
        );
      }
    }
  }, []);

  const refreshProfile = useCallback(async () => {
    if (user) {
      await fetchProfile(user);
    }
  }, [user, fetchProfile]);

  useEffect(() => {
    captureUtmAttribution();
  }, []);

  useEffect(() => {
    const unsubscribe = subscribeToAuthState(async (firebaseUser) => {
      setUser(firebaseUser);
      if (firebaseUser) {
        await fetchProfile(firebaseUser);
      } else {
        setProfile(null);
        setOrganization(null);
        setPlan("free");
        setOnboardingStatus(null);
        setAuthError(null);
      }
      setLoading(false);
    });

    return () => unsubscribe();
  }, [fetchProfile]);

  const reloadUser = useCallback(async (): Promise<User | null> => {
    const updated = await reloadCurrentUser();
    setUser(updated ? ({ ...updated } as User) : null);
    if (updated) {
      await fetchProfile(updated);
    }
    return updated;
  }, [fetchProfile]);

  const logout = async () => {
    await signOutUser();
    setUser(null);
    setProfile(null);
    setOrganization(null);
    setPlan("free");
    setOnboardingStatus(null);
    setAuthError(null);
  };

  const getIdToken = async (forceRefresh = false) => {
    return await getFirebaseIdToken(forceRefresh);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        profile,
        organization,
        plan,
        onboardingStatus,
        authError,
        loading,
        isAuthenticated: !!user,
        isEmailVerified: Boolean(user?.emailVerified),
        reloadUser,
        logout,
        getIdToken,
        refreshProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextType {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
