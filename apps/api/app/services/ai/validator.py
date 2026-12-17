"""
Scanly API - Centralized AI Output Validation & Deterministic Scan Grounding

Validates all provider outputs (JSON extraction, strict Pydantic schemas, refusal/size guards)
and enforces SiteSecura scanner ground-truth invariants (scores, risk levels, severities,
status consistency, and verified finding references).
"""
import json
import re
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.models.scan import Scan, ScanCheck
from app.services.ai.base import AIResponse, AIValidationException
from app.services.ai.grouping import extract_detected_technology_stack, group_duplicate_findings

MAX_AI_RESPONSE_CHARS = 32_000

_PURE_CODE_FENCE_RE = re.compile(r"^\s*```(?:json|JSON)?\s*\r?\n(.*?)\r?\n?\s*```\s*$", re.DOTALL)

_REFUSAL_RE = re.compile(
    r"\b("
    r"i(?:'m| am)\s+sorry,?\s+(?:but\s+)?i\s+(?:cannot|can't)|"
    r"as an ai(?:\s+language\s+model)?,?\s+i\s+(?:cannot|can't)|"
    r"i\s+(?:cannot|am unable to)\s+(?:assist|comply|fulfill|provide that)|"
    r"violates?\s+(?:safety|content|usage)\s+polic"
    r")\b",
    re.IGNORECASE,
)

_CONTRADICT_PASS_ON_FAIL_RE = re.compile(
    r"\b("
    r"already\s+(?:fixed|resolved|remediated)|"
    r"verification\s+scan\s+confirmed\s+(?:it\s+is\s+)?(?:fixed|resolved|passed)|"
    r"no\s+remediation\s+(?:is\s+)?needed|"
    r"check\s+(?:has\s+)?passed|"
    r"all\s+checks\s+passed"
    r")\b",
    re.IGNORECASE,
)

_CONTRADICT_UNKNOWN_DEFINITIVE_RE = re.compile(
    r"\b("
    r"check\s+(?:has\s+)?passed|"
    r"verified\s+as\s+passing|"
    r"confirmed\s+secure|"
    r"definitely\s+configured\s+correctly|"
    r"no\s+issues\s+detected\s+for\s+this\s+control"
    r")\b",
    re.IGNORECASE,
)

_PRIORITY_BY_SEVERITY = {
    "critical": "Critical",
    "high": "High",
    "medium": "Medium",
    "low": "Low",
    "info": "Info",
}

_VALID_PRIORITIES = {"critical", "high", "medium", "low", "info"}
_VALID_SEVERITIES = {"critical", "high", "medium", "low", "info", "unknown"}


def _clean_non_empty_str(val: Any, field_name: str, max_len: int = 8000) -> str:
    if isinstance(val, (bool, int, float, dict, list)):
        raise ValueError(f"Field '{field_name}' must be a string.")
    if val is None:
        raise ValueError(f"Field '{field_name}' is required.")
    text = str(val).strip()
    if not text:
        raise ValueError(f"Field '{field_name}' must not be empty.")
    if len(text) > max_len:
        raise ValueError(f"Field '{field_name}' exceeds maximum length ({max_len}).")
    if _REFUSAL_RE.search(text):
        raise ValueError(f"Provider returned a refusal or non-advisory notice in '{field_name}'.")
    return text


def _clean_optional_str(val: Any, field_name: str, max_len: int = 8000) -> Optional[str]:
    if val is None:
        return None
    if isinstance(val, (bool, int, float, dict, list)):
        raise ValueError(f"Field '{field_name}' must be a string when provided.")
    text = str(val).strip()
    if not text:
        return None
    if len(text) > max_len:
        raise ValueError(f"Field '{field_name}' exceeds maximum length ({max_len}).")
    return text


