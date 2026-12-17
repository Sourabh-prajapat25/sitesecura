import type {
  AiAdvisoryRole,
  AiChatOutput,
  AiErrorCode,
  AiNormalizedError,
  AiResponseEnvelope,
  AiStackApplicability,
  AiGroundingStatus,
  ExplainFindingOutput,
  FixGuideOutput,
  FixGuideStep,
  PriorityActionItem,
  SecurityPlanGroupItem,
  SecurityPlanItem,
  SecurityPlanOutput,
  SecurityPlanPhase,
  SecuritySummaryOutput,
} from "../types/ai";

export interface RoleOption {
  value: AiAdvisoryRole;
  label: string;
  shortLabel: string;
  description: string;
}

export const ADVISORY_ROLE_OPTIONS: ReadonlyArray<RoleOption> = [
  {
    value: "standard",
    label: "Standard Overview",
    shortLabel: "Standard",
    description: "Balanced explanation, risk impact, and next steps.",
  },
  {
    value: "owner",
    label: "Website Owner",
    shortLabel: "Owner",
    description: "Plain-language business impact and who needs to act.",
  },
  {
    value: "developer",
    label: "Software Developer",
    shortLabel: "Developer",
    description: "App logic, code headers, and staging checks.",
  },
  {
    value: "hosting",
    label: "Hosting / Infra",
    shortLabel: "Hosting",
    description: "Web server, TLS, CDN, and reverse-proxy controls.",
  },
  {
    value: "dns",
    label: "DNS / Email Admin",
    shortLabel: "DNS / Email",
    description: "SPF, DKIM, DMARC, and DNS record enforcement.",
  },
  {
    value: "security",
    label: "Security Specialist",
    shortLabel: "Security",
    description: "Verified evidence, attack surface, and verification scope.",
  },
];

export interface TargetEnvironmentOption {
  value: string;
  label: string;
  description: string;
}

export const TARGET_ENVIRONMENT_OPTIONS: ReadonlyArray<TargetEnvironmentOption> = [
  { value: "", label: "Auto (Use Detected Stack)", description: "Adapts automatically to technologies detected during scan." },
  { value: "nginx", label: "Nginx", description: "Reverse proxy / server block directives" },
  { value: "apache", label: "Apache HTTP Server", description: ".htaccess / VirtualHost directives" },
  { value: "cloudflare", label: "Cloudflare", description: "Transform Rules / Workers / Edge TLS settings" },
  { value: "nextjs", label: "Next.js", description: "next.config.js headers / middleware" },
  { value: "express", label: "Express / Node.js", description: "Helmet / HTTP middleware headers" },
  { value: "wordpress", label: "WordPress", description: "Site hardening and server header guidance" },
  { value: "generic", label: "Generic Server", description: "Vendor-neutral configuration guidance" },
];

const TARGET_ENV_RE = /^[A-Za-z0-9][A-Za-z0-9 ._/+:-]{0,39}$/;

export function isValidTargetEnv(value?: string | null): boolean {
  if (!value) return true;
  const trimmed = value.trim();
  if (!trimmed) return true;
  return TARGET_ENV_RE.test(trimmed);
}

export function normalizeTargetEnvInput(value?: string | null): string | undefined {
  if (!value) return undefined;
  const trimmed = value.trim().replace(/\s+/g, " ");
  if (!trimmed) return undefined;
  return isValidTargetEnv(trimmed) ? trimmed : undefined;
}

export function isScanEligibleForAi(
  scan?: { id?: string; status?: string | null } | null
): { eligible: boolean; reason?: string; code?: "NO_SCAN" | "INCOMPLETE" } {
  if (!scan || !scan.id) {
    return {
      eligible: false,
      code: "NO_SCAN",
      reason: "Run a security scan before generating AI recommendations.",
    };
  }
  const normalizedStatus = (scan.status || "").trim().toLowerCase();
  if (normalizedStatus !== "completed") {
    return {
      eligible: false,
      code: "INCOMPLETE",
      reason: "Complete the security scan before generating AI recommendations.",
    };
  }
  return { eligible: true };
}

export function buildAiClientCacheKey(params: {
  scanId: string;
  feature: string;
  checkId?: string | null;
  role?: string | null;
  targetEnv?: string | null;
}): string {
  const cleanRole = (params.role || "standard").trim().toLowerCase() || "standard";
  const cleanEnv = (params.targetEnv || "default").trim().toLowerCase() || "default";
  return [
    params.scanId.trim(),
    params.feature.trim().toLowerCase(),
    (params.checkId || "").trim(),
    cleanRole,
    cleanEnv,
  ].join("::");
}

