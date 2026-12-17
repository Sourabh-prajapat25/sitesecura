"use client";

import React, { useEffect, useRef, useCallback } from "react";
import Link from "next/link";
import { Shield, Check, X, ArrowRight, UserPlus, LogIn, Lock } from "lucide-react";
import { savePendingScan } from "@/lib/scanContext";

interface GuestConversionModalProps {
  isOpen: boolean;
  onClose: () => void;
  scanId: string;
  domain: string;
}

const MODAL_BENEFITS = [
  {
    title: "Persistent Scan History",
    desc: "Preserve your assessment results and track security score improvements over time.",
  },
  {
    title: "Actionable Fix Guidance",
    desc: "Access remediation steps and developer commands to close security configuration gaps.",
  },
  {
    title: "Centralized Management Dashboard",
    desc: "Monitor multiple website perimeters, certificates, and DNS records in one unified console.",
  },
  {
    title: "Continuous Monitoring Eligibility",
    desc: "Easily activate scheduled weekly automated background scans and drift alerts.",
  },
];

export function GuestConversionModal({
  isOpen,
  onClose,
  scanId,
  domain,
}: GuestConversionModalProps) {
  const modalRef = useRef<HTMLDivElement>(null);
  const primaryButtonRef = useRef<HTMLAnchorElement>(null);

  // Focus trapping and Escape key listener
  const handleKeyDown = useCallback(
    (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
        return;
      }

      if (e.key === "Tab" && modalRef.current) {
        const focusableElements = modalRef.current.querySelectorAll<HTMLElement>(
          'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
        );
        if (focusableElements.length === 0) return;

        const firstElement = focusableElements[0];
        const lastElement = focusableElements[focusableElements.length - 1];

        if (e.shiftKey && document.activeElement === firstElement) {
          e.preventDefault();
          lastElement.focus();
        } else if (!e.shiftKey && document.activeElement === lastElement) {
          e.preventDefault();
          firstElement.focus();
        }
      }
    },
    [onClose]
  );

  useEffect(() => {
    if (!isOpen) return;

    // Body scroll locking
    const originalOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    window.addEventListener("keydown", handleKeyDown);

    // Initial focus on primary CTA after a microtask
    const timer = setTimeout(() => {
      primaryButtonRef.current?.focus();
    }, 50);

    return () => {
      document.body.style.overflow = originalOverflow;
      window.removeEventListener("keydown", handleKeyDown);
      clearTimeout(timer);
    };
  }, [isOpen, handleKeyDown]);

  if (!isOpen) return null;

  const returnPath = `/scan/${scanId}`;
  const registerUrl = `/register?domain=${encodeURIComponent(domain)}&scan_id=${encodeURIComponent(scanId)}&redirect=${encodeURIComponent(returnPath)}`;
  const loginUrl = `/login?redirect=${encodeURIComponent(returnPath)}`;

  const handleActionClick = () => {
    if (domain) {
      savePendingScan(domain, scanId);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="guest-conversion-title"
      aria-describedby="guest-conversion-description"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6 bg-slate-950/60 backdrop-blur-xs animate-in fade-in duration-200"
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          onClose();
        }
      }}
    >
      <div
        ref={modalRef}
        className="relative w-full max-w-lg max-h-[90vh] overflow-y-auto bg-white rounded-3xl p-5 sm:p-8 border border-slate-200/90 shadow-2xl space-y-5 sm:space-y-6 animate-in zoom-in-95 duration-200"
      >
        {/* Subtle decorative background gradient */}
        <div className="absolute top-0 right-0 -translate-y-8 translate-x-8 w-48 h-48 bg-sky-500/10 rounded-full blur-2xl pointer-events-none" />
        <div className="absolute bottom-0 left-0 translate-y-8 -translate-x-8 w-48 h-48 bg-blue-500/10 rounded-full blur-2xl pointer-events-none" />

        {/* Close Button (X) */}
        <button
          type="button"
          onClick={onClose}
          aria-label="Close dialog and return to report"
          className="absolute top-5 right-5 z-20 p-2 rounded-xl text-slate-600 hover:text-slate-900 hover:bg-slate-100 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0B5ED7]"
        >
          <X className="w-5 h-5" />
        </button>

        {/* Modal Brand Icon & Title */}
        <div className="space-y-3 relative z-10 pr-6">
          <div className="w-12 h-12 rounded-2xl bg-sky-50 border border-sky-200 flex items-center justify-center text-sky-600 shadow-2xs">
            <Shield className="w-6 h-6 text-sky-600" />
          </div>

          <div className="space-y-1">
            <h2
              id="guest-conversion-title"
              className="text-xl sm:text-2xl font-extrabold text-slate-900 tracking-tight leading-snug"
            >
              Unlock Your Complete Security Insights
            </h2>
            <p id="guest-conversion-description" className="text-xs sm:text-sm text-slate-600 leading-relaxed">
              Your initial security assessment for <strong className="font-semibold text-slate-800 break-all">{domain}</strong> is ready. Create your free SiteSecura account to preserve this assessment and manage your website security posture.
            </p>
          </div>
        </div>

        {/* Core Value Benefits List */}
        <div className="space-y-2.5 relative z-10 bg-slate-50/80 p-4 rounded-2xl border border-slate-200/80">
          {MODAL_BENEFITS.map((benefit, idx) => (
            <div key={idx} className="flex items-start gap-2.5 text-xs">
              <div className="w-4 h-4 rounded-full bg-emerald-100 text-emerald-700 flex items-center justify-center shrink-0 mt-0.5">
                <Check className="w-2.5 h-2.5 stroke-[3]" />
              </div>
              <div>
                <span className="font-bold text-slate-800">{benefit.title}: </span>
                <span className="text-slate-600">{benefit.desc}</span>
              </div>
            </div>
          ))}
        </div>

        {/* Modal Primary & Secondary Action Group */}
        <div className="space-y-3 relative z-10 pt-1">
          <Link
            ref={primaryButtonRef}
            href={registerUrl}
            onClick={handleActionClick}
            className="w-full inline-flex items-center justify-center gap-2 px-6 py-3.5 bg-slate-900 hover:bg-slate-800 active:bg-slate-950 text-white font-bold text-sm rounded-xl shadow-md transition-colors text-center focus:outline-hidden focus:ring-2 focus:ring-sky-500 focus:ring-offset-2"
          >
            <UserPlus className="w-4 h-4" />
            <span>Create Free SiteSecura Account</span>
            <ArrowRight className="w-4 h-4" />
          </Link>

          <div className="flex flex-col sm:flex-row items-center justify-between gap-2.5 text-xs pt-1">
            <Link
              href={loginUrl}
              onClick={handleActionClick}
              className="inline-flex items-center gap-1.5 text-[#0B5ED7] hover:text-[#094DB5] font-semibold hover:underline"
            >
              <LogIn className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Already have an account? Sign In</span>
            </Link>

            <button
              type="button"
              onClick={onClose}
              className="text-slate-600 hover:text-slate-900 transition-colors py-1 hover:underline text-[11px] font-medium"
            >
              Continue viewing public report
            </button>
          </div>
        </div>

        {/* Privacy & Methodology Footer Note */}
        <div className="pt-3 border-t border-slate-100 text-[11px] text-slate-600 flex items-center justify-between">
          <span>Free account • No credit card required</span>
          <span className="flex items-center gap-1">
            <Lock className="w-3 h-3 text-slate-500" aria-hidden="true" />
            <span>Encrypted Session</span>
          </span>
        </div>
      </div>
    </div>
  );
}
