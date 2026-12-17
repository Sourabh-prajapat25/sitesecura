"use client";

import React, { useEffect, useId, useMemo, useRef, useState } from "react";
import type {
  AiAdvisoryRole,
  AiChatOutput,
  AiNormalizedError,
  AiStatusResponse,
  AiUsageResponse,
  ExplainFindingOutput,
  FixGuideOutput,
  Scan,
  ScanCheck,
  SecurityPlanOutput,
  SubscriptionPlan,
} from "@/types";
import { api } from "@/lib/api";
import { canAccessAiAdvisor } from "@/lib/entitlements";
import {
  ADVISORY_ROLE_OPTIONS,
  TARGET_ENVIRONMENT_OPTIONS,
  buildAiClientCacheKey,
  formatFindingReferenceLabel,
  getGroundingBadgeMeta,
  isScanEligibleForAi,
  parseAiApiError,
} from "@/lib/aiAdvisor";
import { MarkdownRenderer } from "@/components/MarkdownRenderer";
import {
  AiErrorAlert,
  AiStackMetadataBadges,
  prefersReducedMotion,
  useModalDialogFocus,
  useRetryCountdown,
} from "@/components/security-checks/AiAdvisorCommon";
import {
  X,
  Sparkles,
  Bot,
  Lock,
  ArrowRight,
  ShieldCheck,
  Copy,
  Check,
  CheckCircle2,
  AlertTriangle,
  Lightbulb,
  Send,
  Loader2,
  RefreshCw,
  Terminal,
  FileText,
  ListOrdered,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  Clock,
  Layers,
} from "lucide-react";

export type AdvisorTab = "explain" | "fix" | "plan" | "chat";

interface CachedEntry<T> {
  data: T;
  cached: boolean;
}

interface ChatMessageEntry {
  role: "user" | "assistant";
  content: string;
  structured?: AiChatOutput | null;
  cached?: boolean;
}

interface AiSecurityAdvisorDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  scan: Scan | null;
  check?: ScanCheck | null;
  domain?: string;
  plan?: SubscriptionPlan | string;
  initialTab?: AdvisorTab;
  onUpgrade: () => void;
  onTriggerVerificationScan?: () => void;
}

