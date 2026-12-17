"use client";

import React, { useState, useEffect, useMemo, useRef, useCallback } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { trackFunnelEventOnce } from "@/lib/analytics";
import {
  Shield,
  CheckCircle2,
  AlertTriangle,
  AlertCircle,
  Info,
  Lock,
  Download,
  ArrowRight,
  RefreshCw,
  Clock,
  Globe,
  Sparkles,
  Activity,
  FileText,
  Server,
  KeyRound,
  MailCheck,
  Layers,
  Check,
  HelpCircle,
  Loader2,
  ChevronDown,
  ChevronUp,
  ShieldCheck,
  ExternalLink,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { ScoreRing } from "@/components/ScoreRing";
import { FindingCard } from "@/components/FindingCard";
import { LockedFindingCard } from "@/components/LockedFindingCard";
import { ReportConversionSection } from "@/components/ReportConversionSection";
import { SeverityBadge } from "@/components/SeverityBadge";
import { UpgradeModal, UpgradeContextType } from "@/components/UpgradeModal";
import { ScanningView } from "@/components/scan/ScanningView";
import { GuestConversionModal } from "@/components/scan/GuestConversionModal";
import { WebsiteFavicon } from "@/components/scan/WebsiteFavicon";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/api";
import {
  isActionableCheck,
  generateSecuritySummary,
  evaluateOverviewStatus,
  classifyChecklistGroup,
} from "@/lib/scanSummary";
import { Scan, ScanCheck, RiskLevel } from "@/types";
import { useAuth } from "@/components/auth/AuthProvider";
import {
  canDownloadPdf,
  canAccessMonitoring,
  canViewFullFindings,
  normalizePlan,
} from "@/lib/entitlements";

const CATEGORY_NAMES: Record<string, string> = {
  https_ssl: "HTTPS & TLS",
  security_headers: "Security Headers",
  dns_email: "DNS & Email Security",
  cookie_security: "Cookie Security",
  server_hygiene: "Server Hygiene & Tech",
};

const DEFAULT_CATEGORY_WEIGHTS: Record<string, number> = {
  https_ssl: 30,
  security_headers: 25,
  dns_email: 20,
  cookie_security: 10,
  server_hygiene: 15,
};

export default function ScanResultPage() {
  const params = useParams();
  const scanId = params.id as string;
  const router = useRouter();
  const { isAuthenticated, plan, loading: authLoading } = useAuth();
  const { toast } = useToast();

  const [scan, setScan] = useState<Scan | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [pollWarning, setPollWarning] = useState<string | null>(null);
  const [isRetryingPoll, setIsRetryingPoll] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [isScanningAgain, setIsScanningAgain] = useState(false);
  const [guestModalOpen, setGuestModalOpen] = useState(false);
  const [scoreExplainerOpen, setScoreExplainerOpen] = useState(false);

  const scanRef = useRef<Scan | null>(null);
  const transientFailuresRef = useRef(0);

  // Upgrade Modal State
  const [upgradeModalOpen, setUpgradeModalOpen] = useState(false);
  const [upgradeModalContext, setUpgradeModalContext] = useState<UpgradeContextType>("general");

  const openUpgrade = (context: UpgradeContextType) => {
    setUpgradeModalContext(context);
    setUpgradeModalOpen(true);
  };

  // Scan Again Handler — initiates a fresh real scan on the existing domain
  const handleScanAgain = async () => {
    if (isScanningAgain || downloadingPdf || !scan) return;
    const targetDomain = scan.normalized_domain || scan.domain;
    if (!targetDomain) return;

    setIsScanningAgain(true);
    toast.info("Starting New Scan", `Initiating fresh security assessment for ${targetDomain}...`);

    try {
      const newScan = await api.startScan(targetDomain, scan.website_id);
      if (newScan && newScan.id) {
        toast.success("Scan Initiated", "Navigating to live assessment...");
        router.push(`/scan/${newScan.id}`);
      } else {
        throw new Error("Unable to create new scan job. Please try again.");
      }
    } catch (err: any) {
      toast.error(
        "Scan Request Failed",
        err.message || "Failed to initiate new scan. Please try again in a moment."
      );
      setIsScanningAgain(false);
    }
  };

  const handleExportPdf = async () => {
    if (!scan || downloadingPdf || isScanningAgain) return;
    if (isAuthenticated && canDownloadPdf(plan)) {
      setDownloadingPdf(true);
      toast.info("Generating Report", "Compiling executive PDF security report...");
      try {
        await api.downloadScanPdf(scan.id, scan.normalized_domain);
        toast.success("Report Downloaded", "PDF report has been saved to your downloads.");
      } catch (err: any) {
        toast.error("Download Failed", err.message || "Failed to download PDF report.");
      } finally {
        setDownloadingPdf(false);
      }
    } else {
      openUpgrade("pdf");
    }
  };

  const fetchScanOnce = useCallback(async (): Promise<boolean> => {
    try {
      const data = await api.getScan(scanId);
      scanRef.current = data;
      transientFailuresRef.current = 0;
      setPollWarning(null);
      setError(null);
      setScan(data);

      const st = (data.status || "").toLowerCase();
      if (st === "completed") {
        trackFunnelEventOnce(`complete_scan_${data.id}`, {
          event_name: "complete_free_scan",
          content_type: "tool",
          content_id: "website-security-checker",
          source: "scan_result_page",
        });
        trackFunnelEventOnce(`view_scan_${data.id}`, {
          event_name: "view_scan_results",
          content_type: "scan_result",
          content_id: "website-security-checker",
          source: "scan_result_page",
        });
      }

      if (st === "completed" || st === "failed" || st === "cancelled" || st === "canceled") {
        setLoading(false);
        return true; // terminal
      }
      setLoading(false);
      return false;
    } catch (err: any) {
      const friendlyMsg =
        err?.message || "Unable to retrieve scan status. Please verify connectivity and try again.";
      const activeStatus = (scanRef.current?.status || "").toLowerCase();
      const canRecoverMidScan =
        Boolean(scanRef.current) && (activeStatus === "queued" || activeStatus === "running");

      if (canRecoverMidScan && transientFailuresRef.current < 3) {
        transientFailuresRef.current += 1;
        setPollWarning(friendlyMsg);
        return false;
      }

      setError(friendlyMsg);
      setLoading(false);
      return true;
    }
  }, [scanId]);

  const handleRetryPoll = useCallback(async () => {
    if (isRetryingPoll) return;
    setIsRetryingPoll(true);
    await fetchScanOnce();
    setIsRetryingPoll(false);
  }, [fetchScanOnce, isRetryingPoll]);

  useEffect(() => {
    let intervalId: ReturnType<typeof setInterval> | null = null;
    let unmounted = false;

    const tick = async () => {
      const isTerminal = await fetchScanOnce();
      if (isTerminal && intervalId && !unmounted) {
        clearInterval(intervalId);
        intervalId = null;
      }
    };

    void tick();
    intervalId = setInterval(() => {
      void tick();
    }, 2000);

    return () => {
      unmounted = true;
      if (intervalId) clearInterval(intervalId);
    };
  }, [fetchScanOnce]);

  // Guest-to-registered user conversion modal trigger (Part E)
  useEffect(() => {
    // 1. Must wait until Firebase authentication initialization completes
    if (authLoading) return;
    // 2. Must be genuinely unauthenticated guest
    if (isAuthenticated) return;
    // 3. Must have a fully completed scan
    if (!scan || scan.status !== "completed") return;

    // 4. Session persistence check: never re-prompt if already shown/dismissed in this browser session
    try {
      const dismissed = sessionStorage.getItem(`sitesecura_guest_modal_dismissed_${scan.id}`);
      if (dismissed) return;
    } catch {
      // Storage unavailable or disabled
    }

    // 5. Unobtrusive 2.5s delay so visitor views their score and initial assessment first
    const timer = setTimeout(() => {
      setGuestModalOpen(true);
    }, 2500);

    return () => clearTimeout(timer);
  }, [authLoading, isAuthenticated, scan?.id, scan?.status]);

  const handleCloseGuestModal = () => {
    setGuestModalOpen(false);
    try {
      if (scan?.id) {
        sessionStorage.setItem(`sitesecura_guest_modal_dismissed_${scan.id}`, "true");
      }
    } catch {
      // Ignore
    }
  };

  // Derived canonical scan metrics
  const checks = useMemo(() => scan?.checks || [], [scan]);
  const totalCount = checks.length > 0 ? checks.length : (scan?.total_checks_count ?? 0);
  const passedChecks = useMemo(() => checks.filter((c) => c.status === "pass"), [checks]);
  const passedCount = checks.length > 0 ? passedChecks.length : (scan?.passed_checks_count ?? 0);

  const issueChecks = useMemo(() => {
    return checks.filter((c) => isActionableCheck(c));
  }, [checks]);
  const issueCount = issueChecks.length;

  const infoChecks = useMemo(() => {
    return checks.filter((c) => {
      const st = (c.status || "").toLowerCase();
      return st !== "pass" && !issueChecks.includes(c);
    });
  }, [checks, issueChecks]);
  const infoCount = Math.max(0, totalCount - passedCount - issueCount);

  // Top 3 actionable recommendations prioritized by severity and impact
  const topActionableChecks = useMemo(() => {
    return [...issueChecks]
      .sort((a, b) => {
        const sevOrder: Record<string, number> = {
          critical: 4,
          high: 3,
          medium: 2,
          warning: 2,
          low: 1,
          info: 0,
        };
        const diff = (sevOrder[b.severity || ""] || 0) - (sevOrder[a.severity || ""] || 0);
        if (diff !== 0) return diff;
        return Math.abs(b.score_impact || 0) - Math.abs(a.score_impact || 0);
      })
      .slice(0, 3);
  }, [issueChecks]);

  const securitySummary = useMemo(() => {
    if (!scan) return "";
    return generateSecuritySummary(scan);
  }, [scan]);

  // Entitlement-aware finding resolution
  const isPaidUser = isAuthenticated && canViewFullFindings(plan);

  const unlockedFindings = useMemo(() => {
    if (isPaidUser || scan?.is_premium_locked === false) {
      return checks;
    }
    if (scan?.unlocked_findings && scan.unlocked_findings.length > 0) {
      return scan.unlocked_findings;
    }
    return checks.filter((c) => !c.is_locked);
  }, [isPaidUser, scan, checks]);

  const lockedFindings = useMemo(() => {
    if (isPaidUser || scan?.is_premium_locked === false) {
      return [];
    }
    return checks.filter((c) => c.is_locked);
  }, [isPaidUser, scan, checks]);

  // 6 Core Defensive Security Overview Categories
  const categories = useMemo(() => {
    return [
      {
        id: "https",
        name: "HTTPS Enforcement",
        icon: Globe,
        desc: "Verifies secure HTTPS connection and port 80 redirection",
        ...evaluateOverviewStatus(checks, ["https", "http_redirect"]),
      },
      {
        id: "ssl",
        name: "SSL/TLS Certificate",
        icon: KeyRound,
        desc: "Checks certificate validity, trust chain, and expiration dates",
        ...evaluateOverviewStatus(checks, ["ssl", "tls"]),
      },
      {
        id: "dns_email",
        name: "DNS & Email Security",
        icon: MailCheck,
        desc: "Evaluates SPF, DMARC, and DNSSEC to prevent domain spoofing",
        ...evaluateOverviewStatus(checks, ["spf", "dmarc", "dns", "dkim"]),
      },
      {
        id: "headers",
        name: "Security Headers",
        icon: Layers,
        desc: "Audits HSTS, CSP, X-Frame-Options, and Content-Type directives",
        ...evaluateOverviewStatus(checks, ["hsts", "csp", "frame", "content_type", "referrer", "header"]),
      },
      {
        id: "cookies",
        name: "Cookie Security",
        icon: Shield,
        desc: "Analyzes Secure, HttpOnly, and SameSite protection flags",
        ...evaluateOverviewStatus(checks, ["cookie"]),
      },
      {
        id: "hygiene",
        name: "Server Hygiene & Tech",
        icon: Server,
        desc: "Identifies exposed software versions, framework signatures, and leaks",
        ...evaluateOverviewStatus(checks, ["tech", "server", "info_disclosure"]),
      },
    ];
  }, [checks]);

  // Grouped Security Checklist for Section 5
  const groupedChecklist = useMemo(() => {
    const groups: Record<string, { label: string; icon: any; items: ScanCheck[] }> = {
      transport: {
        label: "Transport & Encryption",
        icon: Globe,
        items: checks.filter((c) => classifyChecklistGroup(c.check_type) === "transport"),
      },
      headers: {
        label: "Security Headers",
        icon: Layers,
        items: checks.filter((c) => classifyChecklistGroup(c.check_type) === "headers"),
      },
      dns_email: {
        label: "DNS & Email Security",
        icon: MailCheck,
        items: checks.filter((c) => classifyChecklistGroup(c.check_type) === "dns_email"),
      },
      cookies: {
        label: "Cookie Security",
        icon: Shield,
        items: checks.filter((c) => classifyChecklistGroup(c.check_type) === "cookies"),
      },
      hygiene: {
        label: "Server Hygiene & Tech",
        icon: Server,
        items: checks.filter((c) => classifyChecklistGroup(c.check_type) === "hygiene"),
      },
    };

    return Object.entries(groups).filter(([_, g]) => g.items.length > 0);
  }, [checks]);

  // Smooth scroll helper
  const scrollToTarget = (elementId: string) => {
    const el = document.getElementById(elementId);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  };

  // 1a. Neutral Initial Loading State (prevents flashing "Queued" on refresh of completed reports)
  if (loading && !scan && !error) {
    return (
      <div className="flex flex-col min-h-screen bg-[#F5F8FC]">
        <Navbar />
        <main
          role="status"
          aria-live="polite"
          aria-label="Loading security assessment"
          className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 py-8 sm:py-12 space-y-6"
        >
          <div className="bg-white rounded-3xl p-5 sm:p-8 border border-slate-200 shadow-xs space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-slate-100">
              <div className="space-y-3 min-w-0 flex-1">
                <div className="h-5 w-36 rounded-full bg-slate-200/80 motion-safe:animate-pulse" />
                <div className="h-8 w-56 sm:w-72 rounded-xl bg-slate-200 motion-safe:animate-pulse" />
                <div className="h-4 w-44 rounded bg-slate-100 motion-safe:animate-pulse" />
              </div>
              <div className="flex flex-col sm:flex-row gap-2.5">
                <div className="h-11 w-full sm:w-28 rounded-xl bg-slate-200/80 motion-safe:animate-pulse" />
                <div className="h-11 w-full sm:w-32 rounded-xl bg-slate-200/80 motion-safe:animate-pulse" />
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
              <div className="md:col-span-4 h-52 rounded-2xl bg-[#F5F8FC] border border-slate-200/80 motion-safe:animate-pulse" />
              <div className="md:col-span-8 space-y-3">
                <div className="h-5 w-32 rounded bg-slate-200/80 motion-safe:animate-pulse" />
                <div className="h-6 w-3/4 rounded bg-slate-200 motion-safe:animate-pulse" />
                <div className="h-20 w-full rounded-xl bg-[#F5F8FC] motion-safe:animate-pulse" />
              </div>
            </div>
            <p className="text-xs font-medium text-slate-600 text-center">
              Loading security assessment...
            </p>
          </div>
        </main>
        <Footer />
      </div>
    );
  }

  const normalizedStatus = (scan?.status || "").toLowerCase();

  // 1b. Active Queue / Running State
  if (scan && normalizedStatus !== "completed" && normalizedStatus !== "failed" && normalizedStatus !== "cancelled" && normalizedStatus !== "canceled") {
    return (
      <div className="flex flex-col min-h-screen bg-[#F5F8FC]">
        <Navbar />
        <main className="flex-1 flex flex-col items-center justify-center p-4 sm:p-6">
          <ScanningView
            scan={scan}
            scanId={scanId}
            pollWarning={pollWarning}
            onRetryPoll={handleRetryPoll}
            isRetryingPoll={isRetryingPoll}
            onCancel={() => router.push("/#scan-hero")}
          />
        </main>
        <Footer />
      </div>
    );
  }

  // 2. Error / Failed / Cancelled State
  if (
    error ||
    (scan && (normalizedStatus === "failed" || normalizedStatus === "cancelled" || normalizedStatus === "canceled"))
  ) {
    const isCancelled = normalizedStatus === "cancelled" || normalizedStatus === "canceled";
    const errorDomain = scan?.normalized_domain || scan?.domain || "Target domain";
    return (
      <div className="flex flex-col min-h-screen bg-[#F5F8FC]">
        <Navbar />
        <main className="flex-1 max-w-2xl w-full mx-auto px-4 py-12 sm:py-16 text-center flex flex-col justify-center">
          <div className="bg-white rounded-3xl p-6 sm:p-10 border border-slate-200 shadow-sm space-y-6">
            <div className="w-14 h-14 rounded-2xl bg-amber-50 text-amber-700 flex items-center justify-center mx-auto border border-amber-200 shadow-2xs">
              <AlertTriangle className="w-7 h-7" aria-hidden="true" />
            </div>
            <div className="space-y-2.5">
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-slate-100 text-slate-800 text-xs font-mono font-semibold border border-slate-200/80 max-w-full">
                <WebsiteFavicon domainInput={errorDomain} debounceMs={0} size="xs" fallbackIcon="globe" />
                <span className="truncate">{errorDomain}</span>
              </div>
              <h1 className="text-2xl font-extrabold text-[#071426] tracking-tight">
                {isCancelled ? "Security Scan Cancelled" : "Scan Assessment Notice"}
              </h1>
              <p className="text-sm text-slate-600 max-w-md mx-auto leading-relaxed">
                {scan?.error_message ||
                  error ||
                  (isCancelled
                    ? "This security assessment was cancelled before completion. You can start a new scan anytime."
                    : "The scan could not be completed. Please verify that the domain is a publicly accessible hostname and try again.")}
              </p>
            </div>
            <div className="pt-2 flex flex-col sm:flex-row items-center justify-center gap-3">
              <button
                type="button"
                onClick={handleScanAgain}
                disabled={isScanningAgain || !scan}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 min-h-[44px] px-6 py-3 bg-[#0B5ED7] hover:bg-[#094DB5] text-white text-sm font-bold rounded-xl shadow-sm transition-colors disabled:opacity-60 cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0B5ED7] focus-visible:ring-offset-2"
              >
                {isScanningAgain ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin text-white" aria-hidden="true" />
                    <span>Retrying Scan...</span>
                  </>
                ) : (
                  <>
                    <RefreshCw className="w-4 h-4 text-white" aria-hidden="true" />
                    <span>Try Scan Again</span>
                  </>
                )}
              </button>

              <Link
                href="/#scan-hero"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 min-h-[44px] px-6 py-3 border border-slate-300 hover:bg-slate-50 text-slate-800 text-sm font-semibold rounded-xl transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0B5ED7]"
              >
                <span>Scan Another Domain</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
            </div>
          </div>
        </main>
        <Footer />
      </div>
    );
  }

  // 3. Completed Security Assessment Report
  const targetDomain = scan?.normalized_domain || scan?.domain || "target.com";
  const scanDate = scan?.created_at
    ? new Date(scan.created_at).toLocaleDateString(undefined, {
        year: "numeric",
        month: "long",
        day: "numeric",
      })
    : "Recent";
  const hasDuration = typeof scan?.scan_duration_ms === "number" && scan.scan_duration_ms > 0;
  const durationSec = hasDuration ? ((scan!.scan_duration_ms as number) / 1000).toFixed(1) : null;
  const breakdown = scan?.score_breakdown || {};
  const totalScore = scan?.score ?? 0;

  return (
    <div className="flex flex-col min-h-screen bg-[#F5F8FC]">
      <Navbar />

      <main className="flex-1 max-w-5xl w-full mx-auto px-3 sm:px-6 py-6 sm:py-10 space-y-6 sm:space-y-9">
        {/* ========================================================================= */}
        {/* SECTION 1 — REPORT HEADER */}
        {/* ========================================================================= */}
        <section
          aria-label="Security Assessment Report Header"
          className="bg-white rounded-2xl sm:rounded-3xl p-4 sm:p-7 lg:p-8 border border-slate-200/90 shadow-xs"
        >
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5 pb-6 border-b border-slate-100">
            <div className="space-y-2.5 min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-50 text-emerald-800 text-xs font-bold border border-emerald-300">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700" aria-hidden="true" />
                  <span>Scan Complete</span>
                </span>
                <span className="text-xs text-slate-600 font-medium">
                  Evaluated {scanDate}
                </span>
              </div>

              <h1 className="text-xl sm:text-3xl lg:text-4xl font-extrabold text-[#071426] tracking-tight flex items-center gap-2.5 sm:gap-3 min-w-0">
                <WebsiteFavicon
                  domainInput={targetDomain}
                  debounceMs={0}
                  size="md"
                  fallbackIcon="globe"
                  className="bg-[#F5F8FC]"
                />
                <span className="break-all min-w-0">{targetDomain}</span>
              </h1>

              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600 pt-0.5">
                {durationSec && (
                  <>
                    <span className="flex items-center gap-1.5">
                      <Clock className="w-3.5 h-3.5 text-slate-500" aria-hidden="true" />
                      <span>Completed in {durationSec}s</span>
                    </span>
                    <span aria-hidden="true">•</span>
                  </>
                )}
                <span className="font-semibold text-slate-700">Normal Security Scan</span>
                <span aria-hidden="true">•</span>
                <span>Deterministic Defensive Scan</span>
              </div>
            </div>

            {/* Clean, Entitlement-Aware Header Actions */}
            <div className="flex flex-col sm:flex-row sm:flex-wrap items-stretch sm:items-center gap-2.5 w-full lg:w-auto shrink-0">
              <button
                type="button"
                onClick={handleScanAgain}
                disabled={isScanningAgain || downloadingPdf}
                className="inline-flex items-center justify-center gap-2 min-h-[44px] h-11 px-4 py-2.5 rounded-xl border border-slate-300 hover:border-slate-400 hover:bg-slate-50 active:bg-slate-100 text-slate-800 font-semibold text-xs transition-colors shadow-2xs text-center disabled:opacity-60 disabled:cursor-not-allowed cursor-pointer whitespace-nowrap focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0B5ED7]"
              >
                {isScanningAgain ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin text-slate-600" aria-hidden="true" />
                    <span>Scanning...</span>
                  </>
                ) : (
                  <>
                    <RefreshCw className="w-3.5 h-3.5 text-slate-600" aria-hidden="true" />
                    <span>Scan Again</span>
                  </>
                )}
              </button>

              <button
                type="button"
                onClick={handleExportPdf}
                disabled={downloadingPdf || isScanningAgain}
                className="inline-flex items-center justify-center gap-2 min-h-[44px] h-11 px-4 py-2.5 rounded-xl border border-slate-300 hover:border-slate-400 hover:bg-slate-50 active:bg-slate-100 text-slate-800 font-semibold text-xs transition-colors disabled:opacity-60 disabled:cursor-not-allowed shadow-2xs text-center cursor-pointer whitespace-nowrap focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0B5ED7]"
              >
                {downloadingPdf ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin text-slate-600" aria-hidden="true" />
                    <span>Generating PDF...</span>
                  </>
                ) : (
                  <>
                    <Download className="w-3.5 h-3.5 text-slate-600" aria-hidden="true" />
                    <span>Download PDF</span>
                  </>
                )}
              </button>

              {/* Authenticated Dashboard Action */}
              {isAuthenticated && (
                <Link
                  href={scan?.website_id ? `/dashboard/websites/${scan.website_id}` : "/dashboard"}
                  className="inline-flex items-center justify-center gap-2 min-h-[44px] h-11 px-4 py-2.5 rounded-xl bg-[#071426] hover:bg-slate-800 text-white font-semibold text-xs transition-colors shadow-2xs text-center whitespace-nowrap focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0B5ED7]"
                >
                  <span>Dashboard</span>
                  <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </Link>
              )}
            </div>
          </div>

          {/* ========================================================================= */}
          {/* SECTION 2 — EXECUTIVE SECURITY SUMMARY */}
          {/* ========================================================================= */}
          <div className="pt-6 grid grid-cols-1 md:grid-cols-12 gap-5 sm:gap-6 items-center">
            {/* Score Display Ring */}
            <div className="md:col-span-4 flex flex-col items-center justify-center text-center p-4 sm:p-5 bg-[#F5F8FC] rounded-2xl border border-slate-200/70">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-600 mb-3">
                Security Score
              </span>
              <ScoreRing
                score={totalScore}
                riskLevel={scan?.risk_level || "Unknown"}
                size="lg"
                themeMode="light"
              />
              <p className="text-[11px] text-slate-600 mt-3 max-w-[220px]">
                Deterministic 100-point security baseline evaluated across 5 core defensive categories.
              </p>
            </div>

            {/* Plain-English Narrative & Compact Metrics */}
            <div className="md:col-span-8 space-y-4 min-w-0">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-[#0B5ED7] bg-blue-50 px-2.5 py-0.5 rounded border border-blue-200">
                    Executive Summary
                  </span>
                  <span className="text-xs font-semibold text-slate-600">
                    Postural Status: <strong className="text-slate-900 capitalize">{scan?.risk_level || "Assessed"}</strong>
                  </span>
                </div>
                <h2 className="text-lg sm:text-xl font-bold text-[#071426] leading-snug break-words">
                  Security Assessment for{" "}
                  <span className="inline-block [overflow-wrap:anywhere]">{targetDomain}</span>
                </h2>
                <p className="text-sm text-slate-700 leading-relaxed bg-[#F5F8FC] p-4 rounded-xl border border-slate-200/80 break-words">
                  {securitySummary}
                </p>
              </div>

              {/* Canonical Metric Counter Badges */}
              <div className="flex flex-wrap items-center gap-2 text-xs pt-1">
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-slate-100 text-slate-800 font-bold border border-slate-200">
                  <ShieldCheck className="w-3.5 h-3.5 text-slate-700" aria-hidden="true" />
                  <span>{totalCount} security checks reviewed</span>
                </span>
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-emerald-50 text-emerald-800 font-bold border border-emerald-300">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700" aria-hidden="true" />
                  <span>{passedCount} working well</span>
                </span>
                {issueCount > 0 ? (
                  <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-amber-50 text-amber-900 font-bold border border-amber-300">
                    <AlertTriangle className="w-3.5 h-3.5 text-amber-700" aria-hidden="true" />
                    <span>{issueCount} need attention</span>
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-emerald-50 text-emerald-800 font-bold border border-emerald-300">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-700" aria-hidden="true" />
                    <span>0 issues detected</span>
                  </span>
                )}
                {infoCount > 0 && (
                  <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-slate-50 text-slate-700 font-semibold border border-slate-200">
                    <Info className="w-3.5 h-3.5 text-slate-600" aria-hidden="true" />
                    <span>{infoCount} informational</span>
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* Expandable: How is this score calculated? */}
          <div className="pt-4 mt-6 border-t border-slate-100">
            <button
              type="button"
              aria-expanded={scoreExplainerOpen}
              onClick={() => setScoreExplainerOpen(!scoreExplainerOpen)}
              className="inline-flex items-center gap-1.5 min-h-[40px] px-2 -ml-2 rounded-lg text-xs font-semibold text-slate-700 hover:text-[#0B5ED7] transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0B5ED7]"
            >
              <HelpCircle className="w-3.5 h-3.5 text-slate-500" aria-hidden="true" />
              <span>How is this score calculated?</span>
              {scoreExplainerOpen ? (
                <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
              ) : (
                <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
              )}
            </button>

            {scoreExplainerOpen && (
              <div className="mt-3 p-4 bg-[#F5F8FC] rounded-2xl border border-slate-200 text-xs text-slate-700 space-y-3 leading-relaxed animate-in fade-in">
                <p>
                  SiteSecura starts each assessment at a baseline of <strong>100 points</strong> and applies deductions strictly for verified security misconfigurations and vulnerabilities. Informational observations provide context with zero score penalty.
                </p>

                <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 pt-1 text-center">
                  {[
                    "https_ssl",
                    "security_headers",
                    "dns_email",
                    "cookie_security",
                    "server_hygiene",
                  ].map((catKey) => {
                    const data = breakdown[catKey];
                    const maxScore = data?.max_score ?? DEFAULT_CATEGORY_WEIGHTS[catKey] ?? 20;
                    const catScore = data?.score ?? maxScore;
                    const isZeroWithDeductions = catScore === 0 && (data?.deductions ?? 0) > 0;

                    return (
                      <div
                        key={catKey}
                        className={`p-3 bg-white rounded-xl border border-slate-200/90 space-y-1 shadow-2xs min-w-0 ${
                          catKey === "server_hygiene" ? "col-span-2 sm:col-span-1" : ""
                        }`}
                      >
                        <span className="font-bold text-slate-800 block text-xs truncate">
                          {CATEGORY_NAMES[catKey]}
                        </span>
                        <div className="font-mono font-black text-sm text-slate-900">
                          {catScore} / {maxScore}
                        </div>
                        {isZeroWithDeductions && (
                          <span className="text-[10px] text-amber-700 block">
                            Score reduced by deductions
                          </span>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        </section>

        {/* ========================================================================= */}
        {/* SECTION 3 — WHAT SHOULD I FIX FIRST? */}
        {/* ========================================================================= */}
        {topActionableChecks.length > 0 && (
          <section aria-labelledby="priority-actions-title" className="space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <span className="text-[10px] font-bold uppercase tracking-wider text-amber-700 block">
                  Priority Action Plan
                </span>
                <h2 id="priority-actions-title" className="text-xl font-extrabold text-[#071426] tracking-tight">
                  What should you fix first?
                </h2>
                <p className="text-xs text-slate-600 mt-0.5">
                  Your highest-impact recommended improvements prioritized by exploitability and remediation ease.
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {topActionableChecks.map((item) => (
                <div
                  key={item.id}
                  className="bg-white rounded-2xl p-5 border border-slate-200 hover:border-slate-300 transition-all flex flex-col justify-between space-y-3 shadow-xs"
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <SeverityBadge status={item.status} severity={item.severity} />
                      {item.score_impact < 0 && (
                        <span className="text-[11px] font-bold text-red-700 bg-red-50 px-2 py-0.5 rounded border border-red-200 font-mono shrink-0">
                          {item.score_impact} pts
                        </span>
                      )}
                    </div>

                    <h3 className="text-sm font-bold text-slate-900 leading-snug break-words">
                      {item.title}
                    </h3>

                    <p className="text-xs text-slate-600 line-clamp-2 leading-relaxed">
                      {item.summary || "Configuration gap detected requiring remediation."}
                    </p>

                    {item.why_it_matters && (
                      <p className="text-[11px] text-slate-600 line-clamp-2 pt-1 border-t border-slate-100">
                        <strong className="font-semibold text-slate-800">Why it matters:</strong>{" "}
                        {item.why_it_matters}
                      </p>
                    )}
                  </div>

                  <div className="pt-2.5 border-t border-slate-100 flex items-center justify-between text-xs">
                    <span className="text-slate-600 flex items-center gap-1 font-medium text-[11px]">
                      <Clock className="w-3 h-3 text-slate-500" aria-hidden="true" />
                      <span>~{item.estimated_fix_minutes || 5} min fix</span>
                    </span>

                    <button
                      type="button"
                      onClick={() => scrollToTarget(`finding-${item.id}`)}
                      className="inline-flex items-center gap-1 min-h-[36px] px-1 text-[#0B5ED7] hover:text-[#094DB5] font-semibold hover:underline text-xs rounded focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0B5ED7]"
                    >
                      <span>View details &rarr;</span>
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* ========================================================================= */}
        {/* SECTION 4 — SECURITY OVERVIEW */}
        {/* ========================================================================= */}
        <section aria-labelledby="security-overview-title" className="space-y-4">
          <div>
            <h2 id="security-overview-title" className="text-xl font-extrabold text-[#071426] tracking-tight">
              Security Overview
            </h2>
            <p className="text-xs text-slate-600 mt-0.5">
              Core defensive perimeter categories evaluated by the passive scanner.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {categories.map((cat) => {
              const IconComp = cat.icon;
              const isPassed = cat.passed;
              const isUnknown = cat.status === "unknown";
              return (
                <button
                  type="button"
                  key={cat.id}
                  onClick={() => scrollToTarget("security-checklist")}
                  className={`w-full text-left bg-white rounded-2xl p-5 border transition-all cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0B5ED7] ${
                    isPassed
                      ? "border-slate-200 hover:border-slate-300"
                      : isUnknown
                      ? "border-slate-200 bg-slate-50/40 hover:border-slate-300"
                      : "border-amber-200/90 bg-amber-50/15 hover:border-amber-300"
                  } shadow-xs space-y-3`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="w-9 h-9 rounded-xl bg-slate-100 text-slate-700 flex items-center justify-center shrink-0">
                      <IconComp className="w-4 h-4" aria-hidden="true" />
                    </div>
                    {isPassed ? (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold bg-emerald-50 text-emerald-800 border border-emerald-300">
                        <Check className="w-3 h-3 text-emerald-700" aria-hidden="true" />
                        <span>{cat.text}</span>
                      </span>
                    ) : isUnknown ? (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold bg-slate-100 text-slate-800 border border-slate-300">
                        <HelpCircle className="w-3 h-3 text-slate-600" aria-hidden="true" />
                        <span>{cat.text}</span>
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-100 text-amber-900 border border-amber-300">
                        <AlertTriangle className="w-3 h-3 text-amber-700" aria-hidden="true" />
                        <span>{cat.text}</span>
                      </span>
                    )}
                  </div>

                  <div>
                    <h3 className="text-sm font-bold text-[#071426]">{cat.name}</h3>
                    <p className="text-xs text-slate-600 mt-1 leading-relaxed">{cat.desc}</p>
                  </div>
                </button>
              );
            })}
          </div>
        </section>

        {/* ========================================================================= */}
        {/* SECTION 5 — SECURITY CONTROLS CHECKLIST */}
        {/* ========================================================================= */}
        <section
          id="security-checklist"
          aria-labelledby="checklist-title"
          className="bg-white rounded-3xl p-5 sm:p-8 border border-slate-200 shadow-xs space-y-6 scroll-mt-24"
        >
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-100">
            <div>
              <h2 id="checklist-title" className="text-xl font-extrabold text-[#071426] tracking-tight">
                Website Security Controls Checklist
              </h2>
              <p className="text-xs text-slate-600 mt-0.5">
                Itemized inspection results across standard defensive web configuration protocols.
              </p>
            </div>
            <div className="shrink-0">
              <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#071426] text-white text-xs font-bold shadow-2xs">
                <span>{passedCount} of {totalCount} checks passed</span>
              </span>
            </div>
          </div>

          <div className="space-y-6">
            {groupedChecklist.map(([groupKey, group]) => {
              const GroupIcon = group.icon;
              return (
                <div key={groupKey} className="space-y-2.5">
                  <div className="flex items-center gap-2 text-xs font-bold text-slate-800 uppercase tracking-wider pb-1">
                    <GroupIcon className="w-3.5 h-3.5 text-sky-600" />
                    <span>{group.label}</span>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    {group.items.map((check) => {
                      const st = (check.status || "").toLowerCase();
                      const isPass = st === "pass";
                      const isInfo = st === "info";
                      const isUnknown = st === "unknown";
                      const isNA = st === "not_applicable";
                      const cardClasses = isPass
                        ? "bg-slate-50/60 border-slate-200"
                        : isInfo
                        ? "bg-sky-50/40 border-sky-200"
                        : isUnknown || isNA
                        ? "bg-slate-50/80 border-slate-200"
                        : "bg-amber-50/40 border-amber-200";
                      const pillClasses = isPass
                        ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                        : isInfo
                        ? "bg-sky-50 text-sky-800 border-sky-200"
                        : isUnknown || isNA
                        ? "bg-slate-100 text-slate-800 border-slate-300"
                        : "bg-amber-100 text-amber-900 border-amber-300";
                      const pillLabel = isPass
                        ? "PASS"
                        : isInfo
                        ? "INFO"
                        : isUnknown
                        ? "UNKNOWN"
                        : isNA
                        ? "N/A"
                        : "ATTENTION";
                      return (
                        <div
                          key={check.id}
                          className={`p-3.5 rounded-xl border flex items-center justify-between gap-3 text-xs transition-colors ${cardClasses}`}
                        >
                          <div className="flex items-center gap-2.5 min-w-0">
                            {isPass ? (
                              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                            ) : isInfo ? (
                              <Info className="w-4 h-4 text-sky-600 shrink-0" />
                            ) : isUnknown || isNA ? (
                              <HelpCircle className="w-4 h-4 text-slate-500 shrink-0" />
                            ) : (
                              <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
                            )}
                            <div className="min-w-0">
                              <span className="font-semibold text-slate-900 block truncate">
                                {check.title}
                              </span>
                            </div>
                          </div>

                          <div className="flex items-center gap-2 shrink-0">
                            <span
                              className={`font-mono text-[10px] font-bold px-2 py-0.5 rounded border ${pillClasses}`}
                            >
                              {pillLabel}
                            </span>
                            <button
                              type="button"
                              onClick={() => scrollToTarget(`finding-${check.id}`)}
                              className="inline-flex items-center min-h-[36px] px-1.5 text-[11px] font-semibold text-[#0B5ED7] hover:text-[#094DB5] hover:underline rounded focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0B5ED7]"
                            >
                              View
                            </button>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>

          <div className="pt-3 text-xs text-slate-600 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100">
            <span>Deterministic verification from real HTTP responses, certificate validation, and DNS lookups.</span>
            <span className="font-mono text-slate-600">Scan ID: {scan?.id.slice(0, 8)}</span>
          </div>
        </section>

        {/* ========================================================================= */}
        {/* SECTION 6 — DETAILED SECURITY FINDINGS */}
        {/* ========================================================================= */}
        <section id="detailed-findings" aria-labelledby="findings-title" className="space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h2 id="findings-title" className="text-xl font-extrabold text-[#071426] tracking-tight">
                Detailed Security Findings
              </h2>
              <p className="text-xs text-slate-600 mt-0.5">
                Detailed finding cards with plain-English summaries, why it matters, recommended actions, and progressive technical evidence.
              </p>
            </div>
            {issueCount > 0 && (
              <span className="text-xs font-bold text-amber-800 bg-amber-50 px-3 py-1 rounded-full border border-amber-200 self-start sm:self-auto">
                {issueCount} items need attention
              </span>
            )}
          </div>

          {/* Unlocked Findings List or Honest Empty State */}
          {unlockedFindings.length > 0 ? (
            <div className="space-y-3.5">
              {unlockedFindings.map((check) => (
                <FindingCard
                  key={check.id}
                  check={check}
                  domain={targetDomain}
                  defaultExpanded={check.status !== "pass"}
                  anchorId={`finding-${check.id}`}
                />
              ))}
            </div>
          ) : (
            lockedFindings.length === 0 && (
              <div className="bg-white rounded-2xl p-6 sm:p-8 border border-slate-200 text-center space-y-2 shadow-2xs">
                <div className="w-11 h-11 rounded-xl bg-emerald-50 text-emerald-700 border border-emerald-200 flex items-center justify-center mx-auto">
                  <ShieldCheck className="w-5 h-5" aria-hidden="true" />
                </div>
                <h3 className="text-base font-bold text-[#071426]">
                  No security findings returned for this scan
                </h3>
                <p className="text-xs text-slate-600 max-w-lg mx-auto leading-relaxed">
                  No actionable passive configuration issues were reported in this assessment snapshot. Periodic monitoring is still recommended because certificates, headers, and DNS records can change over time.
                </p>
              </div>
            )
          )}

          {/* Locked Findings (Only Rendered for Free & Anonymous Viewers) */}
          {lockedFindings.length > 0 && (
            <div className="space-y-4 pt-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-base font-bold text-slate-900">
                    Additional Security Findings ({lockedFindings.length})
                  </h3>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Upgrade to view complete finding evidence, server response records, and step-by-step remediation commands.
                  </p>
                </div>
                <span className="text-xs font-bold text-sky-700 bg-sky-50 px-2.5 py-1 rounded-full border border-sky-200">
                  🔒 Premium Findings
                </span>
              </div>

              <div className="space-y-3">
                {lockedFindings.map((item, idx) => (
                  <LockedFindingCard
                    key={item.id || idx}
                    check={item}
                    index={idx + 4}
                    onUnlock={() => openUpgrade("locked_findings")}
                  />
                ))}
              </div>
            </div>
          )}
        </section>

        {/* ========================================================================= */}
        {/* SECTION 7 — ASSESSMENT METHODOLOGY & DISCLAIMER */}
        {/* ========================================================================= */}
        <section
          aria-label="Assessment Methodology"
          className="bg-white rounded-2xl p-5 sm:p-6 border border-slate-200 text-xs text-slate-600 space-y-2 shadow-2xs"
        >
          <div className="flex items-center gap-2 font-bold text-[#071426] text-sm">
            <ShieldCheck className="w-4 h-4 text-[#0B5ED7]" aria-hidden="true" />
            <span>SiteSecura Assessment Methodology</span>
          </div>
          <p className="leading-relaxed">
            SiteSecura performs passive, non-destructive defensive checks using publicly observable website responses, headers, SSL/TLS certificate chains, DNS records, cookies, and related perimeter signals. No intrusive penetration testing, exploitation payloads, or server modifications are executed.
          </p>
          <p className="text-[11px] text-slate-600 pt-1.5 border-t border-slate-100">
            Security scores reflect verified defensive posture at the time of evaluation and do not guarantee immunity from unknown or zero-day vulnerabilities.
          </p>
        </section>

        {/* ========================================================================= */}
        {/* SECTION 8 — REUSABLE ENTITLEMENT-AWARE REPORT CONVERSION SECTION */}
        {/* Basic / Pro / Agency / Admin => RETURNS NULL (Zero Sales Blocks) */}
        {/* Free => ONE Continuous Monitoring Upgrade Card */}
        {/* Anonymous => ONE Polished Final CTA Card */}
        {/* ========================================================================= */}
        <ReportConversionSection
          plan={plan}
          isAuthenticated={isAuthenticated}
          authLoading={authLoading}
          onUpgrade={openUpgrade}
          domain={targetDomain}
          scanId={scan?.id}
        />
      </main>

      <Footer />

      {/* Reusable Contextual Upgrade Modal */}
      <UpgradeModal
        isOpen={upgradeModalOpen}
        onClose={() => setUpgradeModalOpen(false)}
        contextType={upgradeModalContext}
      />

      {/* Guest-to-Registered User Conversion Modal (Part E) */}
      <GuestConversionModal
        isOpen={guestModalOpen}
        onClose={handleCloseGuestModal}
        scanId={scan?.id || scanId}
        domain={targetDomain}
      />
    </div>
  );
}