export function getApplicabilityMeta(
  applicability?: AiStackApplicability | null
): { label: string; description: string; toneClass: string } | null {
  if (!applicability) return null;
  if (applicability === "confirmed_applicable") {
    return {
      label: "Confirmed for detected stack",
      description: "Matches technologies directly observed during this security scan.",
      toneClass:
        "bg-emerald-50 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800",
    };
  }
  if (applicability === "likely_applicable") {
    return {
      label: "Likely applicable",
      description: "Aligned with inferred stack context; confirm settings before deployment.",
      toneClass:
        "bg-sky-50 dark:bg-sky-950/60 text-sky-800 dark:text-sky-300 border-sky-200 dark:border-sky-800",
    };
  }
  return {
    label: "General — confirm server stack",
    description: "No matching server technology was confirmed in scan results; adapt syntax to your environment.",
    toneClass:
      "bg-amber-50 dark:bg-amber-950/60 text-amber-800 dark:text-amber-300 border-amber-200 dark:border-amber-800",
  };
}

export function getGroundingBadgeMeta(
  status?: AiGroundingStatus | null
): { label: string; toneClass: string } | null {
  if (!status) return null;
  if (status === "verified_finding") {
    return {
      label: "Verified scan finding",
      toneClass:
        "bg-sky-50 dark:bg-sky-950/60 text-sky-800 dark:text-sky-300 border-sky-200 dark:border-sky-800",
    };
  }
  return {
    label: "General hardening recommendation",
    toneClass:
      "bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700",
  };
}

const INTERNAL_LEAK_RE =
  /\b(groq|gemini|openai|anthropic|redis|sqlalchemy|traceback|stack trace|psycopg|asyncpg|httpx|uvicorn)\b/i;
const CREDENTIAL_PATTERN_RE =
  /(Bearer\s+\S+|AIza[0-9A-Za-z\-_]{10,}|gsk_[0-9A-Za-z\-_]{10,}|sk-[0-9A-Za-z\-_]{10,}|https?:\/\/[^:/\s]+:[^/@\s]+@)/i;

export function scrubSensitiveErrorText(raw?: string | null, fallback = ""): string {
  if (!raw || typeof raw !== "string") return fallback;
  const cleaned = raw.replace(/\s+/g, " ").trim();
  if (!cleaned) return fallback;
  if (CREDENTIAL_PATTERN_RE.test(cleaned) || INTERNAL_LEAK_RE.test(cleaned)) {
    return fallback;
  }
  return cleaned.length > 260 ? `${cleaned.slice(0, 260)}...` : cleaned;
}

export class AiApiError extends Error {
  readonly code: AiErrorCode;
  readonly httpStatus?: number;
  readonly retryAfterSeconds?: number;
  readonly retryable: boolean;
  readonly quotaUsed?: number;
  readonly quotaLimit?: number;
  readonly quotaResetAt?: string;