export function AiSecurityAdvisorDrawer({
  isOpen,
  onClose,
  scan,
  check: initialCheck,
  domain,
  plan = "free",
  initialTab = "explain",
  onUpgrade,
  onTriggerVerificationScan,
}: AiSecurityAdvisorDrawerProps) {
  const titleId = useId();
  const findingSelectId = useId();
  const roleSelectId = useId();
  const envSelectId = useId();
  const chatInputId = useId();

  const [activeTab, setActiveTab] = useState<AdvisorTab>(initialTab);
  const [selectedCheck, setSelectedCheck] = useState<ScanCheck | null>(initialCheck || null);
  const [advisoryRole, setAdvisoryRole] = useState<AiAdvisoryRole>("standard");
  const [targetEnv, setTargetEnv] = useState<string>("");

  // Per-tab loading & error states so failure on one tab does not break other tabs
  const [loadingTab, setLoadingTab] = useState<Record<"explain" | "fix" | "plan", boolean>>({
    explain: false,
    fix: false,
    plan: false,
  });
  const [tabErrors, setTabErrors] = useState<
    Record<"explain" | "fix" | "plan" | "chat", AiNormalizedError | null>
  >({
    explain: null,
    fix: null,
    plan: null,
    chat: null,
  });

  // Scoped response caches keyed by scan + check + feature + role + targetEnv
  const [explainCache, setExplainCache] = useState<Record<string, CachedEntry<ExplainFindingOutput>>>({});
  const [fixCache, setFixCache] = useState<Record<string, CachedEntry<FixGuideOutput>>>({});
  const [planCache, setPlanCache] = useState<Record<string, CachedEntry<SecurityPlanOutput>>>({});
  const [expandedGroupKeys, setExpandedGroupKeys] = useState<Record<string, boolean>>({});

  // Interactive chat state scoped to current scan
  const [messages, setMessages] = useState<ChatMessageEntry[]>([]);
  const [chatInput, setChatInput] = useState("");
  const [chatLoading, setChatLoading] = useState(false);
  const [lastFailedChatQuery, setLastFailedChatQuery] = useState<string | null>(null);

  // Backend availability & usage telemetry
  const [usage, setUsage] = useState<AiUsageResponse | null>(null);
  const [aiStatus, setAiStatus] = useState<AiStatusResponse | null>(null);
  const [copiedIndex, setCopiedIndex] = useState<number | null>(null);

  // Refs for lifecycle safety, focus management & stale-response prevention
  const isMountedRef = useRef(true);
  const dialogRef = useRef<HTMLDivElement>(null);
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const chatBottomRef = useRef<HTMLDivElement>(null);
  const abortControllersRef = useRef<Record<AdvisorTab, AbortController | null>>({
    explain: null,
    fix: null,
    plan: null,
    chat: null,
  });
  const reqSeqRef = useRef<Record<AdvisorTab, number>>({
    explain: 0,
    fix: 0,
    plan: 0,
    chat: 0,
  });

  const isEntitled = canAccessAiAdvisor(plan);
  const scanEligibility = isScanEligibleForAi(scan);

  const checksById = useMemo(() => {
    const map = new Map<string, ScanCheck>();
    for (const c of scan?.checks || []) {
      map.set(c.id.toLowerCase(), c);
    }
    return map;
  }, [scan?.checks]);

  const activeError = tabErrors[activeTab];
  const cooldownRemaining = useRetryCountdown(activeError);

  const explainKey =
    scan && selectedCheck
      ? buildAiClientCacheKey({
          scanId: scan.id,
          feature: "explain",
          checkId: selectedCheck.id,
          role: advisoryRole,
        })
      : "";
  const fixKey =
    scan && selectedCheck
      ? buildAiClientCacheKey({
          scanId: scan.id,
          feature: "fix_guide",
          checkId: selectedCheck.id,
          role: advisoryRole,
          targetEnv,
        })
      : "";
  const planKey = scan
    ? buildAiClientCacheKey({
        scanId: scan.id,
        feature: "security_plan",
        role: advisoryRole,
      })
    : "";

  const currentExplanation = explainKey ? explainCache[explainKey] || null : null;
  const currentFixGuide = fixKey ? fixCache[fixKey] || null : null;
  const currentSecurityPlan = planKey ? planCache[planKey] || null : null;

  const serviceUnavailableNotice =
    aiStatus && (!aiStatus.enabled || !aiStatus.available)
      ? !aiStatus.enabled
        ? "AI Security Advisor is currently disabled for this environment."
        : "AI Security Advisor is temporarily unavailable. Deterministic scan results remain accessible."
      : null;

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
      (Object.keys(abortControllersRef.current) as AdvisorTab[]).forEach((k) => {
        abortControllersRef.current[k]?.abort();
        abortControllersRef.current[k] = null;
      });
    };
  }, []);

  // Abort active requests & reset conversation/errors when scan or domain changes
  useEffect(() => {
    (Object.keys(abortControllersRef.current) as AdvisorTab[]).forEach((k) => {
      abortControllersRef.current[k]?.abort();
      abortControllersRef.current[k] = null;
      reqSeqRef.current[k] += 1;
    });
    setLoadingTab({ explain: false, fix: false, plan: false });
    setTabErrors({ explain: null, fix: null, plan: null, chat: null });
    setMessages([]);
    setChatInput("");
    setChatLoading(false);
    setLastFailedChatQuery(null);
    setExpandedGroupKeys({});
  }, [scan?.id, domain]);

  // Abort active requests & clear stale per-context errors when finding selection changes
  useEffect(() => {
    abortControllersRef.current.explain?.abort();
    abortControllersRef.current.explain = null;
    abortControllersRef.current.fix?.abort();
    abortControllersRef.current.fix = null;
    reqSeqRef.current.explain += 1;
    reqSeqRef.current.fix += 1;
    setLoadingTab((p) => ({ ...p, explain: false, fix: false }));
    setTabErrors((p) => ({ ...p, explain: null, fix: null }));
  }, [selectedCheck?.id]);

  // Abort active requests & clear stale role-scoped errors when advisoryRole changes
  useEffect(() => {
    (["explain", "fix", "plan"] as const).forEach((k) => {
      abortControllersRef.current[k]?.abort();
      abortControllersRef.current[k] = null;
      reqSeqRef.current[k] += 1;
    });
    setLoadingTab({ explain: false, fix: false, plan: false });
    setTabErrors((p) => ({ ...p, explain: null, fix: null, plan: null }));
  }, [advisoryRole]);

  // Abort active fix guide request & clear stale error when targetEnv changes
  useEffect(() => {
    abortControllersRef.current.fix?.abort();
    abortControllersRef.current.fix = null;
    reqSeqRef.current.fix += 1;
    setLoadingTab((p) => ({ ...p, fix: false }));
    setTabErrors((p) => ({ ...p, fix: null }));
  }, [targetEnv]);

  // Keep selected check synchronized strictly with the active scan
  useEffect(() => {
    if (initialCheck && (!scan?.checks || scan.checks.some((c) => c.id === initialCheck.id))) {
      setSelectedCheck(initialCheck);
      return;
    }
    if (scan?.checks && scan.checks.length > 0) {
      setSelectedCheck((prev) => {
        if (prev && scan.checks?.some((c) => c.id === prev.id)) {
          return prev;
        }
        return (
          scan.checks!.find((c) => (c.severity || "").toLowerCase() === "critical") ||
          scan.checks!.find((c) => (c.severity || "").toLowerCase() === "high") ||
          scan.checks!.find((c) => (c.status || "").toLowerCase() === "fail") ||
          scan.checks!.find((c) => (c.status || "").toLowerCase() === "warning") ||
          scan.checks!.find((c) => c.status !== "pass") ||
          scan.checks![0]
        );
      });
    } else {
      setSelectedCheck(null);
    }
  }, [initialCheck, scan]);

  useEffect(() => {
    if (initialTab) {
      setActiveTab(initialTab);
    }
  }, [initialTab, isOpen]);

  useModalDialogFocus({
    isOpen,
    onClose,
    dialogRef,
    initialFocusRef: closeButtonRef,
  });

  // Abort active AI requests only when the drawer closes (never on parent re-renders)
  useEffect(() => {
    if (isOpen) return;
    (Object.keys(abortControllersRef.current) as AdvisorTab[]).forEach((k) => {
      abortControllersRef.current[k]?.abort();
      abortControllersRef.current[k] = null;
      reqSeqRef.current[k] += 1;
    });
    setLoadingTab({ explain: false, fix: false, plan: false });
    setChatLoading(false);
  }, [isOpen]);

  // Load AI status & quota usage when opened and entitled
  useEffect(() => {
    if (!isOpen || !isEntitled) return;
    const ctrl = new AbortController();
    api
      .getAiStatus(ctrl.signal)
      .then((s) => {
        if (isMountedRef.current) setAiStatus(s);
      })
      .catch(() => {});
    api
      .getAiUsage(ctrl.signal)
      .then((u) => {
        if (isMountedRef.current) setUsage(u);
      })
      .catch(() => {});
    return () => ctrl.abort();
  }, [isOpen, isEntitled, scan?.id]);

  // Auto-fetch active tab result if missing from scoped client cache and eligible
  useEffect(() => {
    if (!isOpen || !isEntitled || !scanEligibility.eligible || serviceUnavailableNotice) return;

    if (activeTab === "explain" && selectedCheck && !currentExplanation && !loadingTab.explain && !tabErrors.explain) {
      void fetchExplanation();
    } else if (activeTab === "fix" && selectedCheck && !currentFixGuide && !loadingTab.fix && !tabErrors.fix) {
      void fetchFixGuide();
    } else if (activeTab === "plan" && !currentSecurityPlan && !loadingTab.plan && !tabErrors.plan) {
      void fetchSecurityPlan();
    }
  }, [
    isOpen,
    isEntitled,
    scanEligibility.eligible,
    serviceUnavailableNotice,
    activeTab,
    selectedCheck?.id,
    advisoryRole,
    targetEnv,
    currentExplanation,
    currentFixGuide,
    currentSecurityPlan,
  ]);

  useEffect(() => {
    chatBottomRef.current?.scrollIntoView({ behavior: prefersReducedMotion() ? "auto" : "smooth" });
  }, [messages, chatLoading]);

  const refreshUsage = () => {
    api
      .getAiUsage()
      .then((u) => {
        if (isMountedRef.current) setUsage(u);
      })
      .catch(() => {});
  };

  const syncQuotaErrorUsage = (normalized: AiNormalizedError) => {
    if (normalized.code !== "AI_QUOTA_EXCEEDED") return;
    if (typeof normalized.quotaUsed === "number" && typeof normalized.quotaLimit === "number") {
      setUsage((prev) => ({
        plan: prev?.plan || String(plan || "pro").toLowerCase(),
        used: normalized.quotaUsed!,
        limit: normalized.quotaLimit!,
        remaining: Math.max(0, normalized.quotaLimit! - normalized.quotaUsed!),
        reset_at: normalized.quotaResetAt || prev?.reset_at || "",
      }));
    } else {
      refreshUsage();
    }
  };

  const startTabRequest = (tab: AdvisorTab): { controller: AbortController; seq: number } => {
    abortControllersRef.current[tab]?.abort();
    const controller = new AbortController();
    abortControllersRef.current[tab] = controller;
    const seq = ++reqSeqRef.current[tab];
    return { controller, seq };
  };

  const fetchExplanation = async (forceRefresh = false) => {
    if (!scan || !selectedCheck || !scanEligibility.eligible || serviceUnavailableNotice) return;
    if (loadingTab.explain) return;
    if (!forceRefresh && explainKey && explainCache[explainKey]) return;

    const { controller, seq } = startTabRequest("explain");
    const targetKey = buildAiClientCacheKey({
      scanId: scan.id,
      feature: "explain",
      checkId: selectedCheck.id,
      role: advisoryRole,
    });

    setLoadingTab((p) => ({ ...p, explain: true }));
    setTabErrors((p) => ({ ...p, explain: null }));

    try {
      const res = await api.explainFinding(scan.id, selectedCheck.id, advisoryRole, controller.signal);
      if (!isMountedRef.current || reqSeqRef.current.explain !== seq || !res.structured_data) return;
      setExplainCache((p) => ({
        ...p,
        [targetKey]: { data: res.structured_data!, cached: res.cached },
      }));
      if (!res.cached) refreshUsage();
    } catch (err: unknown) {
      const normalized = parseAiApiError({ networkError: err });
      if (normalized.code === "ABORTED" || !isMountedRef.current || reqSeqRef.current.explain !== seq) return;
      syncQuotaErrorUsage(normalized);
      setTabErrors((p) => ({ ...p, explain: normalized }));
    } finally {
      if (isMountedRef.current && reqSeqRef.current.explain === seq) {
        setLoadingTab((p) => ({ ...p, explain: false }));
      }
    }
  };

  const fetchFixGuide = async (forceRefresh = false) => {
    if (!scan || !selectedCheck || !scanEligibility.eligible || serviceUnavailableNotice) return;
    if (loadingTab.fix) return;
    if (!forceRefresh && fixKey && fixCache[fixKey]) return;

    const { controller, seq } = startTabRequest("fix");
    const targetKey = buildAiClientCacheKey({
      scanId: scan.id,
      feature: "fix_guide",
      checkId: selectedCheck.id,
      role: advisoryRole,
      targetEnv,
    });

    setLoadingTab((p) => ({ ...p, fix: true }));
    setTabErrors((p) => ({ ...p, fix: null }));

    try {
      const res = await api.generateFixGuide(
        scan.id,
        selectedCheck.id,
        targetEnv || undefined,
        advisoryRole === "standard" ? undefined : advisoryRole,
        controller.signal
      );
      if (!isMountedRef.current || reqSeqRef.current.fix !== seq || !res.structured_data) return;
      setFixCache((p) => ({
        ...p,
        [targetKey]: { data: res.structured_data!, cached: res.cached },
      }));
      if (!res.cached) refreshUsage();
    } catch (err: unknown) {
      const normalized = parseAiApiError({ networkError: err });
      if (normalized.code === "ABORTED" || !isMountedRef.current || reqSeqRef.current.fix !== seq) return;
      syncQuotaErrorUsage(normalized);
      setTabErrors((p) => ({ ...p, fix: normalized }));
    } finally {
      if (isMountedRef.current && reqSeqRef.current.fix === seq) {
        setLoadingTab((p) => ({ ...p, fix: false }));
      }
    }
  };

  const fetchSecurityPlan = async (forceRefresh = false) => {
    if (!scan || !scanEligibility.eligible || serviceUnavailableNotice) return;
    if (loadingTab.plan) return;
    if (!forceRefresh && planKey && planCache[planKey]) return;

    const { controller, seq } = startTabRequest("plan");
    const targetKey = buildAiClientCacheKey({
      scanId: scan.id,
      feature: "security_plan",
      role: advisoryRole,
    });

    setLoadingTab((p) => ({ ...p, plan: true }));
    setTabErrors((p) => ({ ...p, plan: null }));

    try {
      const res = await api.getSecurityPlan(
        scan.id,
        advisoryRole === "standard" ? undefined : advisoryRole,
        controller.signal
      );
      if (!isMountedRef.current || reqSeqRef.current.plan !== seq || !res.structured_data) return;
      setPlanCache((p) => ({
        ...p,
        [targetKey]: { data: res.structured_data!, cached: res.cached },
      }));
      if (!res.cached) refreshUsage();
    } catch (err: unknown) {
      const normalized = parseAiApiError({ networkError: err });
      if (normalized.code === "ABORTED" || !isMountedRef.current || reqSeqRef.current.plan !== seq) return;
      syncQuotaErrorUsage(normalized);
      setTabErrors((p) => ({ ...p, plan: normalized }));
    } finally {
      if (isMountedRef.current && reqSeqRef.current.plan === seq) {
        setLoadingTab((p) => ({ ...p, plan: false }));
      }
    }
  };

  const handleSendChat = async (textToSend?: string, isRetryAttempt = false) => {
    const query = (textToSend || chatInput).trim();
    if (!query || !scan || !scanEligibility.eligible || chatLoading || serviceUnavailableNotice) return;

    const priorMessages = isRetryAttempt ? messages : [...messages, { role: "user" as const, content: query }];
    const historySource = isRetryAttempt ? messages.slice(0, -1) : messages;
    const historyPayload = historySource.slice(-6).map((m) => ({ role: m.role, content: m.content }));
    if (!isRetryAttempt) {
      setMessages(priorMessages);
      setChatInput("");
    }
    setLastFailedChatQuery(null);
    setChatLoading(true);
    setTabErrors((p) => ({ ...p, chat: null }));

    const { controller, seq } = startTabRequest("chat");

    try {
      const res = await api.chatWithAdvisor(
        scan.id,
        query,
        historyPayload,
        advisoryRole === "standard" ? undefined : advisoryRole,
        controller.signal
      );
      if (!isMountedRef.current || reqSeqRef.current.chat !== seq) return;
      const answerText = res.structured_data?.answer || res.content;
      setMessages([
        ...priorMessages,
        {
          role: "assistant",
          content: answerText,
          structured: res.structured_data,
          cached: res.cached,
        },
      ]);
      refreshUsage();
    } catch (err: unknown) {
      const normalized = parseAiApiError({ networkError: err });
      if (normalized.code === "ABORTED" || !isMountedRef.current || reqSeqRef.current.chat !== seq) return;
      syncQuotaErrorUsage(normalized);
      setLastFailedChatQuery(query);
      setTabErrors((p) => ({ ...p, chat: normalized }));
    } finally {
      if (isMountedRef.current && reqSeqRef.current.chat === seq) {
        setChatLoading(false);
      }
    }
  };

  const handleCopy = async (text: string, idx: number) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedIndex(idx);
      window.setTimeout(() => {
        if (isMountedRef.current) setCopiedIndex(null);
      }, 2000);
    } catch {
      // Ignore clipboard API failure
    }
  };

  const formatFindingLabel = (fid: string): string => {
    const matched = checksById.get((fid || "").trim().toLowerCase());
    if (matched) return matched.title;
    return formatFindingReferenceLabel(fid, scan?.checks);
  };

  if (!isOpen) return null;

  const tabs: Array<{ id: AdvisorTab; label: string; icon: React.ComponentType<{ className?: string }> }> = [
    { id: "explain", label: "Explain Finding", icon: FileText },
    { id: "fix", label: "AI Fix Guide", icon: Terminal },
    { id: "plan", label: "Security Plan", icon: ListOrdered },
    { id: "chat", label: "Ask Advisor", icon: Bot },
  ];

  const activeTabLoading =
    activeTab === "explain"
      ? loadingTab.explain
      : activeTab === "fix"
      ? loadingTab.fix
      : activeTab === "plan"
      ? loadingTab.plan
      : chatLoading;

  return (
    <div
      className="fixed inset-0 z-50 overflow-hidden bg-slate-900/60 backdrop-blur-xs transition-opacity motion-reduce:transition-none"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="absolute inset-y-0 right-0 max-w-full flex pl-0 sm:pl-10">
        <div
          ref={dialogRef}
          role="dialog"
          aria-modal="true"
          aria-labelledby={titleId}
          tabIndex={-1}
          className="w-screen sm:max-w-2xl bg-white dark:bg-[#111C2E] shadow-2xl border-l border-slate-200 dark:border-slate-800 flex flex-col max-h-screen focus:outline-none"
        >
          {/* HEADER */}
          <div className="p-4 sm:p-5 border-b border-slate-200/80 dark:border-slate-800 bg-slate-900 text-white flex items-center justify-between gap-3 shrink-0">
            <div className="flex items-center gap-3 min-w-0">
              <div className="w-9 h-9 sm:w-10 sm:h-10 rounded-xl bg-gradient-to-br from-sky-500 to-indigo-600 text-white flex items-center justify-center shadow-md shrink-0">
                <Sparkles className="w-5 h-5 text-sky-200" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 id={titleId} className="text-sm sm:text-base font-bold text-white">
                    Security Advisor
                  </h2>
                  <span className="text-[10px] font-extrabold uppercase px-2 py-0.5 rounded-full bg-sky-500/20 text-sky-300 border border-sky-400/30">
                    Defensive AI
                  </span>
                </div>
                <p className="text-xs text-slate-300 mt-0.5 flex flex-wrap items-center gap-1.5 truncate">
                  <span className="truncate">{domain || scan?.domain || "Target Website"}</span>
                  <span aria-hidden="true">•</span>
                  <span>Scanner Score: {scan?.score ?? "—"}/100</span>
                  {scan?.risk_level && (
                    <>
                      <span aria-hidden="true">•</span>
                      <span>{scan.risk_level}</span>
                    </>
                  )}
                </p>
              </div>
            </div>

            <button
              ref={closeButtonRef}
              type="button"
              onClick={onClose}
              aria-label="Close Security Advisor"
              className="p-2 rounded-lg text-slate-300 hover:text-white hover:bg-slate-800 transition-colors focus:outline-none focus:ring-2 focus:ring-sky-400 shrink-0"
            >
              <X className="w-5 h-5" aria-hidden="true" />
            </button>
          </div>

          {/* TAB NAVIGATION */}
          <div className="border-b border-slate-200 dark:border-slate-800 bg-slate-50/80 dark:bg-slate-900/60 px-3 sm:px-5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-1.5 sm:gap-2 shrink-0">
            <div
              role="tablist"
              aria-label="Security Advisor Views"
              onKeyDown={(e) => {
                const idx = tabs.findIndex((t) => t.id === activeTab);
                if (idx === -1) return;
                let nextIdx: number | null = null;
                if (e.key === "ArrowRight") nextIdx = (idx + 1) % tabs.length;
                else if (e.key === "ArrowLeft") nextIdx = (idx - 1 + tabs.length) % tabs.length;
                else if (e.key === "Home") nextIdx = 0;
                else if (e.key === "End") nextIdx = tabs.length - 1;
                if (nextIdx !== null) {
                  e.preventDefault();
                  const targetTab = tabs[nextIdx];
                  setActiveTab(targetTab.id);
                  window.document.getElementById(`advisor-tab-${targetTab.id}`)?.focus();
                }
              }}
              className="flex items-center gap-1 sm:gap-2 overflow-x-auto text-xs font-bold text-slate-600 dark:text-slate-400"
            >
              {tabs.map((tab) => {
                const Icon = tab.icon;
                const selected = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    id={`advisor-tab-${tab.id}`}
                    role="tab"
                    type="button"
                    tabIndex={selected ? 0 : -1}
                    aria-selected={selected}
                    aria-controls={`advisor-panel-${tab.id}`}
                    onClick={() => setActiveTab(tab.id)}
                    className={`py-3 px-2 sm:px-2.5 border-b-2 transition-colors shrink-0 flex items-center gap-1.5 focus:outline-none focus:ring-2 focus:ring-inset focus:ring-sky-500 ${
                      selected
                        ? "border-sky-600 dark:border-sky-500 text-sky-700 dark:text-sky-400"
                        : "border-transparent hover:text-slate-900 dark:hover:text-white"
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>{tab.label}</span>
                  </button>
                );
              })}
            </div>

            {isEntitled && usage && (
              <div
                data-testid="ai-usage-pill"
                className="inline-flex items-center gap-1.5 self-start sm:self-auto mb-2 sm:mb-0 text-[11px] font-bold text-slate-600 dark:text-slate-300 bg-white dark:bg-slate-800 px-2.5 py-1 rounded-full border border-slate-200 dark:border-slate-700 shrink-0"
                title={`Monthly quota: ${usage.used} used of ${usage.limit}`}
              >
                <Sparkles className="w-3 h-3 text-sky-500" aria-hidden="true" />
                <span>
                  {usage.remaining} / {usage.limit} left
                </span>
              </div>
            )}
          </div>

          {/* BODY */}
          <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
            {!isEntitled ? (
              /* LOCKED VALUE PROPOSITION FOR FREE / BASIC */
              <div className="p-6 sm:p-8 bg-gradient-to-br from-slate-900 to-sky-950 text-white rounded-2xl border border-slate-800 space-y-5 text-center shadow-lg my-auto">
                <div className="w-14 h-14 rounded-2xl bg-white/10 text-sky-300 flex items-center justify-center mx-auto border border-white/15">
                  <Lock className="w-7 h-7" aria-hidden="true" />
                </div>
                <div className="space-y-2">
                  <h3 className="text-lg font-bold text-white">AI Security Advisor is a Pro Feature</h3>
                  <p className="text-xs text-slate-300 max-w-md mx-auto leading-relaxed">
                    Transform complex security scan findings into role-scoped explanations, stack-aware remediation steps, and multi-phase action plans.
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-left p-4 bg-slate-800/60 rounded-xl border border-slate-700/60 text-xs">
                  <div className="flex items-start gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" aria-hidden="true" />
                    <span className="text-slate-200">Role-scoped developer &amp; owner guidance</span>
                  </div>
                  <div className="flex items-start gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" aria-hidden="true" />
                    <span className="text-slate-200">Executive business risk breakdowns</span>
                  </div>
                  <div className="flex items-start gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" aria-hidden="true" />
                    <span className="text-slate-200">Multi-provider resilience for availability</span>
                  </div>
                  <div className="flex items-start gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" aria-hidden="true" />
                    <span className="text-slate-200">Grounded strictly in verified scan evidence</span>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    onUpgrade();
                  }}
                  className="w-full py-3 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-xs shadow-md transition-colors flex items-center justify-center gap-2 focus:outline-none focus:ring-2 focus:ring-sky-300"
                >
                  <Sparkles className="w-4 h-4" aria-hidden="true" />
                  <span>Upgrade to Pro to Unlock Advisor</span>
                  <ArrowRight className="w-4 h-4" aria-hidden="true" />
                </button>
              </div>
            ) : !scanEligibility.eligible ? (
              /* INCOMPLETE / MISSING SCAN GATE */
              <div
                role="status"
                className="p-6 bg-amber-50/80 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/60 rounded-2xl space-y-3 text-xs text-amber-950 dark:text-amber-200"
              >
                <div className="flex items-start gap-3">
                  <Clock className="w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" aria-hidden="true" />
                  <div className="space-y-1.5">
                    <h3 className="text-sm font-bold">
                      {scan ? `Scan Status: ${(scan.status || "pending").toUpperCase()}` : "No Scan Selected"}
                    </h3>
                    <p className="leading-relaxed">
                      {scanEligibility.reason}
                    </p>
                  </div>
                </div>
                {onTriggerVerificationScan && (
                  <div className="pl-8">
                    <button
                      type="button"
                      onClick={() => {
                        onClose();
                        onTriggerVerificationScan();
                      }}
                      className="px-4 py-2 rounded-xl bg-sky-700 hover:bg-sky-800 text-white font-bold text-xs transition-colors focus:outline-none focus:ring-2 focus:ring-sky-500"
                    >
                      Run New Scan
                    </button>
                  </div>
                )}
              </div>
            ) : serviceUnavailableNotice ? (
              <div
                role="alert"
                className="p-5 bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-2xl text-xs text-slate-700 dark:text-slate-200 space-y-2"
              >
                <div className="flex items-center gap-2 font-bold text-sm">
                  <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400" aria-hidden="true" />
                  <span>AI Security Advisor Unavailable</span>
                </div>
                <p className="leading-relaxed">{serviceUnavailableNotice}</p>
              </div>
            ) : (
              <>
                {/* SHARED ROLE + FINDING CONTROLS */}
                <div className="p-3.5 bg-slate-50/90 dark:bg-slate-900/50 rounded-xl border border-slate-200/80 dark:border-slate-800 space-y-3">
                  {(activeTab === "explain" || activeTab === "fix") && (scan?.checks?.length ?? 0) > 0 && (
                    <div className="space-y-1">
                      <label
                        htmlFor={findingSelectId}
                        className="text-[11px] font-bold text-slate-600 dark:text-slate-300 uppercase tracking-wider block"
                      >
                        Active Finding Target
                      </label>
                      <select
                        id={findingSelectId}
                        value={selectedCheck?.id || ""}
                        onChange={(e) => {
                          const found = (scan?.checks || []).find((c) => c.id === e.target.value);
                          if (found) setSelectedCheck(found);
                        }}
                        disabled={activeTabLoading}
                        className="w-full px-3 py-2 text-xs font-semibold rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0B1220] text-slate-800 dark:text-slate-100 focus:ring-2 focus:ring-sky-500 focus:outline-none disabled:opacity-60"
                      >
                        {(scan?.checks || []).map((c) => (
                          <option key={c.id} value={c.id}>
                            [{(c.severity || c.status || "info").toUpperCase()}] {c.title}
                          </option>
                        ))}
                      </select>
                    </div>
                  )}

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div className="space-y-1">
                      <label
                        htmlFor={roleSelectId}
                        className="text-[11px] font-bold text-slate-600 dark:text-slate-300 uppercase tracking-wider block"
                      >
                        Audience Perspective Role
                      </label>
                      <select
                        id={roleSelectId}
                        value={advisoryRole}
                        onChange={(e) => setAdvisoryRole(e.target.value as AiAdvisoryRole)}
                        disabled={activeTabLoading}
                        className="w-full px-3 py-2 text-xs font-semibold rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0B1220] text-slate-800 dark:text-slate-100 focus:ring-2 focus:ring-sky-500 focus:outline-none disabled:opacity-60"
                      >
                        {ADVISORY_ROLE_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                    </div>

                    {activeTab === "fix" && (
                      <div className="space-y-1">
                        <label
                          htmlFor={envSelectId}
                          className="text-[11px] font-bold text-slate-600 dark:text-slate-300 uppercase tracking-wider block"
                        >
                          Target Server Environment
                        </label>
                        <select
                          id={envSelectId}
                          value={targetEnv}
                          onChange={(e) => setTargetEnv(e.target.value)}
                          disabled={activeTabLoading}
                          className="w-full px-3 py-2 text-xs font-semibold rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-[#0B1220] text-slate-800 dark:text-slate-100 focus:ring-2 focus:ring-sky-500 focus:outline-none disabled:opacity-60"
                        >
                          {TARGET_ENVIRONMENT_OPTIONS.map((envOpt) => (
                            <option key={envOpt.value || "auto"} value={envOpt.value}>
                              {envOpt.label}
                            </option>
                          ))}
                        </select>
                      </div>
                    )}
                  </div>
                </div>

                {/* ACTIVE TAB ERROR BANNER */}
                {activeError && (
                  <AiErrorAlert
                    error={activeError}
                    cooldownRemaining={cooldownRemaining}
                    onUpgrade={() => {
                      onClose();
                      onUpgrade();
                    }}
                    onRetry={
                      activeTab === "explain"
                        ? () => fetchExplanation(true)
                        : activeTab === "fix"
                        ? () => fetchFixGuide(true)
                        : activeTab === "plan"
                        ? () => fetchSecurityPlan(true)
                        : activeTab === "chat" && lastFailedChatQuery
                        ? () => void handleSendChat(lastFailedChatQuery, true)
                        : undefined
                    }
                  />
                )}

                {/* TAB 1: EXPLAIN FINDING */}
                {activeTab === "explain" && (
                  <div
                    id="advisor-panel-explain"
                    role="tabpanel"
                    aria-labelledby="advisor-tab-explain"
                    className="space-y-4 text-xs"
                  >
                    {!selectedCheck ? (
                      <p className="text-slate-500 dark:text-slate-400">
                        Select a finding above to generate an explanation.
                      </p>
                    ) : loadingTab.explain ? (
                      <div className="py-14 text-center space-y-3" role="status" aria-live="polite">
                        <Loader2 className="w-8 h-8 text-sky-600 animate-spin motion-reduce:animate-none mx-auto" aria-hidden="true" />
                        <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                          Generating AI recommendations for this finding...
                        </p>
                      </div>
                    ) : currentExplanation ? (
                      <div className="space-y-4" aria-live="polite">
                        {/* Authoritative scanner status & cache badge bar */}
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex flex-wrap items-center gap-2 text-[11px]">
                            <span className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-bold border border-slate-200 dark:border-slate-700">
                              {currentExplanation.cached ? "Cached Analysis" : "New Analysis"}
                            </span>
                            {(currentExplanation.data.check_severity || selectedCheck.severity) && (
                              <span className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200 font-semibold border border-slate-200 dark:border-slate-700 uppercase">
                                Scanner Severity: {currentExplanation.data.check_severity || selectedCheck.severity}
                              </span>
                            )}
                            {currentExplanation.data.confidence && (
                              <span className="text-slate-500 dark:text-slate-400 font-medium">
                                AI Confidence: {currentExplanation.data.confidence}
                              </span>
                            )}
                          </div>

                          <button
                            type="button"
                            onClick={() => fetchExplanation(true)}
                            disabled={loadingTab.explain || cooldownRemaining > 0}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 text-[11px] font-semibold disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-sky-500"
                          >
                            <RefreshCw className="w-3 h-3" aria-hidden="true" />
                            <span>Refresh</span>
                          </button>
                        </div>

                        <AiStackMetadataBadges
                          implementationOwner={currentExplanation.data.implementation_owner}
                          stackApplicability={currentExplanation.data.stack_applicability}
                          detectedStackContext={currentExplanation.data.detected_stack_context}
                        />

                        {/* Summary */}
                        {currentExplanation.data.summary &&
                          currentExplanation.data.summary !== currentExplanation.data.what_we_found && (
                            <div className="p-4 bg-white dark:bg-slate-800/50 rounded-xl border border-slate-200 dark:border-slate-700 space-y-1.5">
                              <h3 className="font-bold text-slate-900 dark:text-slate-100 uppercase tracking-wider text-[11px]">
                                Summary
                              </h3>
                              <MarkdownRenderer content={currentExplanation.data.summary} variant="compact" />
                            </div>
                          )}

                        {/* What We Found */}
                        <div className="p-4 bg-slate-50 dark:bg-slate-800/40 rounded-xl border border-slate-200/80 dark:border-slate-800 space-y-1.5">
                          <h3 className="font-bold text-slate-900 dark:text-slate-100 uppercase tracking-wider text-[11px]">
                            What We Found
                          </h3>
                          <MarkdownRenderer content={currentExplanation.data.what_we_found} variant="compact" />
                        </div>

                        {/* Why It Matters */}
                        {currentExplanation.data.why_it_matters && (
                          <div className="p-4 bg-sky-50/70 dark:bg-sky-950/40 rounded-xl border border-sky-200/80 dark:border-sky-900/50 space-y-1.5">
                            <h3 className="flex items-center gap-1.5 font-bold text-sky-950 dark:text-sky-300 text-[11px] uppercase tracking-wider">
                              <Lightbulb className="w-3.5 h-3.5 text-sky-600" aria-hidden="true" />
                              <span>Why It Matters</span>
                            </h3>
                            <MarkdownRenderer content={currentExplanation.data.why_it_matters} variant="compact" />
                          </div>
                        )}

                        {/* What This Does Not Mean */}
                        <div className="p-4 bg-amber-50/60 dark:bg-amber-950/30 rounded-xl border border-amber-200/80 dark:border-amber-900/50 space-y-1.5">
                          <h3 className="flex items-center gap-1.5 font-bold text-amber-950 dark:text-amber-300 text-[11px] uppercase tracking-wider">
                            <ShieldCheck className="w-3.5 h-3.5 text-amber-600" aria-hidden="true" />
                            <span>What This Does Not Mean</span>
                          </h3>
                          <MarkdownRenderer
                            content={
                              currentExplanation.data.what_this_does_not_mean ||
                              "This finding reflects an external configuration check and does not by itself indicate a system compromise."
                            }
                            variant="compact"
                          />
                        </div>

                        {/* Recommended Next Step */}
                        {currentExplanation.data.recommended_next_step && (
                          <div className="p-4 bg-emerald-50/60 dark:bg-emerald-950/30 rounded-xl border border-emerald-200/80 dark:border-emerald-900/50 space-y-1.5">
                            <h3 className="flex items-center gap-1.5 font-bold text-emerald-950 dark:text-emerald-300 text-[11px] uppercase tracking-wider">
                              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" aria-hidden="true" />
                              <span>Recommended Next Step</span>
                            </h3>
                            <MarkdownRenderer content={currentExplanation.data.recommended_next_step} variant="compact" />
                          </div>
                        )}

                        {/* Limitations */}
                        {currentExplanation.data.limitations.length > 0 && (
                          <div className="p-3.5 bg-slate-50 dark:bg-slate-900/50 rounded-xl border border-slate-200 dark:border-slate-800 space-y-1">
                            <h4 className="font-bold text-slate-700 dark:text-slate-300 text-[11px] uppercase tracking-wider">
                              Scope &amp; Assumptions
                            </h4>
                            <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-300 text-[11px]">
                              {currentExplanation.data.limitations.map((lim, i) => (
                                <li key={i}>{lim}</li>
                              ))}
                            </ul>
                          </div>
                        )}

                        <div className="pt-1 flex items-center justify-between">
                          <button
                            type="button"
                            onClick={() => setActiveTab("fix")}
                            className="inline-flex items-center gap-1.5 px-4 py-2 bg-sky-700 hover:bg-sky-800 text-white font-bold rounded-xl text-xs shadow-xs transition-colors focus:outline-none focus:ring-2 focus:ring-sky-500"
                          >
                            <Terminal className="w-3.5 h-3.5" aria-hidden="true" />
                            <span>View AI Fix Guide</span>
                            <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
                          </button>
                        </div>
                      </div>
                    ) : (
                      <div className="py-8 text-center">
                        <button
                          type="button"
                          onClick={() => fetchExplanation(true)}
                          disabled={loadingTab.explain || cooldownRemaining > 0}
                          className="px-4 py-2 bg-sky-700 hover:bg-sky-800 text-white font-bold rounded-xl text-xs transition-colors disabled:opacity-50"
                        >
                          Generate Explanation
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {/* TAB 2: AI FIX GUIDE */}
                {activeTab === "fix" && (
                  <div
                    id="advisor-panel-fix"
                    role="tabpanel"
                    aria-labelledby="advisor-tab-fix"
                    className="space-y-4 text-xs"
                  >
                    {!selectedCheck ? (
                      <p className="text-slate-500 dark:text-slate-400">
                        Select a finding above to generate a remediation guide.
                      </p>
                    ) : loadingTab.fix ? (
                      <div className="py-14 text-center space-y-3" role="status" aria-live="polite">
                        <Loader2 className="w-8 h-8 text-sky-600 animate-spin motion-reduce:animate-none mx-auto" aria-hidden="true" />
                        <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                          Generating stack-aware remediation steps...
                        </p>
                      </div>
                    ) : currentFixGuide ? (
                      <div className="space-y-5" aria-live="polite">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-bold border border-slate-200 dark:border-slate-700">
                              {currentFixGuide.cached ? "Cached Guide" : "New Guide"}
                            </span>
                            <span className="px-2 py-0.5 rounded-full bg-sky-50 dark:bg-sky-950/60 text-sky-800 dark:text-sky-300 font-bold border border-sky-200 dark:border-sky-800">
                              Recommendation Priority: {currentFixGuide.data.priority}
                            </span>
                            {selectedCheck.severity && (
                              <span className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200 font-semibold border border-slate-200 dark:border-slate-700 uppercase">
                                Scanner Severity: {selectedCheck.severity}
                              </span>
                            )}
                          </div>

                          <button
                            type="button"
                            onClick={() => fetchFixGuide(true)}
                            disabled={loadingTab.fix || cooldownRemaining > 0}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 font-semibold disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-sky-500"
                          >
                            <RefreshCw className="w-3 h-3" aria-hidden="true" />
                            <span>Refresh</span>
                          </button>
                        </div>

                        {/* Header Box */}
                        <div className="p-4 bg-slate-900 text-white rounded-xl border border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                          <div className="min-w-0">
                            <span className="text-[10px] uppercase font-bold text-sky-400 tracking-wider">
                              Remediation Playbook {targetEnv ? `• Target: ${targetEnv}` : ""}
                            </span>
                            <h3 className="text-sm font-bold text-white mt-0.5 break-words">
                              {currentFixGuide.data.title}
                            </h3>
                            {currentFixGuide.data.issue && (
                              <p className="text-xs text-slate-300 mt-1">{currentFixGuide.data.issue}</p>
                            )}
                          </div>
                          {currentFixGuide.data.estimated_effort && (
                            <div className="sm:text-right shrink-0">
                              <span className="text-[10px] uppercase font-bold text-slate-400 block">
                                Estimated Effort
                              </span>
                              <span className="text-xs font-extrabold text-emerald-400">
                                {currentFixGuide.data.estimated_effort}
                              </span>
                            </div>
                          )}
                        </div>

                        <AiStackMetadataBadges
                          implementationOwner={currentFixGuide.data.implementation_owner}
                          stackApplicability={currentFixGuide.data.stack_applicability}
                          detectedStackContext={currentFixGuide.data.detected_stack_context}
                        />

                        {currentFixGuide.data.before_you_begin && (
                          <div className="p-3.5 bg-slate-50 dark:bg-slate-800/40 rounded-xl border border-slate-200 dark:border-slate-800 text-slate-700 dark:text-slate-300 space-y-1">
                            <h4 className="font-bold text-slate-900 dark:text-slate-100 text-[11px] uppercase tracking-wider">
                              Before You Begin
                            </h4>
                            <MarkdownRenderer content={currentFixGuide.data.before_you_begin} variant="compact" />
                          </div>
                        )}

                        {/* Numbered Steps */}
                        <div className="space-y-3">
                          <h4 className="font-bold text-slate-900 dark:text-slate-100 text-[11px] uppercase tracking-wider block">
                            Recommended Steps
                          </h4>
                          {currentFixGuide.data.steps.map((step, idx) => (
                            <div
                              key={`${step.step_number}-${idx}`}
                              className="p-4 bg-white dark:bg-slate-800/60 rounded-xl border border-slate-200/90 dark:border-slate-800 shadow-2xs space-y-2.5"
                            >
                              <div className="flex items-center gap-2">
                                <span className="w-6 h-6 rounded-full bg-sky-100 dark:bg-sky-950/80 text-sky-800 dark:text-sky-300 font-black text-xs flex items-center justify-center shrink-0">
                                  {step.step_number}
                                </span>
                                <h5 className="font-bold text-slate-900 dark:text-slate-100 text-xs break-words">
                                  {step.title}
                                </h5>
                              </div>
                              <div className="sm:pl-8">
                                <MarkdownRenderer content={step.instruction} variant="compact" />
                              </div>

                              {step.code_or_config && (
                                <div className="sm:ml-8 relative">
                                  <div className="bg-slate-900 text-slate-100 p-3.5 pr-11 rounded-xl border border-slate-800 font-mono text-xs overflow-x-auto max-w-full">
                                    <pre className="text-emerald-400 whitespace-pre-wrap break-words leading-relaxed">
                                      {step.code_or_config}
                                    </pre>
                                  </div>
                                  <button
                                    type="button"
                                    aria-label={`Copy configuration snippet for step ${step.step_number}`}
                                    onClick={() => handleCopy(step.code_or_config!, idx)}
                                    className="absolute top-2 right-2 p-1.5 rounded-lg bg-slate-800 text-slate-300 hover:text-white transition-colors focus:outline-none focus:ring-2 focus:ring-sky-400"
                                  >
                                    {copiedIndex === idx ? (
                                      <Check className="w-3.5 h-3.5 text-emerald-400" aria-hidden="true" />
                                    ) : (
                                      <Copy className="w-3.5 h-3.5" aria-hidden="true" />
                                    )}
                                  </button>
                                </div>
                              )}

                              {step.verification_tip && (
                                <p className="sm:pl-8 text-[11px] text-slate-600 dark:text-slate-300 bg-slate-50 dark:bg-slate-900/40 p-2 rounded-lg border border-slate-200/70 dark:border-slate-700/70">
                                  <strong className="text-slate-800 dark:text-slate-200">Check before rescanning: </strong>
                                  {step.verification_tip}
                                </p>
                              )}
                            </div>
                          ))}
                        </div>

                        {currentFixGuide.data.limitations.length > 0 && (
                          <div className="p-3.5 bg-slate-50 dark:bg-slate-900/50 rounded-xl border border-slate-200 dark:border-slate-800 space-y-1">
                            <h4 className="font-bold text-slate-700 dark:text-slate-300 text-[11px] uppercase tracking-wider">
                              Limitations &amp; Caveats
                            </h4>
                            <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-300 text-[11px]">
                              {currentFixGuide.data.limitations.map((lim, i) => (
                                <li key={i}>{lim}</li>
                              ))}
                            </ul>
                          </div>
                        )}

                        {/* Verification & Rescan Banner */}
                        <div className="p-4 bg-emerald-50/80 dark:bg-emerald-950/40 rounded-xl border border-emerald-200 dark:border-emerald-900/50 text-emerald-950 dark:text-emerald-200 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
                          <div className="flex items-start gap-2">
                            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" aria-hidden="true" />
                            <p className="text-xs leading-relaxed text-emerald-900 dark:text-emerald-300">
                              {currentFixGuide.data.verification ||
                                "Apply changes in staging first, then trigger a new SiteSecura scan to confirm remediation."}
                            </p>
                          </div>
                          {onTriggerVerificationScan && (
                            <button
                              type="button"
                              onClick={() => {
                                onClose();
                                onTriggerVerificationScan();
                              }}
                              className="px-3.5 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs shadow-xs transition-colors shrink-0 focus:outline-none focus:ring-2 focus:ring-emerald-400"
                            >
                              Run Verification Scan
                            </button>
                          )}
                        </div>
                      </div>
                    ) : (
                      <div className="py-8 text-center">
                        <button
                          type="button"
                          onClick={() => fetchFixGuide(true)}
                          disabled={loadingTab.fix || cooldownRemaining > 0}
                          className="px-4 py-2 bg-sky-700 hover:bg-sky-800 text-white font-bold rounded-xl text-xs transition-colors disabled:opacity-50"
                        >
                          Generate Fix Guide
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {/* TAB 3: SECURITY PLAN */}
                {activeTab === "plan" && (
                  <div
                    id="advisor-panel-plan"
                    role="tabpanel"
                    aria-labelledby="advisor-tab-plan"
                    className="space-y-4 text-xs"
                  >
                    {loadingTab.plan ? (
                      <div className="py-14 text-center space-y-3" role="status" aria-live="polite">
                        <Loader2 className="w-8 h-8 text-sky-600 animate-spin motion-reduce:animate-none mx-auto" aria-hidden="true" />
                        <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                          Synthesizing prioritized remediation roadmap...
                        </p>
                      </div>
                    ) : currentSecurityPlan ? (
                      <div className="space-y-5" aria-live="polite">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                          <span className="px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 font-bold border border-slate-200 dark:border-slate-700">
                            {currentSecurityPlan.cached ? "Cached Plan" : "New Plan"}
                          </span>

                          <button
                            type="button"
                            onClick={() => fetchSecurityPlan(true)}
                            disabled={loadingTab.plan || cooldownRemaining > 0}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 font-semibold disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-sky-500"
                          >
                            <RefreshCw className="w-3 h-3" aria-hidden="true" />
                            <span>Refresh</span>
                          </button>
                        </div>

                        <div className="p-4 bg-gradient-to-r from-sky-900 to-indigo-900 text-white rounded-xl shadow-md flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                          <div>
                            <span className="text-[10px] uppercase font-bold text-sky-300 tracking-wider">
                              Prioritized Roadmap • Scanner Score:{" "}
                              {currentSecurityPlan.data.scan_score ?? scan?.score ?? "—"}/100
                            </span>
                            <h3 className="text-sm font-bold text-white mt-0.5">
                              Security Improvement Plan
                            </h3>
                            {currentSecurityPlan.data.risk_level && (
                              <p className="text-[11px] text-sky-200 mt-0.5">
                                Authoritative Risk Level: {currentSecurityPlan.data.risk_level}
                              </p>
                            )}
                          </div>
                          {currentSecurityPlan.data.estimated_total_time && (
                            <div className="sm:text-right shrink-0">
                              <span className="text-[10px] uppercase font-bold text-slate-300 block">
                                Total Estimate
                              </span>
                              <span className="text-xs font-black text-emerald-300">
                                {currentSecurityPlan.data.estimated_total_time}
                              </span>
                            </div>
                          )}
                        </div>

                        {/* Conservative Duplicate Finding Groups (AI-A4) */}
                        {currentSecurityPlan.data.finding_groups.length > 0 && (
                          <div className="space-y-2.5">
                            <div className="flex items-center justify-between gap-2">
                              <h4 className="font-bold text-slate-900 dark:text-slate-100 text-xs uppercase tracking-wider flex items-center gap-1.5">
                                <Layers className="w-3.5 h-3.5 text-sky-600" aria-hidden="true" />
                                <span>Grouped Related Findings ({currentSecurityPlan.data.finding_groups.length})</span>
                              </h4>
                              <span className="text-[11px] text-slate-500 dark:text-slate-400">
                                Individual checks preserved
                              </span>
                            </div>

                            <div className="space-y-2">
                              {currentSecurityPlan.data.finding_groups.map((grp) => {
                                const isExpanded = Boolean(expandedGroupKeys[grp.group_key]);
                                return (
                                  <div
                                    key={grp.group_key}
                                    className="rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50/70 dark:bg-slate-800/40 p-3.5 space-y-2"
                                  >
                                    <div className="flex flex-wrap items-start justify-between gap-2">
                                      <div className="space-y-1 min-w-0">
                                        <div className="flex flex-wrap items-center gap-2">
                                          <span className="font-bold text-slate-900 dark:text-slate-100 break-words">
                                            {grp.title}
                                          </span>
                                          <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-slate-200/80 dark:bg-slate-700 text-slate-800 dark:text-slate-200">
                                            {grp.finding_ids.length} findings
                                          </span>
                                          <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-sky-50 dark:bg-sky-950/60 text-sky-800 dark:text-sky-300 border border-sky-200 dark:border-sky-800">
                                            {grp.grounding === "evidence_confirmed"
                                              ? "Evidence-confirmed group"
                                              : "Shared-remediation group"}
                                          </span>
                                        </div>
                                      </div>

                                      <button
                                        type="button"
                                        aria-expanded={isExpanded}
                                        onClick={() =>
                                          setExpandedGroupKeys((p) => ({
                                            ...p,
                                            [grp.group_key]: !isExpanded,
                                          }))
                                        }
                                        className="inline-flex items-center gap-1 text-[11px] font-bold text-sky-700 dark:text-sky-400 hover:underline focus:outline-none focus:ring-2 focus:ring-sky-500 rounded px-1"
                                      >
                                        <span>{isExpanded ? "Hide references" : "View references"}</span>
                                        {isExpanded ? (
                                          <ChevronUp className="w-3.5 h-3.5" aria-hidden="true" />
                                        ) : (
                                          <ChevronDown className="w-3.5 h-3.5" aria-hidden="true" />
                                        )}
                                      </button>
                                    </div>

                                    {isExpanded && (
                                      <div className="pt-2 border-t border-slate-200/80 dark:border-slate-700/80 space-y-2 text-[11px]">
                                        {grp.shared_root_cause && (
                                          <p className="text-slate-700 dark:text-slate-300">
                                            <strong>Shared Context: </strong>
                                            {grp.shared_root_cause}
                                          </p>
                                        )}
                                        {grp.shared_remediation && (
                                          <p className="text-slate-700 dark:text-slate-300">
                                            <strong>Shared Remediation: </strong>
                                            {grp.shared_remediation}
                                          </p>
                                        )}
                                        <div>
                                          <span className="font-bold text-slate-700 dark:text-slate-200 block mb-1">
                                            Preserved Original Findings ({grp.finding_ids.length}):
                                          </span>
                                          <div className="flex flex-wrap gap-1.5">
                                            {grp.finding_ids.map((fid) => (
                                              <span
                                                key={fid}
                                                className="px-2 py-0.5 rounded bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300"
                                              >
                                                {formatFindingLabel(fid)}
                                              </span>
                                            ))}
                                          </div>
                                        </div>
                                        {grp.affected_resources.length > 0 && (
                                          <div className="text-slate-600 dark:text-slate-400 break-all">
                                            <strong>Affected Resources: </strong>
                                            {grp.affected_resources.join(", ")}
                                          </div>
                                        )}
                                      </div>
                                    )}
                                  </div>
                                );
                              })}
                            </div>
                          </div>
                        )}

                        {currentSecurityPlan.data.phases.map((phase, pIdx) => (
                          <div key={pIdx} className="space-y-2.5">
                            <h4 className="font-bold text-slate-900 dark:text-slate-100 text-xs uppercase tracking-wider flex items-center gap-1.5">
                              <span className="w-2 h-2 rounded-full bg-sky-600" aria-hidden="true" />
                              <span>{phase.phase_name}</span>
                            </h4>

                            <div className="space-y-2">
                              {phase.items.map((item, iIdx) => {
                                const groundingBadge = getGroundingBadgeMeta(item.grounding_status);
                                const linkedIds =
                                  item.affected_finding_ids.length > 0
                                    ? item.affected_finding_ids
                                    : item.finding_id
                                    ? [item.finding_id]
                                    : [];

                                return (
                                  <div
                                    key={iIdx}
                                    className="p-3.5 bg-slate-50 dark:bg-slate-800/40 rounded-xl border border-slate-200 dark:border-slate-800 space-y-2"
                                  >
                                    <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2">
                                      <div className="flex flex-wrap items-center gap-2 min-w-0">
                                        <span className="font-bold text-slate-900 dark:text-slate-100 text-xs break-words">
                                          {item.rank ? `#${item.rank} ` : ""}
                                          {item.title}
                                        </span>
                                        <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-rose-100 dark:bg-rose-950/80 text-rose-800 dark:text-rose-300 border border-rose-200 dark:border-rose-900/60">
                                          {item.grounding_status === "verified_finding"
                                            ? `Severity: ${item.severity}`
                                            : `Priority: ${item.severity}`}
                                        </span>
                                        {groundingBadge && (
                                          <span
                                            className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${groundingBadge.toneClass}`}
                                          >
                                            {groundingBadge.label}
                                          </span>
                                        )}
                                      </div>

                                      {item.estimated_effort && (
                                        <span className="text-[11px] font-bold text-slate-500 dark:text-slate-400 whitespace-nowrap">
                                          {item.estimated_effort}
                                        </span>
                                      )}
                                    </div>

                                    <MarkdownRenderer content={item.action_summary} variant="compact" />

                                    {item.impact && (
                                      <p className="text-[11px] text-slate-600 dark:text-slate-300">
                                        <strong>Expected Impact: </strong>
                                        {item.impact}
                                      </p>
                                    )}

                                    {item.exceptions_or_cautions && (
                                      <p className="text-[11px] text-amber-800 dark:text-amber-300 bg-amber-50/70 dark:bg-amber-950/30 p-2 rounded-lg border border-amber-200/70 dark:border-amber-900/50">
                                        <strong>Rollout Caution: </strong>
                                        {item.exceptions_or_cautions}
                                      </p>
                                    )}

                                    {linkedIds.length > 0 && (
                                      <div className="flex flex-wrap items-center gap-1.5 pt-1 text-[11px]">
                                        <span className="text-slate-500 dark:text-slate-400 font-semibold">
                                          Applies to ({linkedIds.length}):
                                        </span>
                                        {linkedIds.map((fid) => (
                                          <span
                                            key={fid}
                                            className="px-2 py-0.5 rounded bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300"
                                          >
                                            {formatFindingLabel(fid)}
                                          </span>
                                        ))}
                                      </div>
                                    )}
                                  </div>
                                );
                              })}
                            </div>
                          </div>
                        ))}

                        {currentSecurityPlan.data.recommended_sequence.length > 0 && (
                          <div className="p-3.5 bg-white dark:bg-slate-900/40 rounded-xl border border-slate-200 dark:border-slate-800 space-y-1.5">
                            <h4 className="font-bold text-slate-800 dark:text-slate-200 text-[11px] uppercase tracking-wider">
                              Recommended Execution Order
                            </h4>
                            <ol className="list-decimal pl-4 space-y-1 text-[11px] text-slate-600 dark:text-slate-300">
                              {currentSecurityPlan.data.recommended_sequence.map((stepText, idx) => (
                                <li key={idx}>{stepText}</li>
                              ))}
                            </ol>
                          </div>
                        )}

                        {/* Rescan note */}
                        <div className="p-3.5 bg-slate-100 dark:bg-slate-800/60 rounded-xl text-slate-600 dark:text-slate-300 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                          <p>
                            {currentSecurityPlan.data.post_remediation_advice ||
                              "Run a subsequent SiteSecura scan after applying fixes to verify resolution."}
                          </p>
                          {onTriggerVerificationScan && (
                            <button
                              type="button"
                              onClick={() => {
                                onClose();
                                onTriggerVerificationScan();
                              }}
                              className="px-3 py-1.5 bg-sky-700 hover:bg-sky-800 text-white font-bold rounded-lg text-xs transition-colors shrink-0 focus:outline-none focus:ring-2 focus:ring-sky-500"
                            >
                              Rescan Now
                            </button>
                          )}
                        </div>
                      </div>
                    ) : (
                      <div className="py-8 text-center">
                        <button
                          type="button"
                          onClick={() => fetchSecurityPlan(true)}
                          disabled={loadingTab.plan || cooldownRemaining > 0}
                          className="px-4 py-2 bg-sky-700 hover:bg-sky-800 text-white font-bold rounded-xl text-xs transition-colors disabled:opacity-50"
                        >
                          Generate Security Plan
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {/* TAB 4: INTERACTIVE CHAT */}
                {activeTab === "chat" && (
                  <div
                    id="advisor-panel-chat"
                    role="tabpanel"
                    aria-labelledby="advisor-tab-chat"
                    className="flex flex-col h-[58vh] sm:h-[500px] min-h-[320px]"
                  >
                    <div
                      className="flex-1 overflow-y-auto space-y-3.5 pr-1 sm:pr-2"
                      aria-live="polite"
                    >
                      {messages.length === 0 ? (
                        <div className="py-6 sm:py-8 text-center space-y-4">
                          <div className="w-12 h-12 rounded-2xl bg-sky-50 dark:bg-sky-950/60 text-sky-600 dark:text-sky-400 flex items-center justify-center mx-auto border border-sky-100 dark:border-sky-900/50">
                            <Bot className="w-6 h-6" aria-hidden="true" />
                          </div>
                          <div>
                            <h3 className="font-bold text-slate-800 dark:text-slate-100 text-sm">
                              Ask About Your Website Security
                            </h3>
                            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-sm mx-auto">
                              Ask role-scoped questions about your completed scan score, verified findings, or remediation trade-offs.
                            </p>
                          </div>

                          <div className="pt-2 flex flex-wrap gap-2 justify-center max-w-md mx-auto">
                            {[
                              "What is lowering my score?",
                              "What should I fix first?",
                              "Explain my highest priority issue.",
                              "How can I improve my DNS security?",
                            ].map((q, idx) => (
                              <button
                                key={idx}
                                type="button"
                                disabled={chatLoading || cooldownRemaining > 0}
                                onClick={() => handleSendChat(q)}
                                className="px-3 py-1.5 rounded-full bg-slate-100 dark:bg-slate-800/80 hover:bg-sky-50 dark:hover:bg-sky-950/60 hover:border-sky-200 dark:hover:border-sky-800 text-slate-700 dark:text-slate-300 hover:text-sky-800 dark:hover:text-sky-300 font-semibold text-xs border border-slate-200/80 dark:border-slate-700 transition-colors text-left disabled:opacity-50"
                              >
                                {q}
                              </button>
                            ))}
                          </div>
                        </div>
                      ) : (
                        messages.map((m, idx) => (
                          <div
                            key={idx}
                            className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}
                          >
                            <div
                              className={`max-w-[92%] sm:max-w-[85%] rounded-2xl px-4 py-3 text-xs leading-relaxed space-y-2.5 ${
                                m.role === "user"
                                  ? "bg-sky-700 text-white font-medium rounded-br-xs"
                                  : "bg-slate-100 dark:bg-slate-800 text-slate-900 dark:text-slate-100 border border-slate-200 dark:border-slate-700 rounded-bl-xs"
                              }`}
                            >
                              {m.role === "user" ? (
                                <p className="whitespace-pre-wrap break-words">{m.content}</p>
                              ) : (
                                <>
                                  <MarkdownRenderer content={m.content} variant="compact" />

                                  {m.structured && m.structured.referenced_findings.length > 0 && (
                                    <div className="pt-2 border-t border-slate-200 dark:border-slate-700 flex flex-wrap gap-1.5 text-[11px]">
                                      <span className="font-bold text-slate-600 dark:text-slate-300">
                                        Referenced Findings:
                                      </span>
                                      {m.structured.referenced_findings.map((fid, fIdx) => (
                                        <span
                                          key={`${fid}-${fIdx}`}
                                          className="px-2 py-0.5 rounded bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                                        >
                                          {formatFindingLabel(fid)}
                                        </span>
                                      ))}
                                    </div>
                                  )}

                                  {m.structured && m.structured.recommended_actions.length > 0 && (
                                    <div className="pt-1 text-[11px]">
                                      <span className="font-bold text-slate-700 dark:text-slate-200 block mb-1">
                                        Suggested Actions:
                                      </span>
                                      <ul className="list-disc pl-4 space-y-0.5">
                                        {m.structured.recommended_actions.map((act, aIdx) => (
                                          <li key={aIdx}>{act}</li>
                                        ))}
                                      </ul>
                                    </div>
                                  )}

                                  {m.structured && m.structured.limitations.length > 0 && (
                                    <div className="pt-1 text-[10px] text-slate-500 dark:text-slate-400">
                                      <span>Note: {m.structured.limitations.join(" ")}</span>
                                    </div>
                                  )}
                                </>
                              )}
                            </div>
                          </div>
                        ))
                      )}

                      {chatLoading && (
                        <div className="flex items-center gap-2 text-slate-500 dark:text-slate-400 text-xs p-3" role="status">
                          <Loader2 className="w-4 h-4 animate-spin motion-reduce:animate-none text-sky-600" aria-hidden="true" />
                          <span>Generating AI recommendations for this scan...</span>
                        </div>
                      )}
                      <div ref={chatBottomRef} />
                    </div>

                    {/* Chat Input Bar */}
                    <div className="pt-3 border-t border-slate-200 dark:border-slate-800 flex items-center gap-2">
                      <label htmlFor={chatInputId} className="sr-only">
                        Ask a security question about this scan
                      </label>
                      <input
                        id={chatInputId}
                        type="text"
                        value={chatInput}
                        maxLength={2000}
                        onChange={(e) => setChatInput(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" && !e.shiftKey) {
                            e.preventDefault();
                            void handleSendChat();
                          }
                        }}
                        placeholder="Ask a security question about this scan..."
                        className="flex-1 min-w-0 px-3.5 py-2.5 text-xs rounded-xl border border-slate-300 dark:border-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-500 bg-white dark:bg-[#0B1220] text-slate-900 dark:text-white"
                        disabled={chatLoading}
                      />
                      <button
                        type="button"
                        aria-label="Send question to Security Advisor"
                        onClick={() => void handleSendChat()}
                        disabled={chatLoading || !chatInput.trim() || cooldownRemaining > 0}
                        className="p-2.5 bg-sky-700 hover:bg-sky-800 text-white rounded-xl transition-colors disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-sky-500 shrink-0"
                      >
                        <Send className="w-4 h-4" aria-hidden="true" />
                      </button>
                    </div>
                  </div>
                )}
              </>
            )}
          </div>

          {/* FOOTER */}
          <div className="p-4 border-t border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-900/60 flex flex-col-reverse sm:flex-row sm:items-center justify-between gap-2 text-xs shrink-0">
            <span className="text-[11px] text-slate-500 dark:text-slate-400 font-medium">
              Scanner score and finding severity remain authoritative and unaltered by AI.
            </span>
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 font-bold hover:bg-white dark:hover:bg-slate-800 transition-colors focus:outline-none focus:ring-2 focus:ring-sky-500 self-end sm:self-auto"
            >
              Close
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
