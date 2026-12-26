"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Bell,
  Building2,
  Check,
  CreditCard,
  KeyRound,
  Loader2,
  Moon,
  Palette,
  RefreshCw,
  Save,
  Shield,
  ShieldCheck,
  Sparkles,
  Sun,
  User,
} from "lucide-react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { UpgradeModal } from "@/components/UpgradeModal";
import { useTheme } from "@/components/theme/ThemeProvider";
import { api } from "@/lib/api";
import { resetUserPassword } from "@/lib/auth";
import {
  NOTIFICATION_PREFERENCE_ITEMS,
  applyLoadedNotificationPreferences,
  applyNotificationSaveFailure,
  applyNotificationSaveSuccess,
  buildNotificationPatchPayload,
  createInitialNotificationPrefsState,
  toggleNotificationDraftKey,
} from "@/lib/notificationPreferences";
import { useAuth } from "@/components/auth/AuthProvider";
import { canManageWorkspace, getWorkspaceRoleLabel } from "@/lib/permissions";
import type { NotificationPreferences, Organization, UserProfile } from "@/types";

type SettingsSection =
  | "profile"
  | "security"
  | "notifications"
  | "appearance"
  | "account";

interface NavItem {
  id: SettingsSection;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

export default function SettingsPage() {
  const { isAuthenticated, loading: authLoading, user, plan, membershipRole, isEmailVerified, refreshProfile } =
    useAuth();
  const { theme, setTheme } = useTheme();

  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [org, setOrg] = useState<Organization | null>(null);
  const [name, setName] = useState("");
  const [orgName, setOrgName] = useState("");

  const [profileSaving, setProfileSaving] = useState(false);
  const [profileError, setProfileError] = useState<string | null>(null);
  const [savedMessage, setSavedMessage] = useState<string | null>(null);

  const [passwordResetSending, setPasswordResetSending] = useState(false);
  const [passwordResetMsg, setPasswordResetMsg] = useState<string | null>(null);
  const [passwordResetErr, setPasswordResetErr] = useState<string | null>(null);

  const [prefsState, setPrefsState] = useState(createInitialNotificationPrefsState);
  const prefsSavingRef = useRef(false);

  const [upgradeModalOpen, setUpgradeModalOpen] = useState(false);
  const [activeSection, setActiveSection] = useState<SettingsSection>("profile");

  const loadNotificationPreferences = useCallback(async () => {
    setPrefsState((prev) => ({ ...prev, loading: true, loadError: null }));
    try {
      const res = await api.getNotificationPreferences();
      setPrefsState((prev) => applyLoadedNotificationPreferences(prev, res.preferences));
    } catch (e) {
      const msg = e instanceof Error ? e.message : "Failed to load notification preferences.";
      setPrefsState((prev) => ({ ...prev, loading: false, loadError: msg }));
    }
  }, []);

  useEffect(() => {
    if (!authLoading && isAuthenticated) {
      const load = async () => {
        try {
          const res = await api.getCurrentUser();
          const hydratedUser = {
            ...res.user,
            membership_role: res.membership_role ?? res.user.membership_role ?? null,
          };
          setProfile(hydratedUser);
          setOrg(res.organization);
          setName(res.user.name || "");
          setOrgName(res.organization.name || "");
        } catch (e) {
          console.error("Failed to fetch settings profile:", e);
        }
      };
      void load();
      void loadNotificationPreferences();
    }
  }, [authLoading, isAuthenticated, loadNotificationPreferences]);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const hash = window.location.hash.replace("#", "") as SettingsSection;
      if (["profile", "security", "notifications", "appearance", "account"].includes(hash)) {
        setActiveSection(hash);
      }
    }
  }, []);

  const canRenameOrg = canManageWorkspace(profile, membershipRole);

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setProfileError("Full name cannot be empty.");
      return;
    }

    setProfileSaving(true);
    setProfileError(null);
    setSavedMessage(null);

    try {
      const payload: { name?: string; organization_name?: string } = {
        name: name.trim(),
      };
      if (canRenameOrg && orgName.trim()) {
        payload.organization_name = orgName.trim();
      }
      const res = await api.updateProfile(payload);
      setProfile({
        ...res.user,
        membership_role: res.membership_role ?? res.user.membership_role ?? profile?.membership_role ?? null,
      });
      setOrg(res.organization);
      setName(res.user.name || "");
      setOrgName(res.organization.name || "");
      await refreshProfile();
      setSavedMessage("Profile settings saved.");
    } catch (err: unknown) {
      setProfileError(
        err instanceof Error && err.message ? err.message : "Failed to save profile settings."
      );
    } finally {
      setProfileSaving(false);
    }
  };

  const handleSendPasswordReset = async () => {
    const email = profile?.email || user?.email;
    if (!email) return;
    setPasswordResetSending(true);
    setPasswordResetErr(null);
    setPasswordResetMsg(null);
    try {
      await resetUserPassword(email);
      setPasswordResetMsg(`Password reset email sent to ${email}.`);
    } catch (err: unknown) {
      setPasswordResetErr(
        err instanceof Error ? err.message : "Could not dispatch password reset email."
      );
    } finally {
      setPasswordResetSending(false);
    }
  };

  const handleTogglePreference = (key: keyof NotificationPreferences) => {
    setSavedMessage(null);
    setPrefsState((prev) => toggleNotificationDraftKey(prev, key));
  };

  const handleSavePreferences = async (e: React.FormEvent) => {
    e.preventDefault();
    if (prefsSavingRef.current || prefsState.loading || prefsState.saving) return;

    const patchPayload = buildNotificationPatchPayload(prefsState.draft, prefsState.persisted);
    const payloadToSend = Object.keys(patchPayload).length > 0 ? patchPayload : prefsState.draft;

    prefsSavingRef.current = true;
    setSavedMessage(null);
    setPrefsState((prev) => ({ ...prev, saving: true, saveError: null }));

    try {
      const res = await api.updateNotificationPreferences(payloadToSend);
      setPrefsState((prev) => applyNotificationSaveSuccess(prev, res.preferences));
      setSavedMessage("Notification preferences saved.");
    } catch (e) {
      const msg =
        e instanceof Error ? e.message : "Failed to save notification preferences.";
      setPrefsState((prev) => applyNotificationSaveFailure(prev, msg));
    } finally {
      prefsSavingRef.current = false;
    }
  };

  const navItems: NavItem[] = [
    { id: "profile", label: "Profile & Workspace", icon: User },
    { id: "security", label: "Account Security", icon: Shield },
    { id: "notifications", label: "Notification Preferences", icon: Bell },
    { id: "appearance", label: "Appearance", icon: Palette },
    { id: "account", label: "Account & Plan", icon: CreditCard },
  ];

  return (
    <DashboardLayout>
      <div className="space-y-6 pb-8">
        <section aria-labelledby="settings-page-title" className="space-y-1.5">
          <h1
            id="settings-page-title"
            className="text-2xl sm:text-[30px] font-bold tracking-tight text-[var(--dashboard-text-primary)] leading-tight"
          >
            Account Settings
          </h1>
          <p className="text-sm text-[var(--dashboard-text-secondary)] max-w-2xl">
            Manage your persisted profile identity, Firebase security status, notification emails, and dashboard theme.
          </p>
        </section>

        {savedMessage && (
          <div
            role="status"
            className="p-4 rounded-xl border border-[var(--dashboard-success-border)] bg-[var(--dashboard-success-bg)] text-xs text-[var(--dashboard-success)] font-semibold flex items-center justify-between gap-3"
          >
            <div className="flex items-center gap-2">
              <Check className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>{savedMessage}</span>
            </div>
            <button
              type="button"
              onClick={() => setSavedMessage(null)}
              className="underline text-[11px] cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Mobile Section Switcher */}
        <div className="lg:hidden rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-3.5 space-y-1.5">
          <label htmlFor="mobile-settings-nav" className="block text-xs font-semibold text-[var(--dashboard-text-primary)]">
            Settings Section
          </label>
          <select
            id="mobile-settings-nav"
            value={activeSection}
            onChange={(e) => setActiveSection(e.target.value as SettingsSection)}
            className="w-full h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)]"
          >
            {navItems.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* Desktop Sidebar */}
          <nav aria-label="Settings sections" className="lg:col-span-3 hidden lg:block lg:sticky lg:top-6">
            <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-2 shadow-[var(--dashboard-shadow-sm)] space-y-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                const isActive = activeSection === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setActiveSection(item.id)}
                    className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold text-left transition-colors cursor-pointer ${
                      isActive
                        ? "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border border-[var(--dashboard-info-border)]"
                        : "text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)]"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </div>
          </nav>

          {/* Main Panel */}
          <div className="lg:col-span-9 space-y-6">
            {/* 1. Profile & Workspace */}
            {activeSection === "profile" && (
              <section className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 sm:p-7 shadow-[var(--dashboard-shadow-sm)] space-y-5">
                <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--dashboard-border-subtle)]">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] flex items-center justify-center">
                      <User className="w-5 h-5" aria-hidden="true" />
                    </div>
                    <div>
                      <h2 className="text-sm font-bold text-[var(--dashboard-text-primary)]">
                        Profile Information
                      </h2>
                      <p className="text-xs text-[var(--dashboard-text-secondary)]">
                        Changes are persisted to your PostgreSQL account record.
                      </p>
                    </div>
                  </div>
                  <span className="px-2.5 py-1 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[11px] font-semibold uppercase text-[var(--dashboard-text-secondary)]">
                    {getWorkspaceRoleLabel(profile, membershipRole)}
                  </span>
                </div>

                {profileError && (
                  <div className="p-3 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-xs text-[var(--dashboard-critical)] flex items-center gap-2">
                    <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>{profileError}</span>
                  </div>
                )}

                <form onSubmit={handleSaveProfile} className="space-y-4 text-xs">
                  <div>
                    <label htmlFor="settings-name" className="block font-semibold text-[var(--dashboard-text-primary)] mb-1.5">
                      Full Name
                    </label>
                    <input
                      id="settings-name"
                      type="text"
                      required
                      maxLength={120}
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="Enter your full name"
                      className="w-full h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)]"
                    />
                  </div>

                  <div>
                    <label htmlFor="settings-org-name" className="block font-semibold text-[var(--dashboard-text-primary)] mb-1.5">
                      Workspace / Organization Name
                    </label>
                    <input
                      id="settings-org-name"
                      type="text"
                      maxLength={150}
                      disabled={!canRenameOrg}
                      value={orgName}
                      onChange={(e) => setOrgName(e.target.value)}
                      placeholder="Organization Name"
                      className="w-full h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)] disabled:opacity-60"
                    />
                    {!canRenameOrg && (
                      <p className="text-[11px] text-[var(--dashboard-text-muted)] mt-1">
                        Only organization Owners and Admins can rename the workspace.
                      </p>
                    )}
                  </div>

                  <div>
                    <label htmlFor="settings-email" className="block font-semibold text-[var(--dashboard-text-primary)] mb-1.5">
                      Email Address
                    </label>
                    <input
                      id="settings-email"
                      type="email"
                      disabled
                      value={profile?.email || user?.email || ""}
                      className="w-full h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-sm text-[var(--dashboard-text-muted)] cursor-not-allowed"
                    />
                    <p className="text-[11px] text-[var(--dashboard-text-muted)] mt-1.5 flex items-center gap-1.5">
                      <Shield className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                      <span>Primary login email is controlled by Firebase Authentication.</span>
                    </p>
                  </div>

                  <div className="pt-2 flex justify-end">
                    <button
                      type="submit"
                      disabled={profileSaving || !name.trim()}
                      data-testid="save-profile-btn"
                      className="inline-flex items-center gap-2 h-10 px-5 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white font-semibold text-xs disabled:opacity-50 cursor-pointer"
                    >
                      {profileSaving ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                      ) : (
                        <Save className="w-3.5 h-3.5" aria-hidden="true" />
                      )}
                      <span>{profileSaving ? "Saving..." : "Save Profile"}</span>
                    </button>
                  </div>
                </form>
              </section>
            )}

            {/* 2. Security */}
            {activeSection === "security" && (
              <section className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 sm:p-7 shadow-[var(--dashboard-shadow-sm)] space-y-5">
                <div className="flex items-center gap-3 pb-3 border-b border-[var(--dashboard-border-subtle)]">
                  <div className="w-10 h-10 rounded-xl border border-[var(--dashboard-success-border)] bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] flex items-center justify-center">
                    <ShieldCheck className="w-5 h-5" aria-hidden="true" />
                  </div>
                  <div>
                    <h2 className="text-sm font-bold text-[var(--dashboard-text-primary)]">Account Security</h2>
                    <p className="text-xs text-[var(--dashboard-text-secondary)]">
                      Authentication state and password recovery managed via Firebase Identity.
                    </p>
                  </div>
                </div>

                {passwordResetMsg && (
                  <div className="p-3 rounded-xl border border-[var(--dashboard-success-border)] bg-[var(--dashboard-success-bg)] text-xs text-[var(--dashboard-success)]">
                    {passwordResetMsg}
                  </div>
                )}
                {passwordResetErr && (
                  <div className="p-3 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-xs text-[var(--dashboard-critical)]">
                    {passwordResetErr}
                  </div>
                )}

                <div className="divide-y divide-[var(--dashboard-border-subtle)] text-xs">
                  <div className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div>
                      <p className="font-semibold text-[var(--dashboard-text-primary)]">Email Verification</p>
                      <p className="text-[11px] text-[var(--dashboard-text-muted)]">
                        Verified email is required before sensitive operations.
                      </p>
                    </div>
                    <span
                      className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full border font-semibold ${
                        isEmailVerified
                          ? "bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border-[var(--dashboard-success-border)]"
                          : "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]"
                      }`}
                    >
                      {isEmailVerified ? "Verified" : "Pending Verification"}
                    </span>
                  </div>

                  <div className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div>
                      <p className="font-semibold text-[var(--dashboard-text-primary)]">Identity Provider</p>
                      <p className="text-[11px] text-[var(--dashboard-text-muted)]">
                        Passwords are never stored on SiteSecura servers.
                      </p>
                    </div>
                    <span className="font-mono px-2.5 py-1 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-primary)]">
                      Firebase JWT
                    </span>
                  </div>

                  <div className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div>
                      <p className="font-semibold text-[var(--dashboard-text-primary)]">Password Reset</p>
                      <p className="text-[11px] text-[var(--dashboard-text-muted)]">
                        Send a Firebase password reset link to {profile?.email || user?.email}.
                      </p>
                    </div>
                    <button
                      type="button"
                      disabled={passwordResetSending || !(profile?.email || user?.email)}
                      onClick={() => void handleSendPasswordReset()}
                      className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] disabled:opacity-50 cursor-pointer shrink-0"
                    >
                      <KeyRound className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                      <span>{passwordResetSending ? "Sending..." : "Send Reset Email"}</span>
                    </button>
                  </div>
                </div>
              </section>
            )}

            {/* 3. Notification Preferences */}
            {activeSection === "notifications" && (
              <section className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 sm:p-7 shadow-[var(--dashboard-shadow-sm)] space-y-5">
                <div className="flex items-center gap-3 pb-3 border-b border-[var(--dashboard-border-subtle)]">
                  <div className="w-10 h-10 rounded-xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] flex items-center justify-center">
                    <Bell className="w-5 h-5" aria-hidden="true" />
                  </div>
                  <div>
                    <h2 className="text-sm font-bold text-[var(--dashboard-text-primary)]">
                      Notification Preferences
                    </h2>
                    <p className="text-xs text-[var(--dashboard-text-secondary)]">
                      Configure automated security alert emails and digests.
                    </p>
                  </div>
                </div>

                <form onSubmit={handleSavePreferences} className="space-y-4">
                  {prefsState.loadError && (
                    <div role="alert" className="p-3.5 rounded-xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] text-xs text-[var(--dashboard-warning)] flex items-center justify-between gap-3">
                      <span>Could not load preferences: {prefsState.loadError}</span>
                      <button type="button" onClick={() => void loadNotificationPreferences()} className="underline font-semibold cursor-pointer">
                        <RefreshCw className="w-3.5 h-3.5 inline mr-1" aria-hidden="true" />
                        Retry
                      </button>
                    </div>
                  )}

                  {prefsState.saveError && (
                    <div role="alert" className="p-3.5 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-xs text-[var(--dashboard-critical)]">
                      {prefsState.saveError}
                    </div>
                  )}

                  {prefsState.loading ? (
                    <div className="p-6 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] flex items-center justify-center gap-2 text-xs text-[var(--dashboard-text-secondary)]">
                      <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                      <span>Loading preferences...</span>
                    </div>
                  ) : (
                    NOTIFICATION_PREFERENCE_ITEMS.map((item) => {
                      const isChecked = prefsState.draft[item.key];
                      const mutedByMaster = Boolean(item.dependsOnMaster && !prefsState.draft.email_alerts);
                      return (
                        <div
                          key={item.key}
                          className="p-4 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] flex items-start sm:items-center justify-between gap-3"
                        >
                          <div className="space-y-1">
                            <div className="flex items-center gap-2 flex-wrap">
                              <span className="text-xs font-bold text-[var(--dashboard-text-primary)]">
                                {item.title}
                              </span>
                              <span className="text-[10px] font-bold px-2 py-0.5 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] text-[var(--dashboard-text-secondary)]">
                                {isChecked ? "ON" : "OFF"}
                              </span>
                              {mutedByMaster && (
                                <span className="text-[10px] font-medium text-[var(--dashboard-warning)]">
                                  Paused while master email alerts are OFF
                                </span>
                              )}
                            </div>
                            <p className="text-[11px] text-[var(--dashboard-text-secondary)]">{item.description}</p>
                          </div>

                          <button
                            type="button"
                            role="switch"
                            aria-label={item.switchLabel}
                            aria-checked={isChecked}
                            disabled={prefsState.saving || prefsState.loading}
                            onClick={() => handleTogglePreference(item.key)}
                            className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors ${
                              isChecked ? "bg-[var(--dashboard-primary)]" : "bg-[var(--dashboard-border-strong)]"
                            }`}
                          >
                            <span
                              aria-hidden="true"
                              className={`inline-block h-5 w-5 transform rounded-full bg-white transition ${
                                isChecked ? "translate-x-5" : "translate-x-0"
                              }`}
                            />
                          </button>
                        </div>
                      );
                    })
                  )}

                  <div className="pt-2 flex flex-wrap items-center justify-between gap-3">
                    <span className="text-[11px] text-[var(--dashboard-text-muted)]">
                      {prefsState.dirty ? "You have unsaved notification changes." : "Preferences synced with backend."}
                    </span>
                    <button
                      type="submit"
                      disabled={prefsState.saving || prefsState.loading || !prefsState.dirty}
                      className="inline-flex items-center gap-2 h-10 px-5 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white font-semibold text-xs disabled:opacity-45 cursor-pointer"
                    >
                      {prefsState.saving ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Save className="w-3.5 h-3.5" />}
                      <span>{prefsState.saving ? "Saving..." : "Save Preferences"}</span>
                    </button>
                  </div>
                </form>
              </section>
            )}

            {/* 4. Appearance */}
            {activeSection === "appearance" && (
              <section className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 sm:p-7 shadow-[var(--dashboard-shadow-sm)] space-y-5">
                <div className="flex items-center gap-3 pb-3 border-b border-[var(--dashboard-border-subtle)]">
                  <div className="w-10 h-10 rounded-xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] flex items-center justify-center">
                    <Palette className="w-5 h-5" aria-hidden="true" />
                  </div>
                  <div>
                    <h2 className="text-sm font-bold text-[var(--dashboard-text-primary)]">Dashboard Appearance</h2>
                    <p className="text-xs text-[var(--dashboard-text-secondary)]">
                      Persisted locally for authenticated dashboard pages without modifying public pages.
                    </p>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <button
                    type="button"
                    onClick={() => setTheme("dark")}
                    className={`p-4 rounded-2xl border text-left space-y-2 cursor-pointer transition-colors ${
                      theme === "dark"
                        ? "border-[var(--dashboard-cyan)] bg-[var(--dashboard-info-bg)]"
                        : "border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)]"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <Moon className="w-5 h-5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                      {theme === "dark" && (
                        <span className="text-[10px] font-bold uppercase text-[var(--dashboard-cyan)]">Active</span>
                      )}
                    </div>
                    <p className="text-sm font-bold text-[var(--dashboard-text-primary)]">Dark Security Theme</p>
                    <p className="text-xs text-[var(--dashboard-text-secondary)]">Deep navy cybersecurity workspace.</p>
                  </button>

                  <button
                    type="button"
                    onClick={() => setTheme("light")}
                    className={`p-4 rounded-2xl border text-left space-y-2 cursor-pointer transition-colors ${
                      theme === "light"
                        ? "border-[var(--dashboard-cyan)] bg-[var(--dashboard-info-bg)]"
                        : "border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)]"
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <Sun className="w-5 h-5 text-[var(--dashboard-warning)]" aria-hidden="true" />
                      {theme === "light" && (
                        <span className="text-[10px] font-bold uppercase text-[var(--dashboard-cyan)]">Active</span>
                      )}
                    </div>
                    <p className="text-sm font-bold text-[var(--dashboard-text-primary)]">Light Workspace Theme</p>
                    <p className="text-xs text-[var(--dashboard-text-secondary)]">High-contrast clean daylight surfaces.</p>
                  </button>
                </div>
              </section>
            )}

            {/* 5. Account, Workspace & Danger Zone */}
            {activeSection === "account" && (
              <div className="space-y-6">
                <section className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 sm:p-7 shadow-[var(--dashboard-shadow-sm)] space-y-5">
                  <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-[var(--dashboard-border-subtle)]">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] flex items-center justify-center">
                        <Building2 className="w-5 h-5" aria-hidden="true" />
                      </div>
                      <div>
                        <h2 className="text-sm font-bold text-[var(--dashboard-text-primary)]">
                          Account &amp; Workspace Information
                        </h2>
                        <p className="text-xs text-[var(--dashboard-text-secondary)]">
                          Active subscription tier and tenant record details.
                        </p>
                      </div>
                    </div>
                    <span className="px-2.5 py-1 rounded-full border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] text-xs font-bold uppercase text-[var(--dashboard-cyan)]">
                      {plan}
                    </span>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                    <div className="p-4 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] space-y-1">
                      <span className="text-[11px] uppercase font-semibold text-[var(--dashboard-text-muted)]">
                        Organization
                      </span>
                      <p className="text-sm font-bold text-[var(--dashboard-text-primary)] truncate">
                        {org?.name || "Personal Workspace"}
                      </p>
                      <p className="font-mono text-[11px] text-[var(--dashboard-text-muted)]">
                        ID: {org?.id || "Not loaded"}
                      </p>
                    </div>

                    <div className="p-4 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] space-y-1">
                      <span className="text-[11px] uppercase font-semibold text-[var(--dashboard-text-muted)]">
                        Account Created
                      </span>
                      <p className="text-sm font-bold text-[var(--dashboard-text-primary)]">
                        {profile?.created_at
                          ? new Date(profile.created_at).toLocaleDateString(undefined, {
                              year: "numeric",
                              month: "short",
                              day: "numeric",
                            })
                          : "Not recorded"}
                      </p>
                      <p className="text-[11px] text-[var(--dashboard-text-secondary)]">
                        Status: {profile?.is_active !== false ? "Active" : "Inactive"}
                      </p>
                    </div>
                  </div>

                  <div className="flex justify-end">
                    {plan === "free" ? (
                      <button
                        type="button"
                        onClick={() => setUpgradeModalOpen(true)}
                        className="inline-flex items-center gap-1.5 h-9 px-4 rounded-xl bg-[var(--dashboard-primary)] text-white text-xs font-semibold cursor-pointer"
                      >
                        <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>Explore Paid Plans</span>
                      </button>
                    ) : (
                      <Link
                        href="/dashboard/billing"
                        className="inline-flex items-center gap-1.5 h-9 px-4 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold text-[var(--dashboard-text-primary)]"
                      >
                        <span>Manage Billing</span>
                        <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                      </Link>
                    )}
                  </div>
                </section>

                {/* Honest Danger Zone */}
                <section className="rounded-2xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] p-5 space-y-2.5">
                  <div className="flex items-center gap-2 text-sm font-bold text-[var(--dashboard-warning)]">
                    <AlertTriangle className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>Account Deletion &amp; Data Removal</span>
                  </div>
                  <p className="text-xs text-[var(--dashboard-text-secondary)] leading-relaxed">
                    To protect billing audit trails and tenant security records, self-service permanent account deletion is not enabled directly in the UI. Submit a verified request through Support Center to initiate account deactivation or GDPR removal.
                  </p>
                  <Link
                    href="/dashboard/support"
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--dashboard-cyan)] hover:underline"
                  >
                    <span>Open Support Center</span>
                    <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                  </Link>
                </section>
              </div>
            )}
          </div>
        </div>
      </div>

      <UpgradeModal
        isOpen={upgradeModalOpen}
        onClose={() => setUpgradeModalOpen(false)}
        contextType="general"
      />
    </DashboardLayout>
  );
}