  constructor(normalized: AiNormalizedError) {
    super(normalized.message);
    this.name = "AiApiError";
    this.code = normalized.code;
    this.httpStatus = normalized.httpStatus;
    this.retryAfterSeconds = normalized.retryAfterSeconds;
    this.retryable = normalized.retryable;
    this.quotaUsed = normalized.quotaUsed;
    this.quotaLimit = normalized.quotaLimit;
    this.quotaResetAt = normalized.quotaResetAt;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function asString(value: unknown): string | null {
  return typeof value === "string" && value.trim() ? value.trim() : null;
}

function asNumber(value: unknown): number | undefined {
  return typeof value === "number" && Number.isFinite(value) ? value : undefined;
}

function parseBoundedRetryAfter(raw: unknown): number | undefined {
  if (typeof raw === "number" && Number.isFinite(raw) && raw > 0) {
    return Math.min(60, Math.ceil(raw));
  }
  if (typeof raw === "string") {
    const parsed = Number(raw.trim());
    if (Number.isFinite(parsed) && parsed > 0) {
      return Math.min(60, Math.ceil(parsed));
    }
  }
  return undefined;
}

const KNOWN_ERROR_CODES: ReadonlySet<string> = new Set<AiErrorCode>([
  "AI_FEATURE_DISABLED",
  "AI_FEATURE_REQUIRED",
  "AI_QUOTA_EXCEEDED",
  "SCAN_NOT_FOUND",
  "CHECK_NOT_FOUND",
  "SCAN_NOT_COMPLETED",
  "RATE_LIMITED",
  "AI_GENERATION_IN_PROGRESS",
  "AI_SERVICE_UNAVAILABLE",
  "AI_GENERATION_FAILED",
  "AUTH_REQUIRED",
  "NETWORK_ERROR",
  "ABORTED",
  "INVALID_RESPONSE",
  "UNKNOWN_ERROR",
]);

export function parseAiApiError(input: {
  status?: number;
  body?: unknown;
  retryAfterHeader?: string | null;
  networkError?: unknown;
  fallbackMessage?: string;
}): AiNormalizedError {
  if (input.networkError instanceof AiApiError) {
    return {
      code: input.networkError.code,
      message: input.networkError.message,
      httpStatus: input.networkError.httpStatus,
      retryAfterSeconds: input.networkError.retryAfterSeconds,
      retryable: input.networkError.retryable,
      quotaUsed: input.networkError.quotaUsed,
      quotaLimit: input.networkError.quotaLimit,
      quotaResetAt: input.networkError.quotaResetAt,
    };
  }

  if (input.networkError) {
    const netObj = isRecord(input.networkError) ? input.networkError : null;
    const errName = netObj ? asString(netObj.name) : null;
    const rawMsg =
      input.networkError instanceof Error
        ? input.networkError.message
        : netObj
        ? asString(netObj.message)
        : null;
    if (errName === "AbortError" || rawMsg === "Request was cancelled.") {
      return {
        code: "ABORTED",
        message: "Request was cancelled.",
        retryable: false,
      };
    }
    const safeDetail = scrubSensitiveErrorText(rawMsg, "");
    if (!input.status) {
      const hasAuthText = safeDetail.toLowerCase().includes("authentication required");
      if (hasAuthText) {
        return {
          code: "AUTH_REQUIRED",
          message: "Please sign in again to access AI Security Advisor.",
          httpStatus: 401,
          retryable: false,
        };
      }
      return {
        code: "NETWORK_ERROR",
        message:
          "We couldn't connect to the AI analysis service. Please check your connection and try again.",
        retryable: true,
      };
    }
  }

  const httpStatus = input.status;
  const body = isRecord(input.body) ? input.body : null;
  const detailObj = body && isRecord(body.detail) ? body.detail : null;
  const errObj =
    (detailObj && isRecord(detailObj.error) ? detailObj.error : null) ||
    (body && isRecord(body.error) ? body.error : null) ||
    detailObj;

  const rawCode = errObj ? asString(errObj.code) : null;
  const rawMessage =
    (errObj ? asString(errObj.message) : null) ||
    (body ? asString(body.detail) : null) ||
    input.fallbackMessage ||
    null;

  const retryAfter =
    parseBoundedRetryAfter(input.retryAfterHeader) ??
    parseBoundedRetryAfter(errObj?.retry_after);

  const code: AiErrorCode =
    rawCode && KNOWN_ERROR_CODES.has(rawCode)
      ? (rawCode as AiErrorCode)
      : httpStatus === 401
      ? "AUTH_REQUIRED"
      : httpStatus === 409
      ? "SCAN_NOT_COMPLETED"
      : httpStatus === 429
      ? "RATE_LIMITED"
      : httpStatus === 503
      ? "AI_SERVICE_UNAVAILABLE"
      : httpStatus === 500
      ? "AI_GENERATION_FAILED"
      : "UNKNOWN_ERROR";

  switch (code) {
    case "AUTH_REQUIRED":
      return {
        code,
        httpStatus: httpStatus ?? 401,
        retryable: false,
        message: "Your session has expired. Please sign in again to continue.",
      };
    case "AI_FEATURE_REQUIRED":
      return {
        code,
        httpStatus: httpStatus ?? 403,
        retryable: false,
        message:
          scrubSensitiveErrorText(rawMessage) ||
          "AI Security Advisor is available on Pro and Agency plans.",
      };
    case "AI_QUOTA_EXCEEDED":
      return {
        code,
        httpStatus: httpStatus ?? 403,
        retryable: false,
        quotaUsed: asNumber(errObj?.used),
        quotaLimit: asNumber(errObj?.limit),
        quotaResetAt: asString(errObj?.reset_at) ?? undefined,
        message:
          scrubSensitiveErrorText(rawMessage) ||
          "Your monthly AI Security Advisor quota has been reached.",
      };
    case "SCAN_NOT_COMPLETED":
      return {
        code,
        httpStatus: httpStatus ?? 409,
        retryable: false,
        message: "Complete the security scan before generating AI recommendations.",
      };
    case "SCAN_NOT_FOUND":
    case "CHECK_NOT_FOUND":
      return {
        code,
        httpStatus: httpStatus ?? 404,
        retryable: false,
        message: "This scan or security check is no longer available.",
      };
    case "RATE_LIMITED":
      return {
        code,
        httpStatus: 429,
        retryable: true,
        retryAfterSeconds: retryAfter,
        message:
          scrubSensitiveErrorText(rawMessage) ||
          "Too many AI requests right now. Please wait a moment and try again.",
      };
    case "AI_GENERATION_IN_PROGRESS":
      return {
        code,
        httpStatus: 503,
        retryable: true,
        retryAfterSeconds: retryAfter ?? 3,
        message:
          "An analysis for this finding or scan is already being generated. Please wait a moment before retrying.",
      };
    case "AI_FEATURE_DISABLED":
      return {
        code,
        httpStatus: 503,
        retryable: false,
        message: "AI Security Advisor is currently disabled for this environment.",
      };
    case "AI_SERVICE_UNAVAILABLE":
      return {
        code,
        httpStatus: httpStatus ?? 503,
        retryable: true,
        message:
          "AI analysis is temporarily unavailable. Your deterministic security scan results remain accessible.",
      };
    case "AI_GENERATION_FAILED":
      return {
        code,
        httpStatus: httpStatus ?? 500,
        retryable: true,
        message: "Something went wrong while generating recommendations. Please try again later.",
      };
    default: {
      const safeMsg = scrubSensitiveErrorText(
        rawMessage,
        "Unable to load AI recommendations right now. Your scan results remain available."
      );
      return {
        code,
        httpStatus,
        retryable: httpStatus ? httpStatus >= 500 || httpStatus === 429 : false,
        retryAfterSeconds: retryAfter,
        message: safeMsg,
      };
    }
  }
}

function asStringArray(value: unknown, maxItems = 30): string[] {
  if (!Array.isArray(value)) return [];
  const out: string[] = [];
  for (const item of value) {
    if (typeof item === "string" && item.trim()) {
      out.push(item.trim());
    }
    if (out.length >= maxItems) break;
  }
  return out;
}

function asStackApplicability(value: unknown): AiStackApplicability | null {
  if (
    value === "confirmed_applicable" ||
    value === "likely_applicable" ||
    value === "general_requires_env_confirmation"
  ) {
    return value;
  }
  return null;
}

function asGroundingStatus(value: unknown): AiGroundingStatus | null {
  if (value === "verified_finding" || value === "general_recommendation") {
    return value;
  }
  return null;
}

export function normalizeExplainOutput(raw: unknown): ExplainFindingOutput {
  if (!isRecord(raw)) {
    throw new AiApiError({
      code: "INVALID_RESPONSE",
      retryable: true,
      message: "Received an unexpected explanation format from the AI service.",
    });
  }
  const whatWeFound = asString(raw.what_we_found) || asString(raw.summary);
  if (!whatWeFound) {
    throw new AiApiError({
      code: "INVALID_RESPONSE",
      retryable: true,
      message: "The AI explanation response was incomplete.",
    });
  }
  const detectedStack = asStringArray(raw.detected_stack_context, 25);
  return {
    summary: asString(raw.summary) || whatWeFound,
    what_we_found: whatWeFound,
    why_it_matters: asString(raw.why_it_matters),
    what_this_does_not_mean: asString(raw.what_this_does_not_mean),
    recommended_next_step: asString(raw.recommended_next_step),
    mode: asString(raw.mode),
    confidence: asString(raw.confidence),
    limitations: asStringArray(raw.limitations, 15),
    implementation_owner: asString(raw.implementation_owner),
    stack_applicability: asStackApplicability(raw.stack_applicability),
    detected_stack_context: detectedStack.length > 0 ? detectedStack : null,
    check_id: asString(raw.check_id),
    check_status: asString(raw.check_status),
    check_severity: asString(raw.check_severity),
  };
}

export function normalizeFixGuideOutput(raw: unknown): FixGuideOutput {
  if (!isRecord(raw)) {
    throw new AiApiError({
      code: "INVALID_RESPONSE",
      retryable: true,
      message: "Received an unexpected fix-guide format from the AI service.",
    });
  }
  const title = asString(raw.title);
  if (!title || !Array.isArray(raw.steps) || raw.steps.length === 0) {
    throw new AiApiError({
      code: "INVALID_RESPONSE",
      retryable: true,
      message: "The AI remediation guide response was incomplete.",
    });
  }
  const steps: FixGuideStep[] = [];
  raw.steps.forEach((step, idx) => {
    if (!isRecord(step)) return;
    const stepTitle = asString(step.title) || `Step ${idx + 1}`;
    const instruction = asString(step.instruction);
    if (!instruction) return;
    steps.push({
      step_number: asNumber(step.step_number) ?? idx + 1,
      title: stepTitle,
      instruction,
      code_or_config: asString(step.code_or_config),
      verification_tip: asString(step.verification_tip),
    });
  });

  if (steps.length === 0) {
    throw new AiApiError({
      code: "INVALID_RESPONSE",
      retryable: true,
      message: "The AI remediation guide did not contain valid implementation steps.",
    });
  }

  const detectedStack = asStringArray(raw.detected_stack_context, 25);
  return {
    title,
    issue: asString(raw.issue),
    priority: asString(raw.priority) || "Medium",
    estimated_effort: asString(raw.estimated_effort),
    before_you_begin: asString(raw.before_you_begin),
    steps,
    verification: asString(raw.verification),
    limitations: asStringArray(raw.limitations, 15),
    implementation_owner: asString(raw.implementation_owner),
    stack_applicability: asStackApplicability(raw.stack_applicability),
    detected_stack_context: detectedStack.length > 0 ? detectedStack : null,
    check_id: asString(raw.check_id),
    check_status: asString(raw.check_status),
    check_severity: asString(raw.check_severity),
  };
}

export function normalizeSecuritySummaryOutput(raw: unknown): SecuritySummaryOutput {
  if (!isRecord(raw)) {
    throw new AiApiError({
      code: "INVALID_RESPONSE",
      retryable: true,
      message: "Received an unexpected security summary format.",
    });
  }
  const headline = asString(raw.posture_headline) || asString(raw.executive_summary);
  if (!headline) {
    throw new AiApiError({
      code: "INVALID_RESPONSE",
      retryable: true,
      message: "The AI security summary response was incomplete.",
    });
  }
  const priorities: PriorityActionItem[] = [];
  if (Array.isArray(raw.top_3_priorities)) {
    raw.top_3_priorities.forEach((p, idx) => {
      if (!isRecord(p)) return;
      const t = asString(p.title);
      if (!t) return;
      priorities.push({
        rank: asNumber(p.rank) ?? idx + 1,
        title: t,
        reason: asString(p.reason),
        action: asString(p.action),
        why_it_matters: asString(p.why_it_matters),
        finding_id: asString(p.finding_id),
      });
    });
  }

  return {
    score: asNumber(raw.score) ?? null,
    risk_level: asString(raw.risk_level),
    score_assessment: asString(raw.score_assessment),
    posture_headline: headline,
    key_strengths: asStringArray(raw.key_strengths, 15),
    primary_concerns: asStringArray(raw.primary_concerns, 15),
    top_3_priorities: priorities,
    executive_summary: asString(raw.executive_summary),
  };
}

export function normalizeSecurityPlanOutput(raw: unknown): SecurityPlanOutput {
  if (!isRecord(raw) || !Array.isArray(raw.phases) || raw.phases.length === 0) {
    throw new AiApiError({
      code: "INVALID_RESPONSE",
      retryable: true,
      message: "Received an unexpected or incomplete security plan.",
    });
  }

  const phases: SecurityPlanPhase[] = [];
  raw.phases.forEach((phase, pIdx) => {
    if (!isRecord(phase) || !Array.isArray(phase.items)) return;
    const items: SecurityPlanItem[] = [];
    phase.items.forEach((item) => {
      if (!isRecord(item)) return;
      const title = asString(item.title);
      const actionSummary = asString(item.action_summary);
      if (!title || !actionSummary) return;
      items.push({
        rank: asNumber(item.rank) ?? null,
        title,
        severity: (asString(item.severity) || "info").toLowerCase(),
        estimated_effort: asString(item.estimated_effort),
        impact: asString(item.impact),
        action_summary: actionSummary,
        finding_id: asString(item.finding_id),
        check_type: asString(item.check_type),
        affected_finding_ids: asStringArray(item.affected_finding_ids, 50),
        exceptions_or_cautions: asString(item.exceptions_or_cautions),
        grounding_status: asGroundingStatus(item.grounding_status),
      });
    });
    if (items.length > 0) {
      phases.push({
        phase_name: asString(phase.phase_name) || `Phase ${pIdx + 1}`,
        items,
      });
    }
  });

  if (phases.length === 0) {
    throw new AiApiError({
      code: "INVALID_RESPONSE",
      retryable: true,
      message: "The AI security plan contained no valid action items.",
    });
  }

  const findingGroups: SecurityPlanGroupItem[] = [];
  if (Array.isArray(raw.finding_groups)) {
    raw.finding_groups.forEach((g) => {
      if (!isRecord(g)) return;
      const groupKey = asString(g.group_key);
      const title = asString(g.title);
      const checkType = asString(g.check_type);
      const findingIds = asStringArray(g.finding_ids, 50);
      if (!groupKey || !title || !checkType || findingIds.length === 0) return;
      findingGroups.push({
        group_key: groupKey,
        title,
        check_type: checkType,
        severity: (asString(g.severity) || "info").toLowerCase(),
        finding_ids: findingIds,
        affected_resources: asStringArray(g.affected_resources, 15),
        shared_root_cause: asString(g.shared_root_cause),
        shared_remediation: asString(g.shared_remediation),
        grounding: g.grounding === "evidence_confirmed" ? "evidence_confirmed" : "heuristic",
      });
    });
  }

  return {
    total_action_items: asNumber(raw.total_action_items) ?? null,
    estimated_total_time: asString(raw.estimated_total_time),
    phases,
    recommended_sequence: asStringArray(raw.recommended_sequence, 25),
    post_remediation_advice: asString(raw.post_remediation_advice),
    finding_groups: findingGroups,
    scan_score: asNumber(raw.scan_score) ?? null,
    risk_level: asString(raw.risk_level),
  };
}

export function normalizeChatOutput(raw: unknown, fallbackContent?: string): AiChatOutput {
  if (isRecord(raw) && asString(raw.answer)) {
    return {
      answer: asString(raw.answer)!,
      referenced_findings: asStringArray(raw.referenced_findings, 20),
      recommended_actions: asStringArray(raw.recommended_actions, 20),
      limitations: asStringArray(raw.limitations, 20),
    };
  }
  const cleanFallback = scrubSensitiveErrorText(fallbackContent, "");
  if (cleanFallback && !cleanFallback.trim().startsWith("{")) {
    return {
      answer: cleanFallback,
      referenced_findings: [],
      recommended_actions: [],
      limitations: [],
    };
  }
  throw new AiApiError({
    code: "INVALID_RESPONSE",
    retryable: true,
    message: "The AI advisor returned an unreadable chat response.",
  });
}

const UUID_REF_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function formatFindingReferenceLabel(
  reference: string,
  checks?: ReadonlyArray<{ id: string; check_type?: string | null; title: string }> | null
): string {
  const clean = (reference || "").trim();
  if (!clean) return "Finding";
  const norm = clean.toLowerCase();
  const list = checks || [];
  const matched = list.find(
    (c) =>
      c.id.toLowerCase() === norm ||
      (c.check_type || "").trim().toLowerCase() === norm ||
      c.title.trim().toLowerCase() === norm
  );
  if (matched) return matched.title;
  if (UUID_REF_RE.test(clean)) {
    return `Check ${clean.slice(0, 8)}`;
  }
  return clean;
}

export function normalizeAiEnvelope<T>(
  rawEnvelope: unknown,
  normalizeStructured: (structured: unknown, rawContent: string) => T
): AiResponseEnvelope<T> {
  if (!isRecord(rawEnvelope)) {
    throw new AiApiError({
      code: "INVALID_RESPONSE",
      retryable: true,
      message: "Unexpected response received from the AI Advisor service.",
    });
  }

  const content = typeof rawEnvelope.content === "string" ? rawEnvelope.content : "";
  let candidateStructured: unknown = rawEnvelope.structured_data;
  if (!isRecord(candidateStructured) && content.trim().startsWith("{")) {
    try {
      const parsed = JSON.parse(content);
      if (isRecord(parsed)) {
        candidateStructured = parsed;
      }
    } catch {
      // Leave candidateStructured untouched so feature normalizer throws cleanly
    }
  }

  const structuredData = normalizeStructured(candidateStructured, content);

  return {
    content,
    structured_data: structuredData,
    provider_used: asString(rawEnvelope.provider_used) || "advisor",
    model_used: asString(rawEnvelope.model_used) || "configured",
    fallback_used: Boolean(rawEnvelope.fallback_used),
    latency_ms: asNumber(rawEnvelope.latency_ms) ?? 0,
    cached: Boolean(rawEnvelope.cached),
  };
}
