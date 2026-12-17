"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  Building2,
  CheckCircle2,
  Globe,
  Handshake,
  Loader2,
  LogIn,
  LogOut,
  MailCheck,
  RefreshCw,
  ShieldCheck,
  UserPlus,
  XCircle,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { AuthSocialButton } from "@/components/auth/AuthSocialButton";
import { useAuth } from "@/components/auth/AuthProvider";
import { PasswordInput } from "@/components/auth/PasswordInput";
import { ApiHttpError, api } from "@/lib/api";
import {
  getAuthErrorMessage,
  sendUserEmailVerification,
  signInWithEmail,
  signInWithGoogle,
  signUpWithEmail,
} from "@/lib/auth";
import type {
  CustomerEligibleOrganizationItem,
  CustomerReferralConfirmResponse,
  CustomerReferralDeclineResponse,
  CustomerReferralValidateResponse,
} from "@/types";

function extractFragmentToken(): string {
  if (typeof window === "undefined") return "";
  const rawHash = window.location.hash || "";
  if (!rawHash) return "";
  const cleanedHash = rawHash.startsWith("#") ? rawHash.slice(1) : rawHash;
  const params = new URLSearchParams(cleanedHash);
  return (params.get("token") || "").trim();
}

function formatDateTime(iso?: string | null): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

