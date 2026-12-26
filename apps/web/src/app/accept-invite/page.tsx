"use client";

import React, { Suspense, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ShieldCheck, CheckCircle2, AlertCircle, Loader2, ArrowRight, LogIn } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/auth/AuthProvider";
import { TeamInvitationAcceptResponse } from "@/types";

function AcceptInviteContent() {
  const searchParams = useSearchParams();
  const token = (searchParams.get("token") || "").trim();
  const { isAuthenticated, loading: authLoading, user, refreshProfile } = useAuth();

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [accepted, setAccepted] = useState<TeamInvitationAcceptResponse | null>(null);
  const acceptInFlightRef = useRef(false);

  const handleAccept = useCallback(async () => {
    if (!token) {
      setError("Invitation token is missing from the link.");
      return;
    }
    if (acceptInFlightRef.current) return;
    acceptInFlightRef.current = true;
    setSubmitting(true);
    setError(null);
    try {
      const res = await api.acceptTeamInvitation(token);
      await refreshProfile();
      setAccepted(res);
    } catch (err: unknown) {
      setError(err instanceof Error && err.message ? err.message : "Unable to accept team invitation.");
    } finally {
      acceptInFlightRef.current = false;
      setSubmitting(false);
    }
  }, [token, refreshProfile]);

  useEffect(() => {
    if (!authLoading && isAuthenticated && token && !accepted && !submitting && !error) {
      void handleAccept();
    }
  }, [authLoading, isAuthenticated, token, accepted, submitting, error, handleAccept]);

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-[#0B1220] flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-white dark:bg-[#111C2E] rounded-2xl border border-slate-200 dark:border-slate-800 shadow-lg p-7 space-y-5">
        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-xl bg-sky-50 dark:bg-sky-950/50 border border-sky-200 dark:border-sky-800 flex items-center justify-center text-sky-600 dark:text-sky-400">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-slate-900 dark:text-white">Workspace Invitation</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">SiteSecura Team Collaboration</p>
          </div>
        </div>

        {!token ? (
          <div className="p-4 rounded-xl bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-800 text-xs text-red-700 dark:text-red-300 flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>This invitation link is incomplete or missing a valid invitation token.</span>
          </div>
        ) : authLoading ? (
          <div className="py-6 flex items-center justify-center gap-2 text-xs text-slate-500 dark:text-slate-400">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Checking your authentication session...</span>
          </div>
        ) : !isAuthenticated ? (
          <div className="space-y-4">
            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              Sign in with the email address that received this invitation to join the SiteSecura workspace.
            </p>
            <div className="flex flex-col sm:flex-row gap-2.5">
              <Link
                href={`/login?redirect=${encodeURIComponent(`/accept-invite?token=${token}`)}`}
                className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-xs font-semibold transition-colors"
              >
                <LogIn className="w-4 h-4" />
                <span>Sign In to Accept</span>
              </Link>
              <Link
                href={`/register?redirect=${encodeURIComponent(`/accept-invite?token=${token}`)}`}
                className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 text-xs font-semibold transition-colors"
              >
                <span>Create Account</span>
              </Link>
            </div>
          </div>
        ) : accepted ? (
          <div className="space-y-4">
            <div className="p-4 rounded-xl bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800 text-xs text-emerald-800 dark:text-emerald-200 flex items-start gap-2.5">
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
              <div>
                <p className="font-bold">Invitation Accepted</p>
                <p className="mt-1">
                  You joined <strong>{accepted.organization_name}</strong> as{" "}
                  <span className="uppercase font-semibold">{accepted.role}</span>.
                </p>
              </div>
            </div>
            <Link
              href="/dashboard/team"
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-xs font-semibold transition-colors"
            >
              <span>Open Workspace Dashboard</span>
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        ) : (
          <div className="space-y-4">
            {user?.email && (
              <p className="text-xs text-slate-600 dark:text-slate-300">
                Signed in as <strong>{user.email}</strong>
              </p>
            )}
            {error && (
              <div className="p-4 rounded-xl bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-800 text-xs text-red-700 dark:text-red-300 flex items-start gap-2.5">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}
            <button
              type="button"
              disabled={submitting}
              onClick={handleAccept}
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-xs font-semibold disabled:opacity-50 cursor-pointer"
            >
              {submitting ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Activating Membership...</span>
                </>
              ) : (
                <span>Accept Workspace Invitation</span>
              )}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

export default function AcceptInvitePage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-slate-50 dark:bg-[#0B1220] flex items-center justify-center p-4 text-xs text-slate-500">
          Loading invitation...
        </div>
      }
    >
      <AcceptInviteContent />
    </Suspense>
  );
}