def _clean_str_list(val: Any, field_name: str, max_items: int = 25, max_item_len: int = 1000) -> List[str]:
    if val is None:
        return []
    if not isinstance(val, list):
        raise ValueError(f"Field '{field_name}' must be a list of strings.")
    if len(val) > max_items:
        raise ValueError(f"Field '{field_name}' exceeds maximum item count ({max_items}).")
    cleaned: List[str] = []
    for item in val:
        cleaned.append(_clean_non_empty_str(item, field_name, max_len=max_item_len))
    return cleaned


class ExplainFindingOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    summary: str
    what_we_found: str
    why_it_matters: Optional[str] = None
    what_this_does_not_mean: Optional[str] = None
    recommended_next_step: Optional[str] = None
    mode: Optional[str] = None
    confidence: Optional[str] = None
    limitations: List[str] = Field(default_factory=list)
    implementation_owner: Optional[str] = None
    stack_applicability: Optional[Literal["confirmed_applicable", "likely_applicable", "general_requires_env_confirmation"]] = None
    detected_stack_context: Optional[List[str]] = None
    # Deterministic scanner fields attached by grounding validator
    check_id: Optional[str] = None
    check_status: Optional[str] = None
    check_severity: Optional[str] = None

    @field_validator("summary", "what_we_found")
    @classmethod
    def _val_req_str(cls, v: Any, info) -> str:
        return _clean_non_empty_str(v, info.field_name, max_len=4000)

    @field_validator("why_it_matters", "what_this_does_not_mean", "recommended_next_step", "implementation_owner")
    @classmethod
    def _val_opt_str(cls, v: Any, info) -> Optional[str]:
        return _clean_optional_str(v, info.field_name, max_len=4000)

    @field_validator("confidence")
    @classmethod
    def _val_confidence(cls, v: Any) -> Optional[str]:
        if v is None:
            return None
        s = _clean_non_empty_str(v, "confidence", max_len=32).lower()
        if s not in {"high", "medium", "low"}:
            raise ValueError("Invalid confidence value; expected high, medium, or low.")
        return s

    @field_validator("limitations", mode="before")
    @classmethod
    def _val_limitations(cls, v: Any) -> List[str]:
        return _clean_str_list(v, "limitations", max_items=10, max_item_len=500)


class FixGuideStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_number: int = Field(..., ge=1, le=50)
    title: str
    instruction: str
    code_or_config: Optional[str] = None
    verification_tip: Optional[str] = None

    @field_validator("step_number", mode="before")
    @classmethod
    def _reject_bool_step_num(cls, v: Any) -> Any:
        if isinstance(v, bool):
            raise ValueError("step_number must be an integer, not boolean.")
        return v

    @field_validator("title", "instruction")
    @classmethod
    def _val_step_text(cls, v: Any, info) -> str:
        return _clean_non_empty_str(v, info.field_name, max_len=4000)

    @field_validator("code_or_config", "verification_tip")
    @classmethod
    def _val_step_opt(cls, v: Any, info) -> Optional[str]:
        return _clean_optional_str(v, info.field_name, max_len=6000)


class FixGuideOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str
    issue: Optional[str] = None
    priority: str
    estimated_effort: Optional[str] = None
    before_you_begin: Optional[str] = None
    steps: List[FixGuideStep] = Field(..., min_length=1, max_length=25)
    verification: Optional[str] = None
    limitations: List[str] = Field(default_factory=list)
    implementation_owner: Optional[str] = None
    stack_applicability: Optional[Literal["confirmed_applicable", "likely_applicable", "general_requires_env_confirmation"]] = None
    detected_stack_context: Optional[List[str]] = None
    # Deterministic scanner fields attached by grounding validator
    check_id: Optional[str] = None
    check_status: Optional[str] = None
    check_severity: Optional[str] = None

    @field_validator("title")
    @classmethod
    def _val_title(cls, v: Any) -> str:
        return _clean_non_empty_str(v, "title", max_len=400)

    @field_validator("issue", "estimated_effort", "before_you_begin", "verification", "implementation_owner")
    @classmethod
    def _val_opt(cls, v: Any, info) -> Optional[str]:
        return _clean_optional_str(v, info.field_name, max_len=4000)

    @field_validator("priority")
    @classmethod
    def _val_priority(cls, v: Any) -> str:
        raw = _clean_non_empty_str(v, "priority", max_len=32).lower()
        if raw not in _VALID_PRIORITIES:
            raise ValueError(f"Invalid priority '{v}'; must be one of Critical, High, Medium, Low, Info.")
        return _PRIORITY_BY_SEVERITY[raw]

    @field_validator("limitations", mode="before")
    @classmethod
    def _val_limits(cls, v: Any) -> List[str]:
        return _clean_str_list(v, "limitations", max_items=10, max_item_len=500)


class PriorityActionItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rank: int = Field(..., ge=1, le=20)
    title: str
    reason: Optional[str] = None
    action: Optional[str] = None
    why_it_matters: Optional[str] = None
    finding_id: Optional[str] = None

    @field_validator("rank", mode="before")
    @classmethod
    def _reject_bool_rank(cls, v: Any) -> Any:
        if isinstance(v, bool):
            raise ValueError("rank must be an integer.")
        return v

    @field_validator("title")
    @classmethod
    def _val_title(cls, v: Any) -> str:
        return _clean_non_empty_str(v, "title", max_len=400)

    @field_validator("reason", "action", "why_it_matters", "finding_id")
    @classmethod
    def _val_opt(cls, v: Any, info) -> Optional[str]:
        return _clean_optional_str(v, info.field_name, max_len=2000)


class SecuritySummaryOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    score: Optional[int] = None
    risk_level: Optional[str] = None
    score_assessment: Optional[str] = None
    posture_headline: str
    key_strengths: List[str] = Field(default_factory=list)
    primary_concerns: List[str] = Field(default_factory=list)
    top_3_priorities: List[PriorityActionItem] = Field(default_factory=list, max_length=10)
    executive_summary: Optional[str] = None

    @field_validator("score", mode="before")
    @classmethod
    def _val_score_type(cls, v: Any) -> Optional[int]:
        if v is None:
            return None
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError("score must be numeric when present.")
        return int(v)

    @field_validator("posture_headline")
    @classmethod
    def _val_headline(cls, v: Any) -> str:
        return _clean_non_empty_str(v, "posture_headline", max_len=1000)

    @field_validator("score_assessment", "executive_summary", "risk_level")
    @classmethod
    def _val_opt_str(cls, v: Any, info) -> Optional[str]:
        return _clean_optional_str(v, info.field_name, max_len=4000)

    @field_validator("key_strengths", "primary_concerns", mode="before")
    @classmethod
    def _val_lists(cls, v: Any, info) -> List[str]:
        return _clean_str_list(v, info.field_name, max_items=15, max_item_len=1000)


class SecurityPlanItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rank: Optional[int] = Field(default=None, ge=1, le=100)
    title: str
    severity: str
    estimated_effort: Optional[str] = None
    impact: Optional[str] = None
    action_summary: str
    finding_id: Optional[str] = None
    check_type: Optional[str] = None
    affected_finding_ids: List[str] = Field(default_factory=list)
    exceptions_or_cautions: Optional[str] = None
    grounding_status: Optional[Literal["verified_finding", "general_recommendation"]] = None

    @field_validator("rank", mode="before")
    @classmethod
    def _reject_bool_rank(cls, v: Any) -> Any:
        if v is not None and isinstance(v, bool):
            raise ValueError("rank must be an integer.")
        return v

    @field_validator("title", "action_summary")
    @classmethod
    def _val_req(cls, v: Any, info) -> str:
        return _clean_non_empty_str(v, info.field_name, max_len=3000)

    @field_validator("severity")
    @classmethod
    def _val_sev(cls, v: Any) -> str:
        s = _clean_non_empty_str(v, "severity", max_len=32).lower()
        if s not in _VALID_SEVERITIES:
            raise ValueError(f"Invalid severity '{v}'.")
        return s

    @field_validator("estimated_effort", "impact", "finding_id", "check_type", "exceptions_or_cautions")
    @classmethod
    def _val_opt(cls, v: Any, info) -> Optional[str]:
        return _clean_optional_str(v, info.field_name, max_len=1000)

    @field_validator("affected_finding_ids", mode="before")
    @classmethod
    def _val_affected_ids(cls, v: Any) -> List[str]:
        return _clean_str_list(v, "affected_finding_ids", max_items=50, max_item_len=64)


class SecurityPlanGroupItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group_key: str
    title: str
    check_type: str
    severity: str
    finding_ids: List[str] = Field(..., min_length=1, max_length=50)
    affected_resources: List[str] = Field(default_factory=list)
    shared_root_cause: Optional[str] = None
    shared_remediation: Optional[str] = None
    grounding: Literal["evidence_confirmed", "heuristic"] = "heuristic"


class SecurityPlanPhase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phase_name: str
    items: List[SecurityPlanItem] = Field(..., min_length=1, max_length=25)

    @field_validator("phase_name")
    @classmethod
    def _val_phase_name(cls, v: Any) -> str:
        return _clean_non_empty_str(v, "phase_name", max_len=300)


class SecurityPlanOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_action_items: Optional[int] = Field(default=None, ge=0, le=200)
    estimated_total_time: Optional[str] = None
    phases: List[SecurityPlanPhase] = Field(..., min_length=1, max_length=10)
    recommended_sequence: List[str] = Field(default_factory=list)
    post_remediation_advice: Optional[str] = None
    finding_groups: List[SecurityPlanGroupItem] = Field(default_factory=list)
    scan_score: Optional[int] = None
    risk_level: Optional[str] = None

    @field_validator("total_action_items", mode="before")
    @classmethod
    def _reject_bool_count(cls, v: Any) -> Any:
        if v is not None and isinstance(v, bool):
            raise ValueError("total_action_items must be an integer.")
        return v

    @field_validator("estimated_total_time", "post_remediation_advice", "risk_level")
    @classmethod
    def _val_opt(cls, v: Any, info) -> Optional[str]:
        return _clean_optional_str(v, info.field_name, max_len=2000)

    @field_validator("recommended_sequence", mode="before")
    @classmethod
    def _val_seq(cls, v: Any) -> List[str]:
        return _clean_str_list(v, "recommended_sequence", max_items=25, max_item_len=500)


class ChatOutput(BaseModel):
    model_config = ConfigDict(extra="ignore")

    answer: str
    referenced_findings: List[str] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)

    @field_validator("answer")
    @classmethod
    def _val_answer(cls, v: Any) -> str:
        return _clean_non_empty_str(v, "answer", max_len=8000)

    @field_validator("referenced_findings", "recommended_actions", "limitations", mode="before")
    @classmethod
    def _val_lists(cls, v: Any, info) -> List[str]:
        return _clean_str_list(v, info.field_name, max_items=20, max_item_len=1000)


def extract_json_object(raw_text: Optional[str], provider: str = "unknown") -> Dict[str, Any]:
    """
    Safely extracts and parses a top-level JSON object from provider output.
    Unwraps clean markdown JSON fences when the entire response is a single fenced JSON block,
    and rejects empty text, oversized payloads, refusals, prose wrappers, and non-dict JSON.
    """
    if not raw_text or not str(raw_text).strip():
        raise AIValidationException("AI provider returned an empty response.", provider=provider)

    trimmed = str(raw_text).strip()
    if len(trimmed) > MAX_AI_RESPONSE_CHARS:
        raise AIValidationException(
            f"AI provider response exceeded maximum size ({MAX_AI_RESPONSE_CHARS} chars).",
            provider=provider,
        )

    fence_match = _PURE_CODE_FENCE_RE.match(trimmed)
    candidate = fence_match.group(1).strip() if fence_match else trimmed

    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError as exc:
        if _REFUSAL_RE.search(trimmed):
            raise AIValidationException("AI provider refused or returned non-JSON advisory.", provider=provider) from exc
        raise AIValidationException(f"AI provider returned invalid JSON: {exc.msg}", provider=provider) from exc

    if not isinstance(parsed, dict):
        raise AIValidationException(
            f"AI provider returned unexpected top-level JSON type '{type(parsed).__name__}'; expected object.",
            provider=provider,
        )

    return parsed


