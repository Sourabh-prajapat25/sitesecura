"use client";

import React from "react";
import Link from "next/link";

import { buildAuthFlowUrl } from "@/lib/currency";

export interface AuthPageFooterProps {
  mode: "login" | "register" | "forgot-password" | "verify";
  redirect?: string | null;
  currency?: string | null;
  plan?: string | null;
  interval?: string | null;
}

export function AuthPageFooter({ mode, redirect, currency, plan, interval }: AuthPageFooterProps) {
  const shared = { redirect, currency, plan, interval };
  const registerHref = buildAuthFlowUrl("/register", shared);
  const loginHref = buildAuthFlowUrl("/login", shared);

  return (
    <div className="mt-6 pt-6 border-t border-slate-100 text-center space-y-3">
      {/* Alternate Authentication Link */}
      <p className="text-xs text-slate-600">
        {mode === "login" && (
          <>
            Don&apos;t have an account?{" "}
            <Link
              href={registerHref}
              className="font-bold text-sky-700 hover:text-sky-800 underline underline-offset-2 transition-colors"
            >
              Create free account
            </Link>
          </>
        )}
        {mode === "register" && (
          <>
            Already have an account?{" "}
            <Link
              href={loginHref}
              className="font-bold text-sky-700 hover:text-sky-800 underline underline-offset-2 transition-colors"
            >
              Sign in
            </Link>
          </>
        )}
        {mode === "forgot-password" && (
          <>
            Remembered your password?{" "}
            <Link
              href={loginHref}
              className="font-bold text-sky-700 hover:text-sky-800 underline underline-offset-2 transition-colors"
            >
              Back to Sign in
            </Link>
          </>
        )}
        {mode === "verify" && (
          <>
            Want to use another account?{" "}
            <Link
              href={loginHref}
              className="font-bold text-sky-700 hover:text-sky-800 underline underline-offset-2 transition-colors"
            >
              Sign in with different email
            </Link>
          </>
        )}
      </p>

      {/* Trust & Legal Disclaimers */}
      <p className="text-[11px] text-slate-600 leading-relaxed">
        Protected by enterprise-grade TLS encryption. By continuing, you agree to SiteSecura&apos;s{" "}
        <Link href="/terms" target="_blank" className="text-slate-700 hover:text-slate-900 underline">
          Terms of Service
        </Link>{" "}
        and{" "}
        <Link href="/privacy" target="_blank" className="text-slate-700 hover:text-slate-900 underline">
          Privacy Policy
        </Link>
        .
      </p>
    </div>
  );
}

export default AuthPageFooter;
