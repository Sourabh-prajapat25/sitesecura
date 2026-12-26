"""
Scanly API - AI Security Advisor Endpoints
Provides authoritative LLM explanations, remediation playbooks, prioritized plans, and chat
strictly scoped to verified tenant scan findings with distributed deduplication and failover.
"""
import asyncio
import time
import uuid
import logging
from typing import Optional, Callable
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import parse_bool_flag, settings
from app.db.session import get_db
from app.core.authorization import (
    AuthContext,
    get_current_auth_context,
    get_tenant_scan,
    get_tenant_website,
)
from app.core.permissions import require_feature, get_plan_config, normalize_plan_name
from app.core.rate_limit import check_rate_limit
from app.models.website import Website
from app.models.scan import Scan, ScanCheck
from app.models.billing import UsageRecord
from app.services.entitlement_service import (
    check_and_reserve_ai_quota,
    refund_ai_quota,
    get_current_usage_period,
)
from app.services.audit_service import record_audit_event
from app.services.ai.orchestrator import orchestrator
from app.services.ai.context_builder import AIContextBuilder
from app.services.ai.prompts import (
    get_explain_finding_prompt,
    get_fix_guide_prompt,
    get_security_summary_prompt,
    get_security_plan_prompt,
    get_chat_prompt,
    normalize_advisory_role,
    SYSTEM_PROMPT_VERSION,
)
from app.services.ai.base import AIResponse, AllProvidersFailedException, sanitize_provider_error
from app.services.ai.resilience import build_generation_lock_key
from app.schemas.ai import (
    ExplainFindingRequest,
    FixGuideRequest,
    SecuritySummaryRequest,
    SecurityPlanRequest,
    AiChatRequest,
    AIResponseModel,
    AiUsageResponse,
    AiStatusResponse,
    normalize_target_env_cache_key,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai", tags=["AI Security Advisor"])


def _extract_check(scan: Scan, check_id: uuid.UUID) -> ScanCheck:
    """Finds target check within authoritative scan; raises 404 if missing."""
    for c in (scan.checks or []):
        if c.id == check_id:
            return c
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"error": {"code": "CHECK_NOT_FOUND", "message": f"Security check {check_id} not found in scan."}},
    )


def _ensure_scan_completed(scan: Scan) -> None:
    """Rejects incomplete, failed, or cancelled scans before cache lookup, quota reservation, or LLM execution."""
    if (scan.status or "").lower() != "completed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "SCAN_NOT_COMPLETED",
                    "message": "AI Security Advisor is available only after the security scan completes.",
                }
            },
        )


async def _resolve_website_for_scan(scan: Scan, auth: AuthContext, db: AsyncSession) -> Optional[Website]:
    """Safely retrieves persisted tenant website when present; returns None for standalone/unlinked scans."""
    if scan.website_id:
        return await get_tenant_website(scan.website_id, auth, db)
    return None


def _check_ai_enabled():
    """Fails fast if AI Security Advisor is toggled off globally in settings."""
    if not parse_bool_flag(getattr(settings, "AI_ENABLED", True), default=True):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": {"code": "AI_FEATURE_DISABLED", "message": "AI Security Advisor is currently disabled."}},
        )


def _cached_to_response_model(cached: AIResponse) -> AIResponseModel:
    return AIResponseModel(
        content=cached.content,
        structured_data=cached.structured_data,
        provider_used=cached.provider_used,
        model_used=cached.model_used,
        fallback_used=cached.fallback_used,
        latency_ms=cached.latency_ms,
        cached=True,
    )