def _feature_family(feature_type: str) -> str:
    if feature_type.startswith("explain_"):
        return "explain"
    if feature_type.startswith("fix_guide_") and "__" in feature_type:
        return "fix_guide"
    if feature_type.startswith("fix_guide_"):
        return "fix_guide"
    if feature_type == "security_summary" or feature_type.startswith("security_summary__"):
        return "security_summary"
    if feature_type == "security_plan" or feature_type.startswith("security_plan__"):
        return "security_plan"
    if feature_type == "chat":
        return "chat"
    return "generic"


def _build_check_indexes(checks: List[ScanCheck]) -> tuple[Dict[str, ScanCheck], Dict[str, ScanCheck], Dict[str, ScanCheck]]:
    by_id: Dict[str, ScanCheck] = {}
    by_type: Dict[str, ScanCheck] = {}
    by_title: Dict[str, ScanCheck] = {}
    for c in checks:
        by_id[str(c.id).lower()] = c
        if c.check_type:
            by_type.setdefault(c.check_type.strip().lower(), c)
        if c.title:
            by_title.setdefault(c.title.strip().lower(), c)
    return by_id, by_type, by_title


def _validate_target_check_grounding(
    family: str,
    model_obj: BaseModel,
    target_check: ScanCheck,
    provider: str,
) -> None:
    status_lower = (target_check.status or "").lower()
    severity_lower = (target_check.severity or "info").lower()

    if family == "explain":
        assert isinstance(model_obj, ExplainFindingOutput)
        narrative = " ".join(
            part for part in [model_obj.summary, model_obj.what_we_found, model_obj.recommended_next_step or ""] if part
        )
        if status_lower == "unknown" and _CONTRADICT_UNKNOWN_DEFINITIVE_RE.search(narrative):
            raise AIValidationException(
                "AI explanation contradicted 'unknown' finding state by claiming a definitive pass/verification.",
                provider=provider,
            )
        if status_lower in ("fail", "warning", "high", "critical") and _CONTRADICT_PASS_ON_FAIL_RE.search(narrative):
            raise AIValidationException(
                "AI explanation falsely claimed a failing finding has passed or is already resolved.",
                provider=provider,
            )
        model_obj.check_id = str(target_check.id)
        model_obj.check_status = target_check.status
        model_obj.check_severity = target_check.severity

    elif family == "fix_guide":
        assert isinstance(model_obj, FixGuideOutput)
        narrative = " ".join(
            [model_obj.title, model_obj.issue or ""] + [f"{s.title} {s.instruction}" for s in model_obj.steps]
        )
        if status_lower == "unknown" and _CONTRADICT_UNKNOWN_DEFINITIVE_RE.search(narrative):
            raise AIValidationException(
                "AI fix guide contradicted 'unknown' check status.",
                provider=provider,
            )
        if status_lower in ("fail", "warning", "high", "critical") and _CONTRADICT_PASS_ON_FAIL_RE.search(narrative):
            raise AIValidationException(
                "AI fix guide falsely claimed an unresolved finding has passed.",
                provider=provider,
            )
        # Authoritative severity enforcement: always align priority with scanner severity when known
        model_obj.check_id = str(target_check.id)
        model_obj.check_status = target_check.status
        model_obj.check_severity = target_check.severity
        if severity_lower in _PRIORITY_BY_SEVERITY:
            model_obj.priority = _PRIORITY_BY_SEVERITY[severity_lower]


