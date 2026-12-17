/**
 * Centralized TypeScript Contracts for SiteSecura AI Security Advisor.
 * Strictly mirrors backend Pydantic schemas in apps/api/app/schemas/ai.py
 * and apps/api/app/services/ai/validator.py (Phases AI-A1 through AI-A5).
 */

export type AiAdvisoryRole =
  | "standard"
  | "owner"
  | "developer"
  | "hosting"
  | "dns"
  | "security";

export type AiExplainMode =
  | AiAdvisoryRole
  | "plain_english"
  | "business"
  | "technical";

export type AiFeatureType =
  | "explain"
  | "fix_guide"
  | "security_summary"
  | "security_plan"
  | "chat";

export type AiStackApplicability =
  | "confirmed_applicable"
  | "likely_applicable"
  | "general_requires_env_confirmation";

export type AiGroundingStatus = "verified_finding" | "general_recommendation";

export type AiFindingGroupGrounding = "evidence_confirmed" | "heuristic";

export type AiConfidenceLevel = "high" | "medium" | "low";

export type AiErrorCode =
  | "AI_FEATURE_DISABLED"
  | "AI_FEATURE_REQUIRED"
  | "AI_QUOTA_EXCEEDED"
  | "SCAN_NOT_FOUND"
  | "CHECK_NOT_FOUND"
  | "SCAN_NOT_COMPLETED"
  | "RATE_LIMITED"
  | "AI_GENERATION_IN_PROGRESS"
  | "AI_SERVICE_UNAVAILABLE"
  | "AI_GENERATION_FAILED"
  | "AUTH_REQUIRED"
  | "NETWORK_ERROR"
  | "ABORTED"
  | "INVALID_RESPONSE"
  | "UNKNOWN_ERROR";

export interface AiNormalizedError {
  code: AiErrorCode;
  message: string;
  httpStatus?: number;
  retryAfterSeconds?: number;
  retryable: boolean;
  quotaUsed?: number;
  quotaLimit?: number;
  quotaResetAt?: string;
}

export interface ExplainFindingOutput {
  summary: string;
  what_we_found: string;
  why_it_matters?: string | null;
  what_this_does_not_mean?: string | null;
  recommended_next_step?: string | null;
  mode?: string | null;
  confidence?: AiConfidenceLevel | string | null;
  limitations: string[];
  implementation_owner?: string | null;
  stack_applicability?: AiStackApplicability | null;
  detected_stack_context?: string[] | null;
  // Authoritative scanner fields attached by backend grounding validator
  check_id?: string | null;
  check_status?: string | null;
  check_severity?: string | null;
}

export interface FixGuideStep {
  step_number: number;
  title: string;
  instruction: string;
  code_or_config?: string | null;
  verification_tip?: string | null;
}

export interface FixGuideOutput {
  title: string;
  issue?: string | null;
  priority: "Critical" | "High" | "Medium" | "Low" | "Info" | string;
  estimated_effort?: string | null;
  before_you_begin?: string | null;
  steps: FixGuideStep[];
  verification?: string | null;
  limitations: string[];
  implementation_owner?: string | null;
  stack_applicability?: AiStackApplicability | null;
  detected_stack_context?: string[] | null;
  // Authoritative scanner fields
  check_id?: string | null;
  check_status?: string | null;
  check_severity?: string | null;
}

export interface PriorityActionItem {
  rank: number;
  title: string;
  reason?: string | null;
  action?: string | null;
  why_it_matters?: string | null;
  finding_id?: string | null;
}

export interface SecuritySummaryOutput {
  score?: number | null;
  risk_level?: string | null;
  score_assessment?: string | null;
  posture_headline: string;
  key_strengths: string[];
  primary_concerns: string[];
  top_3_priorities: PriorityActionItem[];
  executive_summary?: string | null;
}

export interface SecurityPlanItem {
  rank?: number | null;
  title: string;
  severity: "critical" | "high" | "medium" | "low" | "info" | "unknown" | string;
  estimated_effort?: string | null;
  impact?: string | null;
  action_summary: string;
  finding_id?: string | null;
  check_type?: string | null;
  affected_finding_ids: string[];
  exceptions_or_cautions?: string | null;
  grounding_status?: AiGroundingStatus | null;
}

export interface SecurityPlanGroupItem {
  group_key: string;
  title: string;
  check_type: string;
  severity: string;
  finding_ids: string[];
  affected_resources: string[];
  shared_root_cause?: string | null;
  shared_remediation?: string | null;
  grounding: AiFindingGroupGrounding;
}

export interface SecurityPlanPhase {
  phase_name: string;
  items: SecurityPlanItem[];
}

export interface SecurityPlanOutput {
  total_action_items?: number | null;
  estimated_total_time?: string | null;
  phases: SecurityPlanPhase[];
  recommended_sequence: string[];
  post_remediation_advice?: string | null;
  finding_groups: SecurityPlanGroupItem[];
  scan_score?: number | null;
  risk_level?: string | null;
}

export interface AiChatTurn {
  role: "user" | "assistant";
  content: string;
}

export interface AiChatOutput {
  answer: string;
  referenced_findings: string[];
  recommended_actions: string[];
  limitations: string[];
}

export interface AiResponseEnvelope<T> {
  content: string;
  structured_data: T | null;
  provider_used: string;
  model_used: string;
  fallback_used: boolean;
  latency_ms: number;
  cached: boolean;
}

export interface AiUsageResponse {
  plan: string;
  used: number;
  limit: number;
  remaining: number;
  reset_at: string;
}

export interface AiStatusResponse {
  enabled: boolean;
  available: boolean;
  plan_eligible: boolean;
}

export type AiRequestState<T> =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "success"; data: T; cached: boolean }
  | { status: "error"; error: AiNormalizedError };