async def _run_cached_ai_endpoint(
    *,
    request: Request,
    auth: AuthContext,
    db: AsyncSession,
    scan: Scan,
    website: Optional[Website],
    target_check: Optional[ScanCheck],
    feature_key: str,
    finding_id: Optional[uuid.UUID],
    audit_action: str,
    audit_entity_id: str,
    failure_message: str,
    prompt_builder: Callable[[str], str],
) -> AIResponseModel:
    """
    Executes a deterministic cached AI endpoint with distributed lock deduplication,
    bounded wait-and-recheck on contention, TOCTOU double-check, quota reservation/refund,
    and safe lock cleanup.
    """
    org_id = auth.organization.id
    user_id = auth.user.id
    plan = auth.plan
    scan_id = scan.id
    resolved_website_id = website.id if website else None
    check_id = target_check.id if target_check else None

    # 1. Fast cache check before locking or reserving quota
    cached = await orchestrator.get_cached_generation(
        db=db,
        organization_id=org_id,
        scan_id=scan_id,
        feature_type=feature_key,
        finding_id=finding_id,
    )
    if cached:
        return _cached_to_response_model(cached)

    # 2. Acquire distributed dedup lock scoped strictly to tenant/scan/website/feature/finding/version
    lock_key = build_generation_lock_key(
        organization_id=org_id,
        scan_id=scan_id,
        website_id=resolved_website_id,
        feature_type=feature_key,
        finding_id=finding_id,
        prompt_version=SYSTEM_PROMPT_VERSION,
    )
    lease = await orchestrator.dedup_locks.try_acquire(lock_key)
    waited_under_contention = False

    if not lease.acquired:
        waited_under_contention = True
        wait_timeout = max(0.05, float(getattr(settings, "AI_DEDUP_WAIT_TIMEOUT_SECONDS", 15.0)))
        poll_interval = max(0.02, float(getattr(settings, "AI_DEDUP_POLL_INTERVAL_SECONDS", 0.2)))
        deadline = time.monotonic() + wait_timeout

        while time.monotonic() < deadline:
            sleep_for = min(poll_interval, max(0.01, deadline - time.monotonic()))
            await asyncio.sleep(sleep_for)
            await db.rollback()
            cached_after_wait = await orchestrator.get_cached_generation(
                db=db,
                organization_id=org_id,
                scan_id=scan_id,
                feature_type=feature_key,
                finding_id=finding_id,
            )
            if cached_after_wait:
                return _cached_to_response_model(cached_after_wait)

            # Leader may have failed and released lock early; try acquiring to recover safely
            lease = await orchestrator.dedup_locks.try_acquire(lock_key)
            if lease.acquired:
                break

        if not lease.acquired:
            await db.rollback()
            cached_final = await orchestrator.get_cached_generation(
                db=db,
                organization_id=org_id,
                scan_id=scan_id,
                feature_type=feature_key,
                finding_id=finding_id,
            )
            if cached_final:
                return _cached_to_response_model(cached_final)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                headers={"Retry-After": "3"},
                detail={
                    "error": {
                        "code": "AI_GENERATION_IN_PROGRESS",
                        "message": "AI analysis for this request is currently being generated. Please retry shortly.",
                    }
                },
            )

    try:
        # 3. Reload ORM objects only if this request rolled back while waiting under contention
        if waited_under_contention:
            await db.rollback()
            await db.refresh(auth.organization)
            await db.refresh(auth.user)
            scan = await get_tenant_scan(scan_id, auth, db)
            _ensure_scan_completed(scan)
            target_check = _extract_check(scan, check_id) if check_id else None
            website = await _resolve_website_for_scan(scan, auth, db)
            resolved_website_id = website.id if website else None

        # Double-check cache inside lock to eliminate TOCTOU duplicate provider calls
        cached_inside = await orchestrator.get_cached_generation(
            db=db,
            organization_id=org_id,
            scan_id=scan_id,
            feature_type=feature_key,
            finding_id=finding_id,
        )
        if cached_inside:
            return _cached_to_response_model(cached_inside)

        # 4. Reserve quota and invoke provider orchestration
        await check_and_reserve_ai_quota(db, org_id, plan)

        context_xml = AIContextBuilder.build_scan_context(
            website=website,
            scan=scan,
            target_check=target_check,
        )
        prompt = prompt_builder(context_xml)
        request_id = getattr(request.state, "request_id", None)

        try:
            resp = await orchestrator.generate_with_fallback(
                prompt=prompt,
                feature_type=feature_key,
                db=db,
                organization_id=org_id,
                user_id=user_id,
                website_id=resolved_website_id,
                scan_id=scan_id,
                finding_id=finding_id,
                check_cache=False,
                scan=scan,
                target_check=target_check,
                request_id=request_id,
            )
            await record_audit_event(
                db=db,
                action=audit_action,
                entity_type="AI_ADVISOR",
                organization_id=org_id,
                user_id=user_id,
                entity_id=audit_entity_id,
                metadata={"provider": resp.provider_used, "model": resp.model_used, "fallback": resp.fallback_used},
            )
            await db.commit()
            return AIResponseModel(
                content=resp.content,
                structured_data=resp.structured_data,
                provider_used=resp.provider_used,
                model_used=resp.model_used,
                fallback_used=resp.fallback_used,
                latency_ms=resp.latency_ms,
                cached=False,
            )
        except AllProvidersFailedException as err:
            await refund_ai_quota(db, org_id)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"error": {"code": "AI_SERVICE_UNAVAILABLE", "message": err.message}},
            )
        except HTTPException:
            raise
        except asyncio.CancelledError:
            raise
        except Exception as err:
            await refund_ai_quota(db, org_id)
            logger.error(f"Unexpected error in {audit_action}: {sanitize_provider_error(err)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={"error": {"code": "AI_GENERATION_FAILED", "message": failure_message}},
            )
    finally:
        await lease.release()


def _require_ai_mutation_permission(auth: AuthContext) -> None:
    """Blocks read-only workspace viewers from generating AI advisories or consuming AI quota."""
    if auth.role == "viewer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Viewers cannot generate AI security advisories."}},
        )