def _validate_scan_wide_grounding(
    family: str,
    model_obj: BaseModel,
    scan: Scan,
    provider: str,
) -> None:
    checks: List[ScanCheck] = scan.checks or []
    by_id, by_type, by_title = _build_check_indexes(checks)
    failing_checks = [c for c in checks if (c.status or "").lower() in ("fail", "warning", "high", "critical")]
    scan_score = int(scan.score) if scan.score is not None else 0
    scan_risk = str(scan.risk_level or "unknown")

    if family == "security_summary":
        assert isinstance(model_obj, SecuritySummaryOutput)
        # Enforce authoritative deterministic score and risk level
        model_obj.score = scan_score
        model_obj.risk_level = scan_risk

        narrative = " ".join(
            [model_obj.posture_headline, model_obj.score_assessment or "", model_obj.executive_summary or ""]
        )
        if failing_checks and re.search(r"\b(?:all\s+checks\s+passed|zero\s+(?:issues|vulnerabilities)\s+detected)\b", narrative, re.IGNORECASE):
            raise AIValidationException(
                "AI security summary claimed all checks passed when scan has failing findings.",
                provider=provider,
            )

        for item in model_obj.top_3_priorities:
            if item.finding_id:
                fid = item.finding_id.strip().lower()
                if fid not in by_id:
                    raise AIValidationException(
                        "AI security summary referenced a finding_id absent from the target scan.",
                        provider=provider,
                    )

    elif family == "security_plan":
        assert isinstance(model_obj, SecurityPlanOutput)
        model_obj.scan_score = scan_score
        model_obj.risk_level = scan_risk

        total_items = 0
        for phase in model_obj.phases:
            for item in phase.items:
                total_items += 1
                matched: Optional[ScanCheck] = None
                if item.finding_id:
                    fid = item.finding_id.strip().lower()
                    matched = by_id.get(fid)
                    if not matched:
                        raise AIValidationException(
                            "AI security plan referenced a finding_id not belonging to the scan.",
                            provider=provider,
                        )
                if not matched and item.check_type:
                    ct = item.check_type.strip().lower()
                    matched = by_type.get(ct)
                    if not matched:
                        raise AIValidationException(
                            "AI security plan referenced an unknown check_type absent from the scan.",
                            provider=provider,
                        )
                if not matched:
                    matched = by_title.get(item.title.strip().lower())

                # Validate every consolidated affected_finding_id belongs to THIS scan
                if item.affected_finding_ids:
                    verified_ids: List[str] = []
                    for afid in item.affected_finding_ids:
                        afid_norm = afid.strip().lower()
                        if afid_norm not in by_id:
                            raise AIValidationException(
                                "AI security plan referenced a consolidated finding_id absent from the scan.",
                                provider=provider,
                            )
                        verified_ids.append(str(by_id[afid_norm].id))
                    item.affected_finding_ids = verified_ids
                    if not matched:
                        matched = by_id[verified_ids[0].lower()]

                if matched:
                    item.finding_id = str(matched.id)
                    item.check_type = matched.check_type
                    item.severity = (matched.severity or item.severity).lower()
                    item.grounding_status = "verified_finding"
                else:
                    # General recommendation is allowed cleanly only when clearly tagged as non-finding guidance
                    item.grounding_status = "general_recommendation"

        # Populate deterministic duplicate groups on SecurityPlanOutput cleanly without altering originals
        multi_groups = [g for g in group_duplicate_findings(checks) if len(g.finding_ids) > 1]
        if model_obj.finding_groups:
            for grp in model_obj.finding_groups:
                for gfid in grp.finding_ids:
                    if gfid.strip().lower() not in by_id:
                        raise AIValidationException(
                            "AI security plan finding_groups referenced a finding_id absent from the scan.",
                            provider=provider,
                        )
        elif multi_groups:
            model_obj.finding_groups = [
                SecurityPlanGroupItem(
                    group_key=g.group_key,
                    title=g.title,
                    check_type=g.check_type,
                    severity=g.severity,
                    finding_ids=g.finding_ids,
                    affected_resources=g.affected_resources,
                    shared_root_cause=g.shared_root_cause,
                    shared_remediation=g.shared_remediation,
                    grounding=g.grounding,  # type: ignore[arg-type]
                )
                for g in multi_groups[:15]
            ]

        if model_obj.total_action_items is None or model_obj.total_action_items != total_items:
            model_obj.total_action_items = total_items

    elif family == "chat":
        assert isinstance(model_obj, ChatOutput)
        if failing_checks and re.search(r"\b(?:all\s+checks\s+passed|zero\s+(?:issues|vulnerabilities)\s+found)\b", model_obj.answer, re.IGNORECASE):
            raise AIValidationException(
                "AI chat response falsely claimed zero issues on a scan with failing findings.",
                provider=provider,
            )

        verified_refs: List[str] = []
        uuid_like = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
        for ref in model_obj.referenced_findings:
            key = ref.strip().lower()
            if uuid_like.match(key):
                if key not in by_id:
                    raise AIValidationException(
                        "AI chat response referenced a foreign or non-existent finding UUID.",
                        provider=provider,
                    )
                verified_refs.append(ref)
            elif key in by_type or key in by_title:
                verified_refs.append(ref)
            else:
                # Try substring title/check_type match against known checks of THIS scan only
                matched_name = any(key in t or t in key for t in by_title) or any(key == ct for ct in by_type)
                if matched_name:
                    verified_refs.append(ref)
        model_obj.referenced_findings = verified_refs


