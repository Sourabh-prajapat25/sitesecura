"use client";

import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Handshake,
  Loader2,
  LogIn,
  LogOut,
  MailCheck,
  RefreshCw,
  ShieldCheck,
  UserPlus,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { useAuth } from "@/components/auth/AuthProvider";
import { PasswordInput } from "@/components/auth/PasswordInput";
import { AuthSocialButton } from "@/components/auth/AuthSocialButton";
import { ApiHttpError, api } from "@/lib/api";
import {
  getAuthErrorMessage,
  sendUserEmailVerification,
  signInWithEmail,
  signInWithGoogle,
  signUpWithEmail,
} from "@/lib/auth";
import type {
  PartnerInvitationAcceptResponse,
  PartnerInvitationValidateResponse,
} from "@/types";

function extractFragmentToken(): string {
  if (typeof window === "undefined") return "";
  const rawHash = window.location.hash || "";
  if (!rawHash) return "";
  const cleanedHash = rawHash.startsWith("#") ? rawHash.slice(1) : rawHash;
  const params = new URLSearchParams(cleanedHash);
  const fragmentToken = (params.get("token") || "").trim();
  if (fragmentToken) {
    return fragmentToken;
  }
  return "";
}

function PartnerAcceptInvitationContent() {
  const router = useRouter();
  const {
    user,
    isAuthenticated,
    isEmailVerified,
    loading: authLoading,
    reloadUser,
    logout,
  } = useAuth();

  // Keep invitation token strictly in component memory; never persist to localStorage/sessionStorage.
  const [inviteToken, setInviteToken] = useState<string>("");
  const [tokenInitialized, setTokenInitialized] = useState<boolean>(false);

  const [validating, setValidating] = useState<boolean>(true);
  const [validation, setValidation] = useState<PartnerInvitationValidateResponse | null>(null);
  const [validateError, setValidateError] = useState<string | null>(null);

  const [authTab, setAuthTab] = useState<"signin" | "register">("signin");
  const [emailInput, setEmailInput] = useState<string>("");
  const [fullNameInput, setFullNameInput] = useState<string>("");
  const [passwordInput, setPasswordInput] = useState<string>("");
  const [agreedConsent, setAgreedConsent] = useState<boolean>(false);
  const [authSubmitting, setAuthSubmitting] = useState<boolean>(false);
  const [authError, setAuthError] = useState<string | null>(null);

  const [accepting, setAccepting] = useState<boolean>(false);
  const [acceptError, setAcceptError] = useState<string | null>(null);
  const [acceptErrorCode, setAcceptErrorCode] = useState<string | null>(null);
  const [accepted, setAccepted] = useState<PartnerInvitationAcceptResponse | null>(null);

  const [resendCooldown, setResendCooldown] = useState<number>(0);
  const [resendMessage, setResendMessage] = useState<string | null>(null);
  const [checkingVerify, setCheckingVerify] = useState<boolean>(false);

  const autoAttemptedUidRef = useRef<string | null>(null);

  // Extract fragment token cleanly and scrub from browser URL history immediately
  useEffect(() => {
    const token = extractFragmentToken();
    if (token) {
      setInviteToken(token);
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

  // Validate invitation token via public rate-limited backend check
  useEffect(() => {
    if (!tokenInitialized) return;
    if (!inviteToken) {
      setValidating(false);
      return;
    }

    let cancelled = false;
    const runValidation = async () => {
      try {
        setValidating(true);
        setValidateError(null);
        const res = await api.validatePartnerInvitation(inviteToken);
        if (!cancelled) {
          setValidation(res);
          if (res.invited_email) {
            setEmailInput(res.invited_email);
          }
        }
      } catch (err: any) {
        if (!cancelled) {
          setValidateError(err?.message || "Unable to verify partner invitation right now.");
        }
      } finally {
        if (!cancelled) {
          setValidating(false);
        }
      }
    };

    runValidation();
    return () => {
      cancelled = true;
    };
  }, [tokenInitialized, inviteToken]);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = setInterval(() => {
      setResendCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [resendCooldown]);

  const handleAcceptInvitation = useCallback(async () => {
    if (!inviteToken || accepting || accepted) return;
    try {
      setAccepting(true);
      setAcceptError(null);
      setAcceptErrorCode(null);
      const res = await api.acceptPartnerInvitation(inviteToken);
      setAccepted(res);
      setInviteToken("");
      setTimeout(() => {
        router.push("/partner/dashboard");
      }, 900);
    } catch (err: unknown) {
      if (err instanceof ApiHttpError) {
        const errBody = (err.body || {}) as Record<string, any>;
        const code = errBody?.error?.code || errBody?.detail?.error?.code || null;
        setAcceptErrorCode(code);
        setAcceptError(err.message || "Unable to accept partner invitation.");
      } else {
        setAcceptError(
          err instanceof Error ? err.message : "Unable to accept partner invitation."
        );
      }
    } finally {
      setAccepting(false);
    }
  }, [inviteToken, accepting, accepted, router]);

  // Auto-submit backend acceptance once authenticated with matching verified email & valid token
  useEffect(() => {
    if (
      authLoading ||
      validating ||
      !tokenInitialized ||
      !inviteToken ||
      !validation?.valid ||
      !isAuthenticated ||
      !user ||
      accepted ||
      accepting
    ) {
      return;
    }

    const signedInEmail = (user.email || "").trim().toLowerCase();
    const invitedEmail = (validation.invited_email || "").trim().toLowerCase();

    if (!isEmailVerified) {
      return;
    }

    if (invitedEmail && signedInEmail && signedInEmail !== invitedEmail) {
      return;
    }

    if (autoAttemptedUidRef.current === user.uid) {
      return;
    }
    autoAttemptedUidRef.current = user.uid;
    handleAcceptInvitation();
  }, [
    authLoading,
    validating,
    tokenInitialized,
    inviteToken,
    validation,
    isAuthenticated,
    isEmailVerified,
    user,
    accepted,
    accepting,
    handleAcceptInvitation,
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
      autoAttemptedUidRef.current = null;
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
      autoAttemptedUidRef.current = null;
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
      autoAttemptedUidRef.current = null;
      const cred = await signUpWithEmail(emailInput.trim(), passwordInput, fullNameInput.trim());
      if (cred.user && !cred.user.emailVerified) {
        try {
          await sendUserEmailVerification(cred.user);
          setResendMessage(
            "Verification email sent. Please click the verification link in your inbox, then select Check Verification & Activate."
          );
          setResendCooldown(60);
        } catch {
          // Allow user to retry resend from verification panel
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
      if (updated?.emailVerified) {
        autoAttemptedUidRef.current = null;
        await handleAcceptInvitation();
      } else {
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
    autoAttemptedUidRef.current = null;
    setAcceptError(null);
    setAcceptErrorCode(null);
    setAuthError(null);
    await logout();
  };

  const signedInEmailLower = (user?.email || "").trim().toLowerCase();
  const invitedEmailLower = (validation?.invited_email || "").trim().toLowerCase();
  const hasEmailMismatch =
    Boolean(isAuthenticated && invitedEmailLower && signedInEmailLower && signedInEmailLower !== invitedEmailLower) ||
    acceptErrorCode === "INVITATION_EMAIL_MISMATCH";
  const needsVerification =
    Boolean(isAuthenticated && !isEmailVerified && !hasEmailMismatch) ||
    acceptErrorCode === "EMAIL_VERIFICATION_REQUIRED";

  return (
    <div className="min-h-screen bg-[#F7FAFC] text-[#142238] flex flex-col">
      <header className="bg-white border-b border-[#E5EDF5] px-4 sm:px-6 py-4">
        <div className="max-w-5xl mx-auto flex items-center justify-between gap-4">
          <Link href="/partners" className="shrink-0">
            <BrandLogo size="sm" />
          </Link>
          <Link
            href="/partners"
            className="text-xs sm:text-sm font-semibold text-sky-700 hover:text-sky-900 transition-colors"
          >
            Agency Partner Program
          </Link>
        </div>
      </header>

      <main className="flex-1 flex items-center justify-center p-4 sm:p-6">
        <div className="w-full max-w-xl bg-white rounded-2xl border border-[#E5EDF5] shadow-sm p-6 sm:p-8 space-y-6">
          <div className="flex items-start gap-3.5">
            <div className="w-11 h-11 rounded-xl bg-[#EFF7FF] border border-sky-200 flex items-center justify-center text-sky-700 shrink-0">
              <Handshake className="w-6 h-6" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-xl sm:text-2xl font-bold text-[#142238] tracking-tight">
                Partner Account Activation
              </h1>
              <p className="text-xs sm:text-sm text-slate-600 mt-0.5">
                Accept your SiteSecura Agency Partner invitation
              </p>
            </div>
          </div>

          {!tokenInitialized || validating || authLoading ? (
            <div className="py-8 flex flex-col items-center justify-center gap-3 text-center">
              <Loader2 className="w-6 h-6 animate-spin text-sky-700" aria-hidden="true" />
              <p className="text-sm text-slate-600 font-medium">
                Verifying your partner invitation...
              </p>
            </div>
          ) : accepted ? (
            <div className="space-y-5">
              <div
                role="status"
                aria-live="polite"
                className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 flex items-start gap-3 text-sm text-emerald-900"
              >
                <CheckCircle2 className="w-5 h-5 text-emerald-700 shrink-0 mt-0.5" aria-hidden="true" />
                <div className="space-y-1">
                  <p className="font-bold">Partner Account Activated</p>
                  <p className="text-xs sm:text-sm text-emerald-800">
                    Your workspace for <strong>{accepted.business_name}</strong> is active (
                    <span className="font-mono font-bold">{accepted.partner_reference}</span>).
                  </p>
                </div>
              </div>

              <Link
                href="/partner/dashboard"
                className="w-full inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-sm font-semibold transition-colors"
              >
                <span>Open Partner Dashboard</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
            </div>
          ) : !inviteToken ? (
            <div className="space-y-4">
              <div
                role="alert"
                className="rounded-xl bg-red-50 border border-red-200 p-4 flex items-start gap-3 text-sm text-red-900"
              >
                <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
                <div className="space-y-1">
                  <p className="font-bold">Invitation Link Incomplete</p>
                  <p className="text-xs sm:text-sm text-red-800">
                    This page requires a valid partner invitation link from your approval email.
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap gap-3">
                <Link
                  href="/partners"
                  className="inline-flex items-center justify-center px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold"
                >
                  Back to Partner Program
                </Link>
                <Link
                  href="/login"
                  className="inline-flex items-center justify-center px-4 py-2.5 rounded-xl bg-white hover:bg-slate-50 text-[#142238] border border-[#E5EDF5] text-xs font-semibold"
                >
                  Sign In
                </Link>
              </div>
            </div>
          ) : validateError || !validation || !validation.valid ? (
            <div className="space-y-4">
              <div
                role="alert"
                className="rounded-xl bg-red-50 border border-red-200 p-4 flex items-start gap-3 text-sm text-red-900"
              >
                <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
                <div className="space-y-1">
                  <p className="font-bold">Invitation Unavailable</p>
                  <p className="text-xs sm:text-sm text-red-800">
                    {validateError ||
                      validation?.message ||
                      "This partner invitation link is invalid, expired, or revoked."}
                  </p>
                </div>
              </div>
              <div className="flex flex-wrap gap-3">
                <Link
                  href="/partners"
                  className="inline-flex items-center justify-center px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold"
                >
                  Explore Partner Program
                </Link>
                <Link
                  href="/contact"
                  className="inline-flex items-center justify-center px-4 py-2.5 rounded-xl bg-white hover:bg-slate-50 text-[#142238] border border-[#E5EDF5] text-xs font-semibold"
                >
                  Contact Support
                </Link>
              </div>
            </div>
          ) : (
            <div className="space-y-5">
              {/* Invitation Summary Context */}
              <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-4 grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div>
                  <span className="text-slate-600">Business Name</span>
                  <p className="font-bold text-[#142238] mt-0.5">{validation.business_name}</p>
                </div>
                <div>
                  <span className="text-slate-600">Invited Business Email</span>
                  <p className="font-semibold text-[#142238] mt-0.5 break-all">
                    {validation.invited_email}
                  </p>
                </div>
                {validation.application_reference && (
                  <div>
                    <span className="text-slate-600">Application Reference</span>
                    <p className="font-mono font-bold text-sky-800 mt-0.5">
                      {validation.application_reference}
                    </p>
                  </div>
                )}
              </div>

              {!isAuthenticated ? (
                <div className="space-y-4">
                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                    Sign in to an existing SiteSecura account or create a verified account using{" "}
                    <strong className="text-[#142238]">{validation.invited_email}</strong> to activate
                    your Partner Workspace.
                  </p>

                  {/* Auth Mode Tabs */}
                  <div className="grid grid-cols-2 gap-2 p-1 rounded-xl bg-[#F7FAFC] border border-[#E5EDF5]">
                    <button
                      type="button"
                      onClick={() => {
                        setAuthTab("signin");
                        setAuthError(null);
                      }}
                      className={`inline-flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-semibold transition-colors ${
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
                      className={`inline-flex items-center justify-center gap-1.5 py-2 rounded-lg text-xs font-semibold transition-colors ${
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
                      className="rounded-xl bg-red-50 border border-red-200 p-3.5 text-xs text-red-900 flex items-start gap-2"
                    >
                      <AlertCircle className="w-4 h-4 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
                      <span>{authError}</span>
                    </div>
                  )}

                  {authTab === "signin" ? (
                    <form onSubmit={handleInlineSignIn} className="space-y-3.5">
                      <div>
                        <label
                          htmlFor="partner-signin-email"
                          className="block text-xs font-semibold text-[#142238] mb-1"
                        >
                          Email Address
                        </label>
                        <input
                          id="partner-signin-email"
                          type="email"
                          required
                          value={emailInput}
                          onChange={(e) => setEmailInput(e.target.value)}
                          className="w-full rounded-xl border border-[#E5EDF5] bg-white px-3.5 py-2.5 text-sm text-[#142238] focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-600"
                        />
                      </div>

                      <div>
                        <PasswordInput
                          id="partner-signin-password"
                          label="Password"
                          value={passwordInput}
                          onChange={(e) => setPasswordInput(e.target.value)}
                          required
                        />
                      </div>

                      <button
                        type="submit"
                        disabled={authSubmitting}
                        className="w-full inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-sky-700 hover:bg-sky-800 disabled:opacity-60 text-white text-sm font-semibold transition-colors"
                      >
                        {authSubmitting && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
                        <span>Sign In &amp; Activate Partner</span>
                      </button>

                      <div className="pt-1">
                        <AuthSocialButton
                          label="Continue with Google"
                          onClick={handleInlineGoogleSignIn}
                          loading={authSubmitting}
                          disabled={authSubmitting}
                        />
                      </div>
                    </form>
                  ) : (
                    <form onSubmit={handleInlineRegister} className="space-y-3.5">
                      <div>
                        <label
                          htmlFor="partner-register-name"
                          className="block text-xs font-semibold text-[#142238] mb-1"
                        >
                          Full Name
                        </label>
                        <input
                          id="partner-register-name"
                          type="text"
                          required
                          value={fullNameInput}
                          onChange={(e) => setFullNameInput(e.target.value)}
                          placeholder="Your full name"
                          className="w-full rounded-xl border border-[#E5EDF5] bg-white px-3.5 py-2.5 text-sm text-[#142238] focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-600"
                        />
                      </div>

                      <div>
                        <label
                          htmlFor="partner-register-email"
                          className="block text-xs font-semibold text-[#142238] mb-1"
                        >
                          Invited Business Email
                        </label>
                        <input
                          id="partner-register-email"
                          type="email"
                          required
                          value={emailInput}
                          onChange={(e) => setEmailInput(e.target.value)}
                          className="w-full rounded-xl border border-[#E5EDF5] bg-white px-3.5 py-2.5 text-sm text-[#142238] focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-600"
                        />
                      </div>

                      <div>
                        <PasswordInput
                          id="partner-register-password"
                          label="Password (minimum 8 characters)"
                          value={passwordInput}
                          onChange={(e) => setPasswordInput(e.target.value)}
                          required
                        />
                      </div>

                      <label className="flex items-start gap-2.5 text-xs text-slate-600 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={agreedConsent}
                          onChange={(e) => setAgreedConsent(e.target.checked)}
                          className="mt-0.5 rounded border-slate-300 text-sky-700 focus:ring-sky-600"
                        />
                        <span>
                          I accept the{" "}
                          <Link href="/partners/terms" className="text-sky-700 underline font-semibold">
                            Agency Partner Program Terms
                          </Link>
                          ,{" "}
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
                        className="w-full inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-sky-700 hover:bg-sky-800 disabled:opacity-60 text-white text-sm font-semibold transition-colors"
                      >
                        {authSubmitting && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
                        <span>Create Account &amp; Send Verification Email</span>
                      </button>
                    </form>
                  )}
                </div>
              ) : hasEmailMismatch ? (
                <div className="space-y-4">
                  <div
                    role="alert"
                    className="rounded-xl bg-amber-50 border border-amber-200 p-4 flex items-start gap-3 text-sm text-amber-950"
                  >
                    <AlertCircle className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
                    <div className="space-y-1">
                      <p className="font-bold">Different Account Signed In</p>
                      <p className="text-xs sm:text-sm text-amber-900">
                        This invitation was sent to a different email address. Please sign in using
                        the invited business email.
                      </p>
                    </div>
                  </div>

                  {user?.email && (
                    <p className="text-xs text-slate-600">
                      Currently signed in as <strong className="text-[#142238]">{user.email}</strong>
                    </p>
                  )}

                  <div className="flex flex-col sm:flex-row gap-2.5">
                    <button
                      type="button"
                      onClick={handleSignOutSwitchAccount}
                      className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold transition-colors"
                    >
                      <LogOut className="w-4 h-4" aria-hidden="true" />
                      <span>Sign Out</span>
                    </button>
                    <Link
                      href="/login"
                      className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-white hover:bg-slate-50 text-[#142238] border border-[#E5EDF5] text-xs font-semibold transition-colors"
                    >
                      <span>Return to Login</span>
                    </Link>
                  </div>
                </div>
              ) : needsVerification ? (
                <div className="space-y-4">
                  <div
                    role="alert"
                    className="rounded-xl bg-amber-50 border border-amber-200 p-4 flex items-start gap-3 text-sm text-amber-950"
                  >
                    <MailCheck className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
                    <div className="space-y-1">
                      <p className="font-bold">Email Verification Required</p>
                      <p className="text-xs sm:text-sm text-amber-900">
                        Please verify your email address before accepting your partner invitation.
                      </p>
                    </div>
                  </div>

                  {resendMessage && (
                    <div
                      role="status"
                      className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-900"
                    >
                      {resendMessage}
                    </div>
                  )}
                  {authError && (
                    <div
                      role="alert"
                      className="rounded-xl bg-red-50 border border-red-200 p-3 text-xs text-red-900"
                    >
                      {authError}
                    </div>
                  )}

                  <div className="flex flex-col sm:flex-row gap-2.5">
                    <button
                      type="button"
                      onClick={handleCheckVerified}
                      disabled={checkingVerify || accepting}
                      className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 disabled:opacity-60 text-white text-xs font-semibold transition-colors"
                    >
                      <RefreshCw
                        className={`w-4 h-4 ${checkingVerify || accepting ? "animate-spin" : ""}`}
                        aria-hidden="true"
                      />
                      <span>
                        {checkingVerify || accepting
                          ? "Verifying..."
                          : "Check Verification & Activate"}
                      </span>
                    </button>

                    <button
                      type="button"
                      onClick={handleResendVerification}
                      disabled={resendCooldown > 0}
                      className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-white hover:bg-slate-50 disabled:opacity-60 text-[#142238] border border-[#E5EDF5] text-xs font-semibold transition-colors"
                    >
                      <span>
                        {resendCooldown > 0
                          ? `Resend in ${resendCooldown}s`
                          : "Resend Verification Email"}
                      </span>
                    </button>
                  </div>
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="rounded-xl bg-[#EFF7FF] border border-sky-200 p-4 flex items-start gap-3 text-xs sm:text-sm text-[#142238]">
                    <ShieldCheck className="w-5 h-5 text-sky-700 shrink-0 mt-0.5" aria-hidden="true" />
                    <div>
                      <p className="font-semibold">
                        Signed in as {user?.email || validation.invited_email}
                      </p>
                      <p className="text-xs text-slate-600 mt-0.5">
                        Your account is verified. Confirm below to activate your Partner Workspace.
                      </p>
                    </div>
                  </div>

                  {acceptError && (
                    <div
                      role="alert"
                      className="rounded-xl bg-red-50 border border-red-200 p-3.5 text-xs text-red-900 flex items-start gap-2"
                    >
                      <AlertCircle className="w-4 h-4 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
                      <span>{acceptError}</span>
                    </div>
                  )}

                  <button
                    type="button"
                    disabled={accepting}
                    onClick={handleAcceptInvitation}
                    className="w-full inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl bg-sky-700 hover:bg-sky-800 disabled:opacity-60 text-white text-sm font-semibold transition-colors"
                  >
                    {accepting && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
                    <span>
                      {accepting ? "Activating Partner Account..." : "Activate Partner Account"}
                    </span>
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}

export default function PartnerAcceptInvitationPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#F7FAFC] flex items-center justify-center p-6">
          <Loader2 className="w-6 h-6 animate-spin text-sky-700" aria-hidden="true" />
        </div>
      }
    >
      <PartnerAcceptInvitationContent />
    </Suspense>
  );
}