function PartnerConfirmReferralContent() {
  const {
    user,
    isAuthenticated,
    isEmailVerified,
    loading: authLoading,
    reloadUser,
    logout,
  } = useAuth();

  // Keep referral token strictly in React memory; never store in localStorage/sessionStorage.
  const [referralToken, setReferralToken] = useState<string>("");
  const [tokenInitialized, setTokenInitialized] = useState<boolean>(false);

  const [validating, setValidating] = useState<boolean>(true);
  const [validation, setValidation] = useState<CustomerReferralValidateResponse | null>(null);
  const [validateError, setValidateError] = useState<string | null>(null);

  const [authTab, setAuthTab] = useState<"signin" | "register">("signin");
  const [emailInput, setEmailInput] = useState<string>("");
  const [fullNameInput, setFullNameInput] = useState<string>("");
  const [passwordInput, setPasswordInput] = useState<string>("");
  const [agreedConsent, setAgreedConsent] = useState<boolean>(false);
  const [authSubmitting, setAuthSubmitting] = useState<boolean>(false);
  const [authError, setAuthError] = useState<string | null>(null);

  const [resendCooldown, setResendCooldown] = useState<number>(0);
  const [resendMessage, setResendMessage] = useState<string | null>(null);
  const [checkingVerify, setCheckingVerify] = useState<boolean>(false);

  const [orgsLoading, setOrgsLoading] = useState<boolean>(false);
  const [orgsError, setOrgsError] = useState<string | null>(null);
  const [organizations, setOrganizations] = useState<CustomerEligibleOrganizationItem[]>([]);
  const [selectedOrgId, setSelectedOrgId] = useState<string>("");

  const [confirming, setConfirming] = useState<boolean>(false);
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [confirmErrorCode, setConfirmErrorCode] = useState<string | null>(null);
  const [confirmedResult, setConfirmedResult] = useState<CustomerReferralConfirmResponse | null>(null);

  const [declineExpanded, setDeclineExpanded] = useState<boolean>(false);
  const [declineReason, setDeclineReason] = useState<string>("");
  const [declining, setDeclining] = useState<boolean>(false);
  const [declineError, setDeclineError] = useState<string | null>(null);
  const [declinedResult, setDeclinedResult] = useState<CustomerReferralDeclineResponse | null>(null);

  // Extract token from URL fragment and remove fragment from browser history immediately
  useEffect(() => {
    const token = extractFragmentToken();
    if (token) {
      setReferralToken(token);
      if (typeof window !== "undefined" && window.history?.replaceState) {
        window.history.replaceState(
          null,
          "",
          `${window.location.pathname}${window.location.search}`
        );
      }
    }
    setTokenInitialized(true);
  }, []);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = setInterval(() => {
      setResendCooldown((prev) => (prev > 1 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [resendCooldown]);

  const validateToken = useCallback(async (token: string) => {
    try {
      setValidating(true);
      setValidateError(null);
      const res = await api.validateCustomerReferral(token);
      setValidation(res);
      if (res.invited_email) {
        setEmailInput((prev) => prev || res.invited_email || "");
      }
    } catch (err: unknown) {
      if (err instanceof ApiHttpError) {
        setValidateError(err.message);
      } else {
        setValidateError("Unable to validate this referral link right now.");
      }
    } finally {
      setValidating(false);
    }
  }, []);

  useEffect(() => {
    if (!tokenInitialized) return;
    if (!referralToken) {
      setValidating(false);
      setValidation({
        valid: false,
        status: "invalid",
        message: "This referral link is missing its confirmation token. Please open the full link from your email.",
      });
      return;
    }
    validateToken(referralToken);
  }, [tokenInitialized, referralToken, validateToken]);

  const signedInEmailLower = (user?.email || "").trim().toLowerCase();
  const invitedEmailLower = (validation?.invited_email || "").trim().toLowerCase();
  const hasEmailMismatch =
    Boolean(isAuthenticated && invitedEmailLower && signedInEmailLower && signedInEmailLower !== invitedEmailLower) ||
    confirmErrorCode === "REFERRAL_EMAIL_MISMATCH";
  const needsVerification =
    Boolean(isAuthenticated && !isEmailVerified && !hasEmailMismatch) ||
    confirmErrorCode === "EMAIL_VERIFICATION_REQUIRED";

  const loadOrganizations = useCallback(async () => {
    if (!validation?.valid || !isAuthenticated || !isEmailVerified || hasEmailMismatch) {
      return;
    }
    try {
      setOrgsLoading(true);
      setOrgsError(null);
      const res = await api.getCustomerEligibleOrganizations(
        validation.submitted_website_domain || undefined
      );
      setOrganizations(res.organizations);
      const firstEligible = res.organizations.find((org) => org.eligible);
      setSelectedOrgId((prev) => {
        if (prev && res.organizations.some((o) => o.organization_id === prev && o.eligible)) {
          return prev;
        }
        return firstEligible ? firstEligible.organization_id : "";
      });
    } catch (err: unknown) {
      if (err instanceof ApiHttpError) {
        setOrgsError(err.message);
      } else {
        setOrgsError("Unable to load your SiteSecura organizations right now.");
      }
    } finally {
      setOrgsLoading(false);
    }
  }, [validation?.valid, validation?.submitted_website_domain, isAuthenticated, isEmailVerified, hasEmailMismatch]);

  useEffect(() => {
    if (!authLoading && isAuthenticated && isEmailVerified && !hasEmailMismatch && validation?.valid && !confirmedResult && !declinedResult) {
      loadOrganizations();
    }
  }, [
    authLoading,
    isAuthenticated,
    isEmailVerified,
    hasEmailMismatch,
    validation?.valid,
    confirmedResult,
    declinedResult,
    loadOrganizations,
  ]);

  const handleInlineSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (authSubmitting) return;
    setAuthError(null);
    if (!emailInput.trim() || !passwordInput) {
      setAuthError("Please enter your email address and password.");
      return;
    }
    try {
      setAuthSubmitting(true);
      await signInWithEmail(emailInput.trim(), passwordInput);
    } catch (err: any) {
      setAuthError(getAuthErrorMessage(err));
    } finally {
      setAuthSubmitting(false);
    }
  };

  const handleInlineGoogleSignIn = async () => {
    if (authSubmitting) return;
    setAuthError(null);
    try {
      setAuthSubmitting(true);
      await signInWithGoogle();
    } catch (err: any) {
      setAuthError(getAuthErrorMessage(err));
    } finally {
      setAuthSubmitting(false);
    }
  };

  const handleInlineRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    if (authSubmitting) return;
    setAuthError(null);

    if (!agreedConsent) {
      setAuthError("Please accept the Terms of Service and acknowledge the Privacy Policy.");
      return;
    }
    if (!fullNameInput.trim()) {
      setAuthError("Please enter your full name.");
      return;
    }
    if (!emailInput.trim() || !/^\S+@\S+\.\S+$/.test(emailInput.trim())) {
      setAuthError("Please enter a valid business email address.");
      return;
    }
    if (passwordInput.length < 8) {
      setAuthError("Password must be at least 8 characters long.");
      return;
    }

    try {
      setAuthSubmitting(true);
      const cred = await signUpWithEmail(emailInput.trim(), passwordInput, fullNameInput.trim());
      if (cred.user && !cred.user.emailVerified) {
        try {
          await sendUserEmailVerification(cred.user);
          setResendMessage(
            "Verification email sent. Please click the verification link in your inbox, then select Check Verification Status."
          );
          setResendCooldown(60);
        } catch {
          // User can retry from verification guidance panel
        }
      }
    } catch (err: any) {
      setAuthError(getAuthErrorMessage(err));
    } finally {
      setAuthSubmitting(false);
    }
  };

  const handleResendVerification = async () => {
    if (!user || resendCooldown > 0) return;
    try {
      setAuthError(null);
      setResendMessage(null);
      await sendUserEmailVerification(user);
      setResendMessage("A fresh verification email has been sent to your address.");
      setResendCooldown(60);
    } catch (err: any) {
      setAuthError(getAuthErrorMessage(err));
    }
  };

  const handleCheckVerified = async () => {
    if (checkingVerify) return;
    try {
      setCheckingVerify(true);
      setAuthError(null);
      const updated = await reloadUser();
      if (!updated?.emailVerified) {
        setAuthError(
          "Email address is still unverified. Click the link in your verification email and try again."
        );
      }
    } catch (err: any) {
      setAuthError(getAuthErrorMessage(err));
    } finally {
      setCheckingVerify(false);
    }
  };

  const handleSignOutSwitchAccount = async () => {
    setConfirmError(null);
    setConfirmErrorCode(null);
    setAuthError(null);
    await logout();
  };

  const handleConfirmReferral = async () => {
    if (!referralToken || !selectedOrgId || confirming) return;
    try {
      setConfirming(true);
      setConfirmError(null);
      setConfirmErrorCode(null);
      const res = await api.confirmCustomerReferral(referralToken, selectedOrgId);
      setConfirmedResult(res);
    } catch (err: unknown) {
      if (err instanceof ApiHttpError) {
        const body = (err.body || {}) as Record<string, any>;
        const code = body?.error?.code || body?.detail?.error?.code || null;
        setConfirmErrorCode(code);
        setConfirmError(err.message);
      } else {
        setConfirmError("Unable to confirm referral right now. Please try again.");
      }
    } finally {
      setConfirming(false);
    }
  };

  const handleDeclineReferral = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!referralToken || declining) return;
    try {
      setDeclining(true);
      setDeclineError(null);
      const res = await api.declineCustomerReferral(referralToken, declineReason);
      setDeclinedResult(res);
    } catch (err: unknown) {
      if (err instanceof ApiHttpError) {
        setDeclineError(err.message);
      } else {
        setDeclineError("Unable to record your decline decision right now.");
      }
    } finally {
      setDeclining(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F7FAFC] text-[#142238] flex flex-col">
      <header className="bg-white border-b border-[#E5EDF5] px-4 sm:px-6 py-4">
        <div className="max-w-4xl mx-auto flex items-center justify-between gap-4">
          <Link href="/" className="shrink-0">
            <BrandLogo size="sm" />
          </Link>
          <Link
            href="/partners"
            className="text-xs font-semibold text-sky-700 hover:text-sky-800 whitespace-nowrap"
          >
            Agency Partner Program
          </Link>
        </div>
      </header>

      <main className="flex-1 px-4 sm:px-6 py-8 sm:py-12">
        <div className="max-w-2xl mx-auto space-y-6">
          {validating ? (
            <div className="rounded-2xl bg-white border border-[#E5EDF5] p-10 flex items-center justify-center gap-3 text-sm text-slate-600 shadow-sm">
              <Loader2 className="w-5 h-5 animate-spin text-sky-700" aria-hidden="true" />
              <span>Verifying referral invitation...</span>
            </div>
          ) : validateError ? (
            <div
              role="alert"
              className="rounded-2xl bg-red-50 border border-red-200 p-6 flex items-start gap-3 text-sm text-red-900 shadow-sm"
            >
              <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
              <div className="space-y-3">
                <p className="font-semibold">{validateError}</p>
                <Link
                  href="/"
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-red-800 underline"
                >
                  Return to SiteSecura
                </Link>
              </div>
            </div>
          ) : confirmedResult ? (
            <section
              aria-label="Referral confirmation complete"
              className="rounded-2xl bg-white border border-emerald-200 p-6 sm:p-8 shadow-sm space-y-6"
            >
              <div className="flex items-start gap-3">
                <div className="w-11 h-11 rounded-xl bg-emerald-50 border border-emerald-200 flex items-center justify-center shrink-0">
                  <CheckCircle2 className="w-6 h-6 text-emerald-700" aria-hidden="true" />
                </div>
                <div className="space-y-1">
                  <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200">
                    Confirmation Recorded
                  </span>
                  <h1 className="text-2xl font-bold text-[#142238] tracking-tight">
                    Referral Confirmed
                  </h1>
                  <p className="text-sm text-slate-600 leading-relaxed">{confirmedResult.message}</p>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-4 text-xs">
                <div>
                  <p className="font-semibold text-slate-500">Reference</p>
                  <p className="mt-1 font-mono font-bold text-sky-800">
                    {confirmedResult.referral_reference}
                  </p>
                </div>
                <div>
                  <p className="font-semibold text-slate-500">Selected Organization</p>
                  <p className="mt-1 font-semibold text-[#142238]">
                    {confirmedResult.organization_name}
                  </p>
                </div>
                <div>
                  <p className="font-semibold text-slate-500">Confirmed</p>
                  <p className="mt-1 font-semibold text-[#142238]">
                    {formatDateTime(confirmedResult.confirmed_at)}
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <Link
                  href="/dashboard"
                  className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold transition-colors"
                >
                  <span>Go to Your Dashboard</span>
                  <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </Link>
              </div>
            </section>
          ) : declinedResult ? (
            <section
              aria-label="Referral declined confirmation"
              className="rounded-2xl bg-white border border-[#E5EDF5] p-6 sm:p-8 shadow-sm space-y-5"
            >
              <div className="flex items-start gap-3">
                <div className="w-11 h-11 rounded-xl bg-slate-100 border border-slate-200 flex items-center justify-center shrink-0">
                  <XCircle className="w-6 h-6 text-slate-700" aria-hidden="true" />
                </div>
                <div className="space-y-1">
                  <h1 className="text-2xl font-bold text-[#142238] tracking-tight">
                    Referral Declined
                  </h1>
                  <p className="text-sm text-slate-600 leading-relaxed">{declinedResult.message}</p>
                </div>
              </div>

              <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-4 text-xs text-slate-600 space-y-1">
                <p>
                  <strong className="text-[#142238]">Reference:</strong>{" "}
                  <span className="font-mono">{declinedResult.referral_reference}</span>
                </p>
                <p>
                  <strong className="text-[#142238]">Recorded:</strong>{" "}
                  {formatDateTime(declinedResult.declined_at)}
                </p>
              </div>

              <Link
                href="/"
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#F7FAFC] hover:bg-slate-100 text-[#142238] border border-[#E5EDF5] text-xs font-semibold"
              >
                <span>Return to SiteSecura</span>
              </Link>
            </section>
          ) : !validation?.valid ? (
            <section className="rounded-2xl bg-white border border-[#E5EDF5] p-6 sm:p-8 shadow-sm space-y-4">
              <div className="flex items-start gap-3">
                <div className="w-11 h-11 rounded-xl bg-amber-50 border border-amber-200 flex items-center justify-center shrink-0">
                  <AlertCircle className="w-6 h-6 text-amber-700" aria-hidden="true" />
                </div>
                <div className="space-y-1">
                  <h1 className="text-xl font-bold text-[#142238]">
                    Referral Confirmation Unavailable
                  </h1>
                  <p className="text-sm text-slate-600 leading-relaxed">{validation?.message}</p>
                </div>
              </div>
              {validation?.referral_reference && (
                <p className="text-xs text-slate-500">
                  Reference:{" "}
                  <span className="font-mono font-semibold text-[#142238]">
                    {validation.referral_reference}
                  </span>
                </p>
              )}
              <Link
                href="/dashboard"
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold"
              >
                <span>Open SiteSecura Dashboard</span>
              </Link>
            </section>
          ) : (
            <>
              {/* Referral Introduction Summary Card */}
              <section className="rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#EFF7FF] border border-sky-200 text-sky-800 text-xs font-semibold">
                    <Handshake className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Partner Introduction</span>
                  </span>
                  {validation.referral_reference && (
                    <span className="font-mono text-xs font-bold text-slate-600">
                      {validation.referral_reference}
                    </span>
                  )}
                </div>

                <div className="space-y-1">
                  <h1 className="text-2xl font-bold text-[#142238] tracking-tight">
                    Confirm Referral from {validation.partner_business_name}
                  </h1>
                  <p className="text-sm text-slate-600 leading-relaxed">
                    <strong>{validation.partner_business_name}</strong> introduced{" "}
                    <strong>{validation.customer_business_name}</strong> to SiteSecura. Confirming
                    verifies your authorization and submits your organization for attribution review.
                    Confirming does not bill your account or grant the partner workspace access.
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-4 text-xs">
                  <div className="flex items-center gap-2">
                    <Globe className="w-4 h-4 text-sky-700 shrink-0" aria-hidden="true" />
                    <div>
                      <span className="text-slate-500">Submitted Website:</span>{" "}
                      <span className="font-mono font-semibold text-[#142238]">
                        {validation.submitted_website_domain || "—"}
                      </span>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="w-4 h-4 text-sky-700 shrink-0" aria-hidden="true" />
                    <div>
                      <span className="text-slate-500">Invited Email:</span>{" "}
                      <span className="font-mono font-semibold text-[#142238]">
                        {validation.invited_email || "—"}
                      </span>
                    </div>
                  </div>
                </div>
              </section>

              {/* Authentication / Verification / Eligible Organization Confirmation */}
              {authLoading ? (
                <div className="rounded-2xl bg-white border border-[#E5EDF5] p-8 flex items-center justify-center gap-3 text-sm text-slate-600 shadow-sm">
                  <Loader2 className="w-5 h-5 animate-spin text-sky-700" aria-hidden="true" />
                  <span>Checking your session...</span>
                </div>
              ) : !isAuthenticated ? (
                <section className="rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-5">
                  <div className="space-y-1">
                    <h2 className="text-lg font-bold text-[#142238]">
                      Sign In or Create an Account to Confirm
                    </h2>
                    <p className="text-xs text-slate-600">
                      Sign in using{" "}
                      <strong className="font-mono text-[#142238]">
                        {validation.invited_email}
                      </strong>{" "}
                      to link an eligible organization you own or administer.
                    </p>
                  </div>

                  <div className="flex rounded-xl bg-[#F7FAFC] p-1 border border-[#E5EDF5]">
                    <button
                      type="button"
                      onClick={() => {
                        setAuthTab("signin");
                        setAuthError(null);
                      }}
                      className={`flex-1 flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-semibold transition-colors ${
                        authTab === "signin"
                          ? "bg-white text-[#142238] shadow-sm border border-[#E5EDF5]"
                          : "text-slate-600 hover:text-[#142238]"
                      }`}
                    >
                      <LogIn className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>Sign In</span>
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setAuthTab("register");
                        setAuthError(null);
                      }}
                      className={`flex-1 flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-semibold transition-colors ${
                        authTab === "register"
                          ? "bg-white text-[#142238] shadow-sm border border-[#E5EDF5]"
                          : "text-slate-600 hover:text-[#142238]"
                      }`}
                    >
                      <UserPlus className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>Create Account</span>
                    </button>
                  </div>

                  {authError && (
                    <div
                      role="alert"
                      className="rounded-xl bg-red-50 border border-red-200 p-3.5 flex items-start gap-2 text-xs text-red-900"
                    >
                      <AlertCircle className="w-4 h-4 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
                      <p>{authError}</p>
                    </div>
                  )}

                  {resendMessage && (
                    <div
                      role="status"
                      className="rounded-xl bg-sky-50 border border-sky-200 p-3.5 text-xs text-sky-900"
                    >
                      {resendMessage}
                    </div>
                  )}

                  {authTab === "signin" ? (
                    <form onSubmit={handleInlineSignIn} className="space-y-4">
                      <div className="space-y-1.5">
                        <label htmlFor="signin-email" className="block text-xs font-semibold text-[#142238]">
                          Business Email
                        </label>
                        <input
                          id="signin-email"
                          type="email"
                          required
                          value={emailInput}
                          onChange={(e) => setEmailInput(e.target.value)}
                          placeholder="name@company.com"
                          className="w-full px-3.5 py-2.5 rounded-xl border border-[#E5EDF5] text-sm text-[#142238] focus:outline-none focus:ring-2 focus:ring-sky-600"
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label htmlFor="signin-password" className="block text-xs font-semibold text-[#142238]">
                          Password
                        </label>
                        <PasswordInput
                          id="signin-password"
                          required
                          value={passwordInput}
                          onChange={(e) => setPasswordInput(e.target.value)}
                          placeholder="Enter your password"
                        />
                      </div>
                      <button
                        type="submit"
                        disabled={authSubmitting}
                        className="w-full py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-sm font-semibold disabled:opacity-60"
                      >
                        {authSubmitting ? "Signing In..." : "Sign In & Continue"}
                      </button>
                    </form>
                  ) : (
                    <form onSubmit={handleInlineRegister} className="space-y-4">
                      <div className="space-y-1.5">
                        <label htmlFor="reg-name" className="block text-xs font-semibold text-[#142238]">
                          Full Name
                        </label>
                        <input
                          id="reg-name"
                          type="text"
                          required
                          value={fullNameInput}
                          onChange={(e) => setFullNameInput(e.target.value)}
                          placeholder="Jordan Patel"
                          className="w-full px-3.5 py-2.5 rounded-xl border border-[#E5EDF5] text-sm text-[#142238] focus:outline-none focus:ring-2 focus:ring-sky-600"
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label htmlFor="reg-email" className="block text-xs font-semibold text-[#142238]">
                          Business Email
                        </label>
                        <input
                          id="reg-email"
                          type="email"
                          required
                          value={emailInput}
                          onChange={(e) => setEmailInput(e.target.value)}
                          placeholder="name@company.com"
                          className="w-full px-3.5 py-2.5 rounded-xl border border-[#E5EDF5] text-sm text-[#142238] focus:outline-none focus:ring-2 focus:ring-sky-600"
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label htmlFor="reg-password" className="block text-xs font-semibold text-[#142238]">
                          Password (minimum 8 characters)
                        </label>
                        <PasswordInput
                          id="reg-password"
                          required
                          value={passwordInput}
                          onChange={(e) => setPasswordInput(e.target.value)}
                          placeholder="Create a strong password"
                        />
                      </div>
                      <label className="flex items-start gap-2.5 text-xs text-slate-600 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={agreedConsent}
                          onChange={(e) => setAgreedConsent(e.target.checked)}
                          className="mt-0.5 h-4 w-4 rounded border-slate-300 text-sky-700 focus:ring-sky-600"
                        />
                        <span>
                          I accept SiteSecura&apos;s{" "}
                          <Link href="/terms" className="text-sky-700 underline">
                            Terms of Service
                          </Link>{" "}
                          and acknowledge the{" "}
                          <Link href="/privacy" className="text-sky-700 underline">
                            Privacy Policy
                          </Link>
                          .
                        </span>
                      </label>
                      <button
                        type="submit"
                        disabled={authSubmitting}
                        className="w-full py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-sm font-semibold disabled:opacity-60"
                      >
                        {authSubmitting ? "Creating Account..." : "Create Account & Continue"}
                      </button>
                    </form>
                  )}

                  <div className="relative py-1">
                    <div className="absolute inset-0 flex items-center">
                      <div className="w-full border-t border-[#E5EDF5]" />
                    </div>
                    <div className="relative flex justify-center text-[11px] uppercase tracking-wider">
                      <span className="bg-white px-2 text-slate-600">Or continue with</span>
                    </div>
                  </div>

                  <AuthSocialButton
                    provider="google"
                    label="Continue with Google"
                    loading={authSubmitting}
                    onClick={handleInlineGoogleSignIn}
                  />
                </section>
              ) : hasEmailMismatch ? (
                <section
                  role="alert"
                  className="rounded-2xl bg-amber-50 border border-amber-300 p-6 shadow-sm space-y-4"
                >
                  <div className="flex items-start gap-3">
                    <AlertCircle className="w-5 h-5 text-amber-800 shrink-0 mt-0.5" aria-hidden="true" />
                    <div className="space-y-1.5 text-sm text-amber-950">
                      <h2 className="font-bold">Account Email Mismatch</h2>
                      <p>
                        This referral was sent to a different business email address. Please sign in
                        using the email address that received the invitation.
                      </p>
                      <p className="text-xs text-amber-900">
                        Signed in as: <strong className="font-mono">{user?.email}</strong> · Invited
                        email: <strong className="font-mono">{validation.invited_email}</strong>
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={handleSignOutSwitchAccount}
                    className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-amber-900 hover:bg-amber-950 text-white text-xs font-semibold"
                  >
                    <LogOut className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Sign Out &amp; Switch Account</span>
                  </button>
                </section>
              ) : needsVerification ? (
                <section className="rounded-2xl bg-white border border-sky-200 p-6 shadow-sm space-y-4">
                  <div className="flex items-start gap-3">
                    <MailCheck className="w-6 h-6 text-sky-700 shrink-0 mt-0.5" aria-hidden="true" />
                    <div className="space-y-1">
                      <h2 className="text-lg font-bold text-[#142238]">
                        Verify Your Email Address to Continue
                      </h2>
                      <p className="text-sm text-slate-600 leading-relaxed">
                        You are signed in as{" "}
                        <strong className="font-mono text-[#142238]">{user?.email}</strong>, but your
                        email address must be verified before confirming referral attribution.
                      </p>
                    </div>
                  </div>

                  {authError && (
                    <div
                      role="alert"
                      className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-900"
                    >
                      {authError}
                    </div>
                  )}
                  {resendMessage && (
                    <div
                      role="status"
                      className="rounded-xl bg-sky-50 border border-sky-200 p-3 text-xs text-sky-900"
                    >
                      {resendMessage}
                    </div>
                  )}

                  <div className="flex flex-wrap items-center gap-3">
                    <button
                      type="button"
                      disabled={checkingVerify}
                      onClick={handleCheckVerified}
                      className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold disabled:opacity-60"
                    >
                      {checkingVerify ? (
                        <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                      ) : (
                        <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                      )}
                      <span>Check Verification Status</span>
                    </button>

                    <button
                      type="button"
                      disabled={resendCooldown > 0}
                      onClick={handleResendVerification}
                      className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#F7FAFC] hover:bg-slate-100 text-[#142238] border border-[#E5EDF5] text-xs font-semibold disabled:opacity-60"
                    >
                      <span>
                        {resendCooldown > 0
                          ? `Resend Verification (${resendCooldown}s)`
                          : "Resend Verification Email"}
                      </span>
                    </button>
                  </div>
                </section>
              ) : (
                <section className="rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-5">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E5EDF5] pb-3">
                    <div>
                      <h2 className="text-lg font-bold text-[#142238]">
                        Select Organization to Confirm Referral
                      </h2>
                      <p className="text-xs text-slate-600">
                        Signed in with verified email{" "}
                        <strong className="font-mono text-[#142238]">{user?.email}</strong>. Choose
                        an eligible organization you own or administer.
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={handleSignOutSwitchAccount}
                      className="text-xs font-semibold text-slate-500 hover:text-[#142238]"
                    >
                      Switch account
                    </button>
                  </div>

                  {confirmError && (
                    <div
                      role="alert"
                      className="rounded-xl bg-red-50 border border-red-200 p-4 flex items-start gap-2 text-xs text-red-900"
                    >
                      <AlertCircle className="w-4 h-4 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
                      <p>{confirmError}</p>
                    </div>
                  )}

                  {orgsLoading ? (
                    <div className="py-6 flex items-center justify-center gap-2 text-sm text-slate-600">
                      <Loader2 className="w-4 h-4 animate-spin text-sky-700" aria-hidden="true" />
                      <span>Checking organization eligibility...</span>
                    </div>
                  ) : orgsError ? (
                    <div className="rounded-xl bg-red-50 border border-red-200 p-4 text-xs text-red-900">
                      {orgsError}
                    </div>
                  ) : organizations.length === 0 ? (
                    <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 text-xs text-amber-900">
                      You do not currently own or administer any SiteSecura organization on this
                      account.
                    </div>
                  ) : (
                    <div className="space-y-3" role="radiogroup" aria-label="Eligible organizations">
                      {organizations.map((org) => {
                        const isSelected = selectedOrgId === org.organization_id;
                        return (
                          <label
                            key={org.organization_id}
                            className={`block rounded-xl border p-4 transition-colors ${
                              !org.eligible
                                ? "bg-slate-50 border-slate-300 cursor-not-allowed"
                                : isSelected
                                ? "bg-[#EFF7FF] border-sky-500 cursor-pointer"
                                : "bg-white border-[#E5EDF5] hover:bg-slate-50 cursor-pointer"
                            }`}
                          >
                            <div className="flex items-start gap-3">
                              <input
                                type="radio"
                                name="selected_organization"
                                value={org.organization_id}
                                disabled={!org.eligible}
                                checked={isSelected}
                                onChange={() => setSelectedOrgId(org.organization_id)}
                                className="mt-1 h-4 w-4 text-sky-700 focus:ring-sky-600"
                              />
                              <div className="flex-1 min-w-0 space-y-1.5">
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <div className="flex items-center gap-2">
                                    <Building2
                                      className="w-4 h-4 text-sky-700 shrink-0"
                                      aria-hidden="true"
                                    />
                                    <span className="text-sm font-bold text-[#142238]">
                                      {org.organization_name}
                                    </span>
                                  </div>
                                  <span
                                    className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold border ${
                                      org.eligible
                                        ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                                        : "bg-slate-100 text-slate-700 border-slate-300"
                                    }`}
                                  >
                                    {org.eligible ? "Eligible" : "Ineligible"}
                                  </span>
                                </div>

                                <p className="text-xs text-slate-600">
                                  Role: <strong className="capitalize">{org.member_role}</strong> ·
                                  Plan: <strong className="uppercase">{org.current_plan}</strong>
                                  {org.website_domains.length > 0 && (
                                    <> · Sites: {org.website_domains.join(", ")}</>
                                  )}
                                </p>

                                {org.domain_match_status === "matched_website_in_org" ? (
                                  <p className="text-[11px] text-emerald-700 font-medium">
                                    Domain matches submitted website ({validation.submitted_website_domain}).
                                  </p>
                                ) : org.eligible ? (
                                  <p className="text-[11px] text-slate-600">
                                    Domain notice: Admin review will verify website association for{" "}
                                    {validation.submitted_website_domain}.
                                  </p>
                                ) : null}

                                {!org.eligible && org.ineligible_reason && (
                                  <p className="text-xs font-semibold text-red-700">
                                    {org.ineligible_reason}
                                  </p>
                                )}
                              </div>
                            </div>
                          </label>
                        );
                      })}
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
                    <button
                      type="button"
                      disabled={!selectedOrgId || confirming || orgsLoading}
                      onClick={handleConfirmReferral}
                      className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 disabled:opacity-50 text-white text-sm font-semibold transition-colors"
                    >
                      {confirming ? (
                        <>
                          <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                          <span>Confirming Referral...</span>
                        </>
                      ) : (
                        <>
                          <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                          <span>Confirm Referral</span>
                        </>
                      )}
                    </button>
                  </div>
                </section>
              )}

              {/* Decline Introduction Section (Always accessible with valid token) */}
              <section className="rounded-2xl bg-white border border-[#E5EDF5] p-5 shadow-sm space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-sm font-bold text-[#142238]">
                      Don&apos;t recognize or want this introduction?
                    </h2>
                    <p className="text-xs text-slate-600">
                      Declining closes the referral immediately and will never affect your SiteSecura
                      account.
                    </p>
                  </div>
                  {!declineExpanded && (
                    <button
                      type="button"
                      onClick={() => setDeclineExpanded(true)}
                      className="px-3.5 py-2 rounded-xl border border-rose-200 bg-rose-50 hover:bg-rose-100 text-rose-800 text-xs font-semibold transition-colors"
                    >
                      Decline Introduction
                    </button>
                  )}
                </div>

                {declineExpanded && (
                  <form onSubmit={handleDeclineReferral} className="space-y-3 pt-2 border-t border-[#E5EDF5]">
                    {declineError && (
                      <div
                        role="alert"
                        className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-900"
                      >
                        {declineError}
                      </div>
                    )}
                    <div className="space-y-1.5">
                      <label htmlFor="decline_reason" className="block text-xs font-semibold text-[#142238]">
                        Optional Reason
                      </label>
                      <input
                        id="decline_reason"
                        type="text"
                        maxLength={300}
                        value={declineReason}
                        onChange={(e) => setDeclineReason(e.target.value)}
                        placeholder="Optional note (e.g., Not working with this agency)"
                        className="w-full px-3.5 py-2 rounded-xl border border-[#E5EDF5] text-sm text-[#142238] focus:outline-none focus:ring-2 focus:ring-rose-500"
                      />
                    </div>
                    <div className="flex items-center gap-2.5">
                      <button
                        type="submit"
                        disabled={declining}
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-rose-700 hover:bg-rose-800 text-white text-xs font-semibold disabled:opacity-60"
                      >
                        {declining && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
                        <span>Confirm Decline</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setDeclineExpanded(false)}
                        className="px-3.5 py-2 rounded-xl border border-[#E5EDF5] text-xs font-semibold text-slate-600"
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                )}
              </section>
            </>
          )}
        </div>
      </main>
    </div>
  );
}

export default function PartnerConfirmReferralPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#F7FAFC] flex items-center justify-center">
          <Loader2 className="w-6 h-6 animate-spin text-sky-700" />
        </div>
      }
    >
      <PartnerConfirmReferralContent />
    </Suspense>
  );
}