@router.post("/explain-finding", response_model=AIResponseModel)
async def explain_finding(
    request: Request,
    body: ExplainFindingRequest,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Generates structured explanation for a specific verified finding."""
    _check_ai_enabled()
    _require_ai_mutation_permission(auth)
    require_feature(auth.plan, "ai_security_advisor")
    await check_rate_limit(
        f"ratelimit:ai_user:{auth.user.id}",
        max_requests=settings.AI_RATE_LIMIT_PER_USER,
        window_seconds=60,
    )

    scan = await get_tenant_scan(body.scan_id, auth, db)
    _ensure_scan_completed(scan)
    check = _extract_check(scan, body.check_id)
    website = await _resolve_website_for_scan(scan, auth, db)

    return await _run_cached_ai_endpoint(
        request=request,
        auth=auth,
        db=db,
        scan=scan,
        website=website,
        target_check=check,
        feature_key=f"explain_{body.mode}",
        finding_id=check.id,
        audit_action="AI_EXPLAIN_FINDING",
        audit_entity_id=str(check.id),
        failure_message="Failed to generate security explanation.",
        prompt_builder=lambda ctx: get_explain_finding_prompt(ctx, mode=body.mode),
    )


@router.post("/fix-guide", response_model=AIResponseModel)
async def generate_fix_guide(
    request: Request,
    body: FixGuideRequest,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Generates structured step-by-step remediation guide for a specific finding."""
    _check_ai_enabled()
    _require_ai_mutation_permission(auth)
    require_feature(auth.plan, "ai_security_advisor")
    await check_rate_limit(
        f"ratelimit:ai_user:{auth.user.id}",
        max_requests=settings.AI_RATE_LIMIT_PER_USER,
        window_seconds=60,
    )

    scan = await get_tenant_scan(body.scan_id, auth, db)
    _ensure_scan_completed(scan)
    check = _extract_check(scan, body.check_id)
    website = await _resolve_website_for_scan(scan, auth, db)
    env_key = normalize_target_env_cache_key(body.target_env)
    norm_role = normalize_advisory_role(body.role) if body.role else None
    feature_key = f"fix_guide_{env_key}__{norm_role}" if norm_role else f"fix_guide_{env_key}"

    return await _run_cached_ai_endpoint(
        request=request,
        auth=auth,
        db=db,
        scan=scan,
        website=website,
        target_check=check,
        feature_key=feature_key,
        finding_id=check.id,
        audit_action="AI_FIX_GUIDE",
        audit_entity_id=str(check.id),
        failure_message="Failed to generate remediation guide.",
        prompt_builder=lambda ctx: get_fix_guide_prompt(ctx, target_env=body.target_env, role=body.role),
    )


@router.post("/security-summary", response_model=AIResponseModel)
async def generate_security_summary(
    request: Request,
    body: SecuritySummaryRequest,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Generates executive security brief for the scan."""
    _check_ai_enabled()
    _require_ai_mutation_permission(auth)
    require_feature(auth.plan, "ai_security_advisor")
    await check_rate_limit(
        f"ratelimit:ai_user:{auth.user.id}",
        max_requests=settings.AI_RATE_LIMIT_PER_USER,
        window_seconds=60,
    )

    scan = await get_tenant_scan(body.scan_id, auth, db)
    _ensure_scan_completed(scan)
    website = await _resolve_website_for_scan(scan, auth, db)
    norm_role = normalize_advisory_role(body.role) if body.role else None
    summary_feature_key = f"security_summary__{norm_role}" if norm_role else "security_summary"

    return await _run_cached_ai_endpoint(
        request=request,
        auth=auth,
        db=db,
        scan=scan,
        website=website,
        target_check=None,
        feature_key=summary_feature_key,
        finding_id=None,
        audit_action="AI_SECURITY_SUMMARY",
        audit_entity_id=str(scan.id),
        failure_message="Failed to generate security summary.",
        prompt_builder=lambda ctx: get_security_summary_prompt(ctx, role=body.role),
    )


@router.post("/security-plan", response_model=AIResponseModel)
async def generate_security_plan(
    request: Request,
    body: SecurityPlanRequest,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Generates prioritized security improvement plan."""
    _check_ai_enabled()
    _require_ai_mutation_permission(auth)
    require_feature(auth.plan, "ai_security_advisor")
    await check_rate_limit(
        f"ratelimit:ai_user:{auth.user.id}",
        max_requests=settings.AI_RATE_LIMIT_PER_USER,
        window_seconds=60,
    )

    scan = await get_tenant_scan(body.scan_id, auth, db)
    _ensure_scan_completed(scan)
    website = await _resolve_website_for_scan(scan, auth, db)
    norm_role = normalize_advisory_role(body.role) if body.role else None
    plan_feature_key = f"security_plan__{norm_role}" if norm_role else "security_plan"

    return await _run_cached_ai_endpoint(
        request=request,
        auth=auth,
        db=db,
        scan=scan,
        website=website,
        target_check=None,
        feature_key=plan_feature_key,
        finding_id=None,
        audit_action="AI_SECURITY_PLAN",
        audit_entity_id=str(scan.id),
        failure_message="Failed to generate security plan.",
        prompt_builder=lambda ctx: get_security_plan_prompt(ctx, role=body.role),
    )


@router.post("/chat", response_model=AIResponseModel)
async def chat_with_advisor(
    request: Request,
    body: AiChatRequest,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Interactive conversational Security Advisor scoped strictly to scan data."""
    _check_ai_enabled()
    _require_ai_mutation_permission(auth)
    require_feature(auth.plan, "ai_security_advisor")

    await check_rate_limit(
        f"ratelimit:ai_user:{auth.user.id}",
        max_requests=settings.AI_RATE_LIMIT_PER_USER,
        window_seconds=60,
    )

    scan = await get_tenant_scan(body.scan_id, auth, db)
    _ensure_scan_completed(scan)
    website = await _resolve_website_for_scan(scan, auth, db)
    resolved_website_id = website.id if website else None

    # Chat is dynamic and interactive: do not cache across sessions
    await check_and_reserve_ai_quota(db, auth.organization.id, auth.plan)

    context_xml = AIContextBuilder.build_scan_context(
        website=website,
        scan=scan,
        target_check=None,
    )
    prompt = get_chat_prompt(
        context_xml=context_xml,
        message=body.message,
        conversation_history=body.conversation_history,
        role=body.role,
    )

    try:
        resp = await orchestrator.generate_with_fallback(
            prompt=prompt,
            feature_type="chat",
            db=db,
            organization_id=auth.organization.id,
            user_id=auth.user.id,
            website_id=resolved_website_id,
            scan_id=scan.id,
            finding_id=None,
            check_cache=False,
            scan=scan,
            request_id=getattr(request.state, "request_id", None),
        )
        await db.commit()
        return AIResponseModel(
            content=resp.content,
            structured_data=resp.structured_data,
            provider_used=resp.provider_used,
            model_used=resp.model_used,
            fallback_used=resp.fallback_used,
            latency_ms=resp.latency_ms,
            cached=False,
        )
    except AllProvidersFailedException as err:
        await refund_ai_quota(db, auth.organization.id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": {"code": "AI_SERVICE_UNAVAILABLE", "message": err.message}},
        )
    except asyncio.CancelledError:
        raise
    except Exception as err:
        await refund_ai_quota(db, auth.organization.id)
        logger.error(f"Unexpected error in chat: {sanitize_provider_error(err)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "AI_GENERATION_FAILED", "message": "Failed to complete AI chat turn."}},
        )


@router.get("/usage", response_model=AiUsageResponse)
async def get_ai_usage(
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Returns the current billing period's AI generation quota usage and limits."""
    norm_plan = normalize_plan_name(auth.plan)
    if norm_plan == "admin":
        limit = 99999
    elif norm_plan == "agency":
        limit = getattr(settings, "AI_MONTHLY_LIMIT_AGENCY", 500)
    elif norm_plan == "pro":
        limit = getattr(settings, "AI_MONTHLY_LIMIT_PRO", 100)
    else:
        limit = 0

    period_month, _, period_end = get_current_usage_period()
    stmt = select(UsageRecord).where(
        UsageRecord.organization_id == auth.organization.id,
        UsageRecord.period_month == period_month,
    )
    res = await db.execute(stmt)
    usage = res.scalar_one_or_none()
    used = getattr(usage, "ai_requests_count", 0) if usage else 0
    remaining = max(0, limit - used)

    return AiUsageResponse(
        plan=norm_plan,
        used=used,
        limit=limit,
        remaining=remaining,
        reset_at=period_end.isoformat(),
    )


@router.get("/status", response_model=AiStatusResponse)
async def get_ai_status(
    auth: AuthContext = Depends(get_current_auth_context),
):
    """Returns sanitized AI advisor availability for the authenticated user without leaking provider internals."""
    enabled = parse_bool_flag(getattr(settings, "AI_ENABLED", True), default=True)
    norm_plan = normalize_plan_name(auth.plan)
    plan_eligible = bool(get_plan_config(norm_plan).get("ai_security_advisor", False))
    has_configured_providers = any(
        getattr(prov, "api_key", None) for prov in orchestrator.providers.values()
    )
    return AiStatusResponse(
        enabled=enabled,
        available=bool(enabled and plan_eligible and has_configured_providers),
        plan_eligible=plan_eligible,
    )