def validate_and_ground_ai_response(
    response: AIResponse,
    feature_type: str,
    scan: Optional[Scan] = None,
    target_check: Optional[ScanCheck] = None,
) -> AIResponse:
    """
    Validates raw provider response content/structured_data against the feature Pydantic schema
    and enforces authoritative scan integrity before persistence or caching.
    """
    provider = response.provider_used or "unknown"
    family = _feature_family(feature_type)

    if response.structured_data is not None:
        if not isinstance(response.structured_data, dict):
            raise AIValidationException("AI structured_data must be a JSON object.", provider=provider)
        raw_payload: Dict[str, Any] = dict(response.structured_data)
    else:
        raw_payload = extract_json_object(response.content, provider=provider)

    schema_map = {
        "explain": ExplainFindingOutput,
        "fix_guide": FixGuideOutput,
        "security_summary": SecuritySummaryOutput,
        "security_plan": SecurityPlanOutput,
        "chat": ChatOutput,
    }
    schema_cls = schema_map.get(family)
    if schema_cls is None:
        if not raw_payload:
            raise AIValidationException("Empty structured payload returned for AI request.", provider=provider)
        return response

    try:
        validated_model = schema_cls.model_validate(raw_payload)
    except ValidationError as exc:
        first_err = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(x) for x in first_err.get("loc", [])) or "payload"
        msg = first_err.get("msg", "validation error")
        raise AIValidationException(
            f"AI output failed '{feature_type}' schema validation at '{loc}': {msg}",
            provider=provider,
        ) from exc

    if target_check is not None:
        _validate_target_check_grounding(family, validated_model, target_check, provider=provider)

    if scan is not None:
        _validate_scan_wide_grounding(family, validated_model, scan, provider=provider)
        detected_stack = extract_detected_technology_stack(scan)
        stack_names = [t.name for t in detected_stack]
        if family in ("explain", "fix_guide"):
            explicit_env_requested = (
                feature_type.startswith("fix_guide_")
                and not feature_type.startswith("fix_guide_default")
            )
            if stack_names:
                validated_model.detected_stack_context = stack_names  # type: ignore[attr-defined]
            elif (
                not explicit_env_requested
                and getattr(validated_model, "stack_applicability", None) in (None, "confirmed_applicable")
            ):
                # Cannot claim stack-confirmed applicability when zero stack detected and no target_env provided
                validated_model.stack_applicability = "general_requires_env_confirmation"  # type: ignore[attr-defined]

    cleaned_dict = validated_model.model_dump(exclude_none=True)
    response.structured_data = cleaned_dict
    response.content = json.dumps(cleaned_dict, ensure_ascii=False)
    return response
