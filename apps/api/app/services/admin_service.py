"""
Scanly API - Admin Service Layer
Comprehensive administrative operations across users, tenants, websites, scans,
subscriptions, CMS, support, audit logs, and system health.
"""
import json
import uuid
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List, Tuple

import redis
from sqlalchemy import select, func, desc, asc, and_, or_, delete, text
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from fastapi import HTTPException, status as http_status

from app.core.config import settings
from app.core.permissions import normalize_plan_name, get_plan_config
from app.core.pricing import resolve_plan_from_dodo_product_id
from app.db.session import get_sync_db
from app.models.user import User, Organization, OrganizationMember
from app.models.website import Website, Monitoring
from app.models.scan import Scan, ScanCheck, Report
from app.models.billing import Subscription, UsageRecord, PaymentTransaction, PaymentWebhookEvent
from app.models.email import EmailDelivery
from app.models.alert import Alert, AuditLog
from app.models.cms import BlogPost, BlogCategory, SupportTicket, ContactMessage
from app.models.ai import AIGeneration
from app.schemas.admin import (
    AdminDashboardStats,
    AdminUserItem,
    AdminUserDetail,
    AdminOrgItem,
    AdminWebsiteItem,
    AdminScanItem,
    AdminSubscriptionItem,
    AdminSubscriptionCurrencyVolume,
    AdminSubscriptionOverviewResponse,
    AdminSubscriptionDirectoryResponse,
    AdminSubscriptionCapabilities,
    AdminPaymentTransactionSummary,
    AdminWebhookEventSummary,
    AdminBillingEmailDeliverySummary,
    AdminSubscriptionDetailResponse,
    AdminSubscriptionActionResponse,
    AdminSupportTicketItem,
    AdminContactItem,
    AdminAuditLogItem,
    AdminSystemHealth,
    AdminAnalyticsResponse,
)
from app.services.audit_service import record_audit_event, sanitize_metadata
from app.services.scan_service import execute_scan_job
from app.services.entitlement_service import (
    get_effective_plan,
    get_current_usage_period,
    dispatch_scan_task,
)
from app.tasks.worker import scan_website_task

logger = logging.getLogger(__name__)


# =========================================================================
# 1. Dashboard & Analytics
# =========================================================================

async def get_admin_dashboard_stats(db: AsyncSession) -> AdminDashboardStats:
    """Calculates live operational metrics from real database models."""
    now = datetime.now(timezone.utc)
    today_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    month_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
    thirty_days_ago = now - timedelta(days=30)

    # Users
    total_users = (await db.execute(select(func.count(User.id)))).scalar() or 0
    active_users = (await db.execute(select(func.count(User.id)).where(User.is_active == True))).scalar() or 0
    new_users_30d = (await db.execute(select(func.count(User.id)).where(User.created_at >= thirty_days_ago))).scalar() or 0

    # User breakdown by role/plan
    plan_counts: Dict[str, int] = {"free": 0, "basic": 0, "pro": 0, "agency": 0, "admin": 0}
    plan_rows = (await db.execute(select(User.role, func.count(User.id)).group_by(User.role))).fetchall()
    for role, count in plan_rows:
        norm = normalize_plan_name(role)
        plan_counts[norm] = plan_counts.get(norm, 0) + count

    # Organizations & Websites
    total_orgs = (await db.execute(select(func.count(Organization.id)))).scalar() or 0
    total_sites = (await db.execute(select(func.count(Website.id)))).scalar() or 0
    monitored_sites_stmt = (
        select(func.count(func.distinct(Website.id)))
        .select_from(Monitoring)
        .join(Website, Website.id == Monitoring.website_id)
        .join(Organization, Organization.id == Website.organization_id)
        .where(
            Website.status == "active",
            Website.monitoring_enabled == True,
            Monitoring.enabled == True,
            or_(Monitoring.status.is_(None), Monitoring.status != "paused"),
            or_(
                Monitoring.organization_id.is_(None),
                Monitoring.organization_id == Website.organization_id,
            ),
        )
    )
    monitored_sites = (await db.execute(monitored_sites_stmt)).scalar() or 0

    # Scans
    total_scans = (await db.execute(select(func.count(Scan.id)))).scalar() or 0
    scans_today = (await db.execute(select(func.count(Scan.id)).where(Scan.created_at >= today_start))).scalar() or 0
    scans_month = (await db.execute(select(func.count(Scan.id)).where(Scan.created_at >= month_start))).scalar() or 0

    scans_by_status: Dict[str, int] = {"completed": 0, "failed": 0, "running": 0, "queued": 0}
    status_rows = (await db.execute(select(Scan.status, func.count(Scan.id)).group_by(Scan.status))).fetchall()
    for st, count in status_rows:
        scans_by_status[st] = count

    completed_scans = scans_by_status.get("completed", 0)
    success_rate = round((completed_scans / total_scans * 100.0), 1) if total_scans > 0 else 100.0

    # Subscriptions & AI
    active_subs = (await db.execute(select(func.count(Subscription.id)).where(Subscription.status.in_(["active", "trialing"])))).scalar() or 0
    total_ai = (await db.execute(select(func.count(AIGeneration.id)))).scalar() or 0

    # Support & Contact
    open_tickets = (await db.execute(select(func.count(SupportTicket.id)).where(SupportTicket.status == "open"))).scalar() or 0
    new_contacts = (await db.execute(select(func.count(ContactMessage.id)).where(ContactMessage.status == "new"))).scalar() or 0

    return AdminDashboardStats(
        total_users=total_users,
        active_users=active_users,
        new_users_30d=new_users_30d,
        users_by_plan=plan_counts,
        total_organizations=total_orgs,
        total_websites=total_sites,
        monitored_websites=monitored_sites,
        total_scans=total_scans,
        scans_today=scans_today,
        scans_this_month=scans_month,
        scan_success_rate=success_rate,
        scans_by_status=scans_by_status,
        active_subscriptions=active_subs,
        total_ai_generations=total_ai,
        open_support_tickets=open_tickets,
        new_contact_messages=new_contacts,
    )


# =========================================================================
# 2. User Management
# =========================================================================

async def list_admin_users(
    db: AsyncSession,
    search: Optional[str] = None,
    role: Optional[str] = None,
    is_active: Optional[bool] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[AdminUserItem], int]:
    """Lists users with filtering, pagination, and associated resource counts."""
    query = select(User)
    conditions = []

    if search:
        s = f"%{search.strip()}%"
        conditions.append(or_(User.email.ilike(s), User.name.ilike(s)))
    if role:
        conditions.append(User.role == role.lower())
    if is_active is not None:
        conditions.append(User.is_active == is_active)

    if conditions:
        query = query.where(and_(*conditions))

    # Count total matching
    count_stmt = select(func.count(User.id))
    if conditions:
        count_stmt = count_stmt.where(and_(*conditions))
    total_count = (await db.execute(count_stmt)).scalar() or 0

    # Paginate
    query = query.order_by(desc(User.created_at)).offset(offset).limit(limit)
    users = (await db.execute(query)).scalars().all()

    items: List[AdminUserItem] = []
    for u in users:
        org_name = None
        plan = u.role
        websites_cnt = 0
        scans_cnt = 0

        if u.organization_id:
            org = await db.get(Organization, u.organization_id)
            if org:
                org_name = org.name
                plan = await get_effective_plan(db, org.id, fallback_role=u.role)
                websites_cnt = (await db.execute(select(func.count(Website.id)).where(Website.organization_id == org.id))).scalar() or 0
                scans_cnt = (await db.execute(select(func.count(Scan.id)).where(Scan.organization_id == org.id))).scalar() or 0

        items.append(
            AdminUserItem(
                id=u.id,
                email=u.email,
                name=u.name,
                role=u.role,
                is_active=u.is_active,
                organization_id=u.organization_id,
                organization_name=org_name,
                plan=plan,
                websites_count=websites_cnt,
                scans_count=scans_cnt,
                created_at=u.created_at,
            )
        )
    return items, total_count


async def get_admin_user_detail(db: AsyncSession, user_id: uuid.UUID) -> Optional[AdminUserDetail]:
    """Retrieves detailed user profile with associated organization, websites, and scans."""
    user = await db.get(User, user_id)
    if not user:
        return None

    org_data = None
    sub_data = None
    usage_data = None
    sites_list = []
    recent_scans_list = []

    if user.organization_id:
        org = await db.get(Organization, user.organization_id)
        if org:
            org_data = {
                "id": str(org.id),
                "name": org.name,
                "type": org.type,
                "owner_id": str(org.owner_id) if org.owner_id else None,
            }

            sub_stmt = select(Subscription).where(Subscription.organization_id == org.id)
            sub = (await db.execute(sub_stmt)).scalar_one_or_none()
            if sub:
                sub_data = {
                    "plan": sub.plan,
                    "status": sub.status,
                    "stripe_customer_id": sub.stripe_customer_id,
                    "current_period_end": sub.current_period_end.isoformat() if sub.current_period_end else None,
                }

            period_month, _, _ = get_current_usage_period()
            use_stmt = select(UsageRecord).where(
                UsageRecord.organization_id == org.id,
                UsageRecord.period_month == period_month,
            )
            use = (await db.execute(use_stmt)).scalar_one_or_none()
            if use:
                usage_data = {
                    "period_month": use.period_month,
                    "scans_count": use.scans_count,
                    "ai_requests_count": use.ai_requests_count,
                }

            sites_stmt = select(Website).where(Website.organization_id == org.id).order_by(desc(Website.created_at)).limit(10)
            sites = (await db.execute(sites_stmt)).scalars().all()
            for s in sites:
                last_sc = await db.get(Scan, s.last_scan_id) if s.last_scan_id else None
                sites_list.append({
                    "id": str(s.id),
                    "domain": s.domain,
                    "score": last_sc.score if last_sc else None,
                    "status": s.status,
                    "created_at": s.created_at.isoformat() if s.created_at else None,
                })

            scans_stmt = select(Scan).where(Scan.organization_id == org.id).order_by(desc(Scan.created_at)).limit(10)
            scans = (await db.execute(scans_stmt)).scalars().all()
            for sc in scans:
                recent_scans_list.append({
                    "id": str(sc.id),
                    "domain": sc.domain,
                    "status": sc.status,
                    "score": sc.score,
                    "created_at": sc.created_at.isoformat() if sc.created_at else None,
                })

    return AdminUserDetail(
        id=user.id,
        email=user.email,
        name=user.name,
        role=user.role,
        is_active=user.is_active,
        organization_id=user.organization_id,
        organization=org_data,
        subscription=sub_data,
        usage=usage_data,
        websites=sites_list,
        recent_scans=recent_scans_list,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


async def update_user_status(
    db: AsyncSession,
    admin_user: User,
    user_id: uuid.UUID,
    is_active: bool,
    reason: Optional[str] = None,
) -> Optional[User]:
    """Suspends or unsuspends a user account and records an audit log entry."""
    user = await db.get(User, user_id)
    if not user:
        return None

    prev_state = user.is_active
    user.is_active = is_active
    await db.commit()
    await db.refresh(user)

    action = "USER_ACTIVATED" if is_active else "USER_SUSPENDED"
    await record_audit_event(
        db=db,
        action=action,
        entity_type="USER",
        organization_id=user.organization_id,
        user_id=admin_user.id,
        entity_id=str(user.id),
        metadata={
            "target_email": user.email,
            "previous_state": prev_state,
            "new_state": is_active,
            "reason": reason or "Administrative action",
        },
    )
    return user


async def delete_user(db: AsyncSession, admin_user: User, user_id: uuid.UUID) -> bool:
    """Safely deletes a user and records an audit log entry."""
    user = await db.get(User, user_id)
    if not user:
        return False

    email = user.email
    org_id = user.organization_id

    await db.delete(user)
    await db.commit()

    await record_audit_event(
        db=db,
        action="USER_DELETED",
        entity_type="USER",
        organization_id=org_id,
        user_id=admin_user.id,
        entity_id=str(user_id),
        metadata={"deleted_email": email},
    )
    return True


# =========================================================================
# 3. Organization Management
# =========================================================================

async def list_admin_organizations(
    db: AsyncSession,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[AdminOrgItem], int]:
    """Lists organizations across tenants with member, website, and scan counts."""
    query = select(Organization)
    if search:
        query = query.where(Organization.name.ilike(f"%{search.strip()}%"))

    count_stmt = select(func.count(Organization.id))
    if search:
        count_stmt = count_stmt.where(Organization.name.ilike(f"%{search.strip()}%"))
    total = (await db.execute(count_stmt)).scalar() or 0

    query = query.order_by(desc(Organization.created_at)).offset(offset).limit(limit)
    orgs = (await db.execute(query)).scalars().all()

    items: List[AdminOrgItem] = []
    for org in orgs:
        owner_email = None
        if org.owner_id:
            owner = await db.get(User, org.owner_id)
            if owner:
                owner_email = owner.email

        plan = await get_effective_plan(db, org.id)
        m_count = (await db.execute(select(func.count(OrganizationMember.id)).where(OrganizationMember.organization_id == org.id))).scalar() or 0
        w_count = (await db.execute(select(func.count(Website.id)).where(Website.organization_id == org.id))).scalar() or 0
        s_count = (await db.execute(select(func.count(Scan.id)).where(Scan.organization_id == org.id))).scalar() or 0

        period_month, _, _ = get_current_usage_period()
        use_row = (await db.execute(
            select(UsageRecord).where(UsageRecord.organization_id == org.id, UsageRecord.period_month == period_month)
        )).scalar_one_or_none()
        ai_cnt = use_row.ai_requests_count if use_row else 0

        items.append(
            AdminOrgItem(
                id=org.id,
                name=org.name,
                type=org.type,
                owner_id=org.owner_id,
                owner_email=owner_email,
                plan=plan,
                members_count=m_count,
                websites_count=w_count,
                scans_count=s_count,
                ai_requests_count=ai_cnt,
                created_at=org.created_at,
            )
        )
    return items, total


# =========================================================================
# 4. Website Management
# =========================================================================

async def list_admin_websites(
    db: AsyncSession,
    search: Optional[str] = None,
    org_id: Optional[uuid.UUID] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[AdminWebsiteItem], int]:
    """Lists registered websites across all tenants."""
    query = select(Website)
    conditions = []
    if search:
        conditions.append(Website.domain.ilike(f"%{search.strip()}%"))
    if org_id:
        conditions.append(Website.organization_id == org_id)

    if conditions:
        query = query.where(and_(*conditions))

    count_stmt = select(func.count(Website.id))
    if conditions:
        count_stmt = count_stmt.where(and_(*conditions))
    total = (await db.execute(count_stmt)).scalar() or 0

    query = query.order_by(desc(Website.created_at)).offset(offset).limit(limit)
    sites = (await db.execute(query)).scalars().all()

    items: List[AdminWebsiteItem] = []
    for s in sites:
        org = await db.get(Organization, s.organization_id)
        org_name = org.name if org else "Unknown"
        plan = await get_effective_plan(db, s.organization_id)

        # Check monitoring
        mon_stmt = select(Monitoring).where(Monitoring.website_id == s.id)
        mon = (await db.execute(mon_stmt)).scalar_one_or_none()
        mon_enabled = mon.enabled if mon else False
        mon_freq = mon.frequency if mon else None

        last_scan = await db.get(Scan, s.last_scan_id) if s.last_scan_id else None
        last_scan_score = last_scan.score if last_scan else None
        last_scan_at = last_scan.created_at if last_scan else s.created_at

        scans_count = (await db.execute(select(func.count(Scan.id)).where(Scan.website_id == s.id))).scalar() or 0

        items.append(
            AdminWebsiteItem(
                id=s.id,
                domain=s.domain,
                normalized_domain=s.normalized_domain,
                organization_id=s.organization_id,
                organization_name=org_name,
                plan=plan,
                status=s.status,
                last_scan_score=last_scan_score,
                last_scan_at=last_scan_at,
                monitoring_enabled=mon_enabled,
                monitoring_frequency=mon_freq,
                scans_count=scans_count,
                created_at=s.created_at,
            )
        )
    return items, total


async def force_scan_website(db: AsyncSession, admin_user: User, website_id: uuid.UUID) -> Optional[Scan]:
    """Triggers an administrative force-scan using the existing Celery/scanner pipeline."""
    site = await db.get(Website, website_id)
    if not site:
        return None

    scan = Scan(
        id=uuid.uuid4(),
        website_id=site.id,
        organization_id=site.organization_id,
        requested_by_user_id=admin_user.id,
        domain=site.domain,
        normalized_domain=site.normalized_domain,
        status="queued",
    )
    db.add(scan)
    await db.commit()
    await db.refresh(scan)

    # Queue using existing Celery worker task or fallback to sync runner
    try:
        effective_plan = await get_effective_plan(
            db,
            site.organization_id,
            fallback_role=getattr(admin_user, "role", None),
        )
        dispatch_scan_task(scan_website_task, args=[str(scan.id)], plan=effective_plan)
    except Exception as e:
        logger.warning(f"Celery queue unavailable, falling back to sync execution: {e}")
        sync_db = get_sync_db()
        try:
            execute_scan_job(scan.id, sync_db)
        finally:
            sync_db.close()

    await record_audit_event(
        db=db,
        action="ADMIN_FORCE_SCAN",
        entity_type="WEBSITE",
        organization_id=site.organization_id,
        user_id=admin_user.id,
        entity_id=str(site.id),
        metadata={"scan_id": str(scan.id), "domain": site.domain},
    )
    return scan


async def delete_admin_website(db: AsyncSession, admin_user: User, website_id: uuid.UUID) -> bool:
    """Removes a website across tenant boundaries with proper audit recording."""
    site = await db.get(Website, website_id)
    if not site:
        return False

    domain = site.domain
    org_id = site.organization_id

    await db.delete(site)
    await db.commit()

    await record_audit_event(
        db=db,
        action="ADMIN_DELETE_WEBSITE",
        entity_type="WEBSITE",
        organization_id=org_id,
        user_id=admin_user.id,
        entity_id=str(website_id),
        metadata={"deleted_domain": domain},
    )
    return True


# =========================================================================
# 5. Scan & Queue Management
# =========================================================================

def sanitize_scan_error(raw_error: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    """
    Transforms any raw internal exception or scanner failure string into a sanitized,
    administrator-safe error representation with a standardized safe error code.
    Guarantees no raw Python tracebacks, filesystem paths, SQL queries, credentials,
    API keys, or internal tokens are returned to the client.
    """
    if not raw_error or not raw_error.strip():
        return None, None

    lower_err = raw_error.lower()

    # 1. Detect common security scanner failure states
    if "timeout" in lower_err or "timed out" in lower_err:
        return "Connection to target host timed out during security check probing.", "SCAN_TIMEOUT"
    elif "connection refused" in lower_err or "connectcallfailed" in lower_err:
        return "Target host refused network connection on probed ports.", "CONNECTION_REFUSED"
    elif "name or service not known" in lower_err or "nxdomain" in lower_err or "dns" in lower_err or "getaddrinfo" in lower_err:
        return "DNS resolution failed: Domain could not be resolved to an active IP address.", "DNS_RESOLUTION_FAILED"
    elif "sslv3" in lower_err or "tlsv1" in lower_err or "certificate" in lower_err or "ssl" in lower_err or "handshake" in lower_err:
        return "SSL/TLS handshake failed or invalid certificate chain encountered.", "SSL_HANDSHAKE_ERROR"
    elif "quota" in lower_err:
        return "Scan slot capacity or execution quota limit was reached.", "QUOTA_EXCEEDED"
    elif "ssrf" in lower_err or "private ip" in lower_err or "forbidden address" in lower_err or "blocked" in lower_err:
        return "Target resolves to a restricted or non-routable network address.", "RESTRICTED_TARGET"
    elif any(term in lower_err for term in ("traceback", "syntaxerror", "attributeerror", "typeerror", "keyerror", "psycopg", "asyncpg", "sqlalchemy", "select ", "insert ", "update ")):
        # Internal server-side or database/code failure: strip all internal diagnostics
        return "An internal scanner execution exception occurred. Diagnostic details recorded securely in server logs.", "INTERNAL_SCANNER_FAULT"
    else:
        # Generic message: strip paths, tokens, query params, stack snippets
        import re
        cleaned = re.sub(r'[A-Za-z]:\\[\w\\\.-]+', '[path]', raw_error)
        cleaned = re.sub(r'/(?:[\w\.-]+/)+[\w\.-]+', '[path]', cleaned)
        cleaned = re.sub(r'(gsk_|AIza|Bearer\s+|token=|password=|secret=)[\w-]+', '[redacted]', cleaned, flags=re.IGNORECASE)
        lines = [l.strip() for l in cleaned.splitlines() if l.strip()]
        first_line = lines[0] if lines else "Scan execution terminated unexpectedly."
        if len(first_line) > 200:
            first_line = first_line[:197] + "..."
        return first_line, "SCAN_EXECUTION_ERROR"


async def list_admin_scans(
    db: AsyncSession,
    status: Optional[str] = None,
    org_id: Optional[uuid.UUID] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[AdminScanItem], int]:
    """Lists scans across all tenants with detailed metrics and error states."""
    query = select(Scan)
    conditions = []
    if status:
        conditions.append(Scan.status == status.lower())
    if org_id:
        conditions.append(Scan.organization_id == org_id)
    if search:
        conditions.append(Scan.domain.ilike(f"%{search.strip()}%"))

    if conditions:
        query = query.where(and_(*conditions))

    count_stmt = select(func.count(Scan.id))
    if conditions:
        count_stmt = count_stmt.where(and_(*conditions))
    total = (await db.execute(count_stmt)).scalar() or 0

    query = query.order_by(desc(Scan.created_at)).offset(offset).limit(limit)
    scans = (await db.execute(query)).scalars().all()

    items: List[AdminScanItem] = []
    for sc in scans:
        org = await db.get(Organization, sc.organization_id)
        org_name = org.name if org else "Unknown"

        # Count checks
        checks_cnt = (await db.execute(select(func.count(ScanCheck.id)).where(ScanCheck.scan_id == sc.id))).scalar() or 0
        crit_cnt = (await db.execute(select(func.count(ScanCheck.id)).where(ScanCheck.scan_id == sc.id, ScanCheck.severity == "critical"))).scalar() or 0
        high_cnt = (await db.execute(select(func.count(ScanCheck.id)).where(ScanCheck.scan_id == sc.id, ScanCheck.severity == "high"))).scalar() or 0

        sanitized_msg, safe_code = sanitize_scan_error(sc.error_message)

        items.append(
            AdminScanItem(
                id=sc.id,
                domain=sc.domain,
                organization_id=sc.organization_id,
                organization_name=org_name,
                status=sc.status,
                score=sc.score,
                risk_level=sc.risk_level,
                scan_duration_ms=sc.scan_duration_ms,
                error_message=sanitized_msg,
                safe_error_code=safe_code,
                findings_count=checks_cnt,
                critical_count=crit_cnt,
                high_count=high_cnt,
                created_at=sc.created_at,
            )
        )
    return items, total


async def delete_admin_scan(db: AsyncSession, admin_user: User, scan_id: uuid.UUID) -> bool:
    """Safely removes a scan record without breaking historical reports."""
    scan = await db.get(Scan, scan_id)
    if not scan:
        return False

    org_id = scan.organization_id
    domain = scan.domain

    await db.delete(scan)
    await db.commit()

    await record_audit_event(
        db=db,
        action="ADMIN_DELETE_SCAN",
        entity_type="SCAN",
        organization_id=org_id,
        user_id=admin_user.id,
        entity_id=str(scan_id),
        metadata={"deleted_domain": domain},
    )
    return True


# =========================================================================
# 6. Subscription, Billing Operations & Manual Plan Override
# =========================================================================

def _mask_identifier(value: Optional[str]) -> Optional[str]:
    """Masks an external payment gateway identifier while preserving prefix/suffix visibility."""
    if not value:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    if len(raw) <= 6:
        return f"***{raw[-2:]}" if len(raw) > 2 else "***"
    if "_" in raw:
        prefix, rest = raw.split("_", 1)
        if len(rest) > 4:
            return f"{prefix}_***{rest[-4:]}"
    return f"{raw[:3]}***{raw[-4:]}"


def _mask_email_address(value: Optional[str]) -> str:
    """Masks recipient email addresses for admin billing/email operational views."""
    if not value or "@" not in str(value):
        return "***"
    local, domain = str(value).strip().split("@", 1)
    if len(local) <= 2:
        masked_local = f"{local[:1]}***"
    else:
        masked_local = f"{local[:2]}***"
    return f"{masked_local}@{domain}"


def _build_subscription_capabilities(
    sub: Subscription,
    has_dodo_checkout_context: bool = False,
) -> AdminSubscriptionCapabilities:
    """Computes truthful provider-isolated operational capabilities for a subscription."""
    provider = (sub.provider or "none").lower()
    sub_status = (sub.status or "").lower()
    plan = (sub.plan or "free").lower()

    can_reconcile = False
    reconcile_reason: Optional[str] = None
    if provider == "dodo":
        if sub.provider_subscription_id or has_dodo_checkout_context:
            can_reconcile = True
        else:
            reconcile_reason = "No Dodo subscription ID or checkout session reference is attached to reconcile."
    elif provider == "razorpay":
        reconcile_reason = (
            "Razorpay state syncs via signed webhooks and checkout callbacks; "
            "direct admin polling is not enabled for Razorpay."
        )
    elif provider == "stripe":
        reconcile_reason = "Legacy Stripe API polling is disabled."
    else:
        reconcile_reason = "Free plan ('none') is not linked to an external billing gateway."

    can_cancel_period_end = False
    can_cancel_immediate = False
    cancel_reason: Optional[str] = None
    allowed_cancel_statuses = (
        ("active", "trialing", "past_due", "on_hold")
        if provider == "dodo"
        else ("active", "trialing", "past_due")
    )
    is_non_dev = settings.ENVIRONMENT.lower() in ("production", "prod", "staging")
    if plan == "free" or provider == "none":
        cancel_reason = "Organization is currently on the Free plan."
    elif provider == "stripe" and (
        is_non_dev
        or not getattr(settings, "ENABLE_STRIPE", False)
        or not settings.STRIPE_SECRET_KEY
        or settings.STRIPE_SECRET_KEY.startswith("sk_test_placeholder")
    ) and (not settings.STRIPE_SECRET_KEY or settings.STRIPE_SECRET_KEY.startswith("sk_test_placeholder") or not getattr(settings, "ENABLE_STRIPE", False)):
        cancel_reason = "Legacy Stripe cancellation is disabled without active Stripe API credentials."
    elif provider == "dodo" and (not settings.DODO_API_KEY or "placeholder" in str(settings.DODO_API_KEY).lower()):
        cancel_reason = "Dodo Payments credentials are not configured; gateway cancellation unavailable."
    elif provider == "razorpay" and is_non_dev and (
        not settings.RAZORPAY_KEY_ID
        or not settings.RAZORPAY_KEY_SECRET
        or "placeholder" in str(settings.RAZORPAY_KEY_ID).lower()
        or "placeholder" in str(settings.RAZORPAY_KEY_SECRET).lower()
    ):
        cancel_reason = "Razorpay credentials are not configured; gateway cancellation unavailable."
    elif sub_status not in allowed_cancel_statuses:
        cancel_reason = f"Subscription status '{sub.status}' is not eligible for active cancellation."
    else:
        can_cancel_immediate = True
        if sub.cancel_at_period_end:
            can_cancel_period_end = False
            cancel_reason = "Period-end cancellation is already scheduled; immediate cancellation remains available."
        else:
            can_cancel_period_end = True

    return AdminSubscriptionCapabilities(
        can_override_plan=True,
        can_reconcile=can_reconcile,
        reconcile_reason=reconcile_reason,
        can_cancel_period_end=can_cancel_period_end,
        can_cancel_immediate=can_cancel_immediate,
        cancel_reason=cancel_reason,
        can_refund=False,
    )


async def _query_admin_subscriptions(
    db: AsyncSession,
    *,
    search: Optional[str] = None,
    plan: Optional[str] = None,
    status_filter: Optional[str] = None,
    provider: Optional[str] = None,
    currency: Optional[str] = None,
    billing_interval: Optional[str] = None,
    cancel_at_period_end: Optional[bool] = None,
    has_failed_webhook: Optional[bool] = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[AdminSubscriptionItem], int]:
    """Queries filtered, sorted, paginated subscriptions with batched usage and failed-webhook counts."""
    filters = []
    if plan and plan != "all":
        filters.append(Subscription.plan == plan.strip().lower())
    if status_filter and status_filter != "all":
        filters.append(Subscription.status == status_filter.strip().lower())
    if provider and provider != "all":
        filters.append(Subscription.provider == provider.strip().lower())
    if currency and currency != "all":
        filters.append(func.lower(Subscription.currency) == currency.strip().lower())
    if billing_interval and billing_interval != "all":
        filters.append(func.lower(Subscription.billing_interval) == billing_interval.strip().lower())
    if cancel_at_period_end is not None:
        filters.append(Subscription.cancel_at_period_end == cancel_at_period_end)
    if has_failed_webhook is True:
        failed_org_sq = (
            select(PaymentWebhookEvent.organization_id)
            .where(
                PaymentWebhookEvent.organization_id.is_not(None),
                PaymentWebhookEvent.processing_status == "failed",
            )
            .distinct()
        )
        filters.append(Subscription.organization_id.in_(failed_org_sq))

    if search and search.strip():
        q = search.strip()
        like_q = f"%{q}%"
        search_clauses = [
            Organization.name.ilike(like_q),
            User.email.ilike(like_q),
            Subscription.provider_customer_id.ilike(like_q),
            Subscription.provider_subscription_id.ilike(like_q),
            Subscription.razorpay_customer_id.ilike(like_q),
            Subscription.razorpay_subscription_id.ilike(like_q),
            Subscription.stripe_customer_id.ilike(like_q),
            Subscription.stripe_subscription_id.ilike(like_q),
        ]
        try:
            parsed_uuid = uuid.UUID(q)
            search_clauses.append(Subscription.id == parsed_uuid)
            search_clauses.append(Subscription.organization_id == parsed_uuid)
        except ValueError:
            pass
        filters.append(or_(*search_clauses))

    base_from = (
        select(
            Subscription,
            Organization.name.label("org_name"),
            User.email.label("owner_email"),
        )
        .outerjoin(Organization, Subscription.organization_id == Organization.id)
        .outerjoin(User, Organization.owner_id == User.id)
    )
    count_stmt = (
        select(func.count(Subscription.id))
        .select_from(Subscription)
        .outerjoin(Organization, Subscription.organization_id == Organization.id)
        .outerjoin(User, Organization.owner_id == User.id)
    )
    if filters:
        base_from = base_from.where(*filters)
        count_stmt = count_stmt.where(*filters)

    total = int((await db.execute(count_stmt)).scalar() or 0)

    sort_col_map = {
        "created_at": Subscription.created_at,
        "updated_at": Subscription.updated_at,
        "current_period_end": Subscription.current_period_end,
        "amount_cents": Subscription.amount_cents,
        "plan": Subscription.plan,
        "status": Subscription.status,
    }
    sort_col = sort_col_map.get((sort_by or "created_at").lower(), Subscription.created_at)
    order_expr = asc(sort_col) if (sort_dir or "desc").lower() == "asc" else desc(sort_col)

    rows = (
        await db.execute(base_from.order_by(order_expr, desc(Subscription.created_at)).offset(offset).limit(limit))
    ).all()

    if not rows:
        return [], total

    org_ids = [r[0].organization_id for r in rows]
    period_month, _, _ = get_current_usage_period()

    usage_rows = (
        await db.execute(
            select(UsageRecord).where(
                UsageRecord.organization_id.in_(org_ids),
                UsageRecord.period_month == period_month,
            )
        )
    ).scalars().all()
    usage_map = {u.organization_id: u.scans_count for u in usage_rows}

    failed_rows = (
        await db.execute(
            select(PaymentWebhookEvent.organization_id, func.count(PaymentWebhookEvent.id))
            .where(
                PaymentWebhookEvent.organization_id.in_(org_ids),
                PaymentWebhookEvent.processing_status == "failed",
            )
            .group_by(PaymentWebhookEvent.organization_id)
        )
    ).all()
    failed_map = {r[0]: int(r[1]) for r in failed_rows}

    items: List[AdminSubscriptionItem] = []
    for s, org_name, owner_email in rows:
        plan_cfg = get_plan_config(s.plan)
        items.append(
            AdminSubscriptionItem(
                id=s.id,
                organization_id=s.organization_id,
                organization_name=org_name or "Unknown Organization",
                plan=s.plan,
                status=s.status,
                stripe_customer_id=_mask_identifier(s.stripe_customer_id),
                stripe_subscription_id=_mask_identifier(s.stripe_subscription_id),
                current_period_start=s.current_period_start,
                current_period_end=s.current_period_end,
                cancel_at_period_end=bool(s.cancel_at_period_end),
                scans_used=usage_map.get(s.organization_id, 0),
                scans_limit=plan_cfg.get("max_scans_per_month", 10),
                created_at=s.created_at,
                owner_email=owner_email,
                provider=(s.provider or "none").lower(),
                currency=(s.currency or "inr").lower(),
                billing_interval=(s.billing_interval or "month").lower(),
                amount_cents=s.amount_cents,
                provider_customer_id_masked=_mask_identifier(s.provider_customer_id),
                provider_subscription_id_masked=_mask_identifier(s.provider_subscription_id),
                razorpay_subscription_id_masked=_mask_identifier(s.razorpay_subscription_id),
                last_webhook_event_at=s.last_webhook_event_at,
                last_payment_succeeded_at=s.last_payment_succeeded_at,
                updated_at=s.updated_at,
                failed_webhook_count=failed_map.get(s.organization_id, 0),
            )
        )
    return items, total


async def list_admin_subscriptions(
    db: AsyncSession,
    limit: int = 50,
    offset: int = 0,
    search: Optional[str] = None,
    plan: Optional[str] = None,
    status: Optional[str] = None,
    provider: Optional[str] = None,
    currency: Optional[str] = None,
) -> List[AdminSubscriptionItem]:
    """Lists subscriptions with billing plan, period, and usage (backward-compatible list endpoint)."""
    items, _ = await _query_admin_subscriptions(
        db,
        search=search,
        plan=plan,
        status_filter=status,
        provider=provider,
        currency=currency,
        limit=limit,
        offset=offset,
    )
    return items


async def list_admin_subscriptions_directory(
    db: AsyncSession,
    *,
    search: Optional[str] = None,
    plan: Optional[str] = None,
    status_filter: Optional[str] = None,
    provider: Optional[str] = None,
    currency: Optional[str] = None,
    billing_interval: Optional[str] = None,
    cancel_at_period_end: Optional[bool] = None,
    has_failed_webhook: Optional[bool] = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    limit: int = 25,
    offset: int = 0,
) -> AdminSubscriptionDirectoryResponse:
    """Returns paginated, filtered, sorted admin subscriptions directory."""
    items, total = await _query_admin_subscriptions(
        db,
        search=search,
        plan=plan,
        status_filter=status_filter,
        provider=provider,
        currency=currency,
        billing_interval=billing_interval,
        cancel_at_period_end=cancel_at_period_end,
        has_failed_webhook=has_failed_webhook,
        sort_by=sort_by,
        sort_dir=sort_dir,
        limit=limit,
        offset=offset,
    )
    return AdminSubscriptionDirectoryResponse(items=items, total=total, limit=limit, offset=offset)


async def get_admin_subscription_overview(db: AsyncSession) -> AdminSubscriptionOverviewResponse:
    """Computes live subscription and billing operational metrics with strictly separated currencies."""
    now = datetime.now(timezone.utc)
    thirty_days_ago = now - timedelta(days=30)

    total_subscriptions = int((await db.execute(select(func.count(Subscription.id)))).scalar() or 0)
    active_paid = int(
        (
            await db.execute(
                select(func.count(Subscription.id)).where(
                    Subscription.plan != "free",
                    Subscription.status.in_(["active", "trialing"]),
                )
            )
        ).scalar()
        or 0
    )
    cancel_scheduled = int(
        (
            await db.execute(
                select(func.count(Subscription.id)).where(Subscription.cancel_at_period_end == True)
            )
        ).scalar()
        or 0
    )
    past_due_or_hold = int(
        (
            await db.execute(
                select(func.count(Subscription.id)).where(
                    Subscription.status.in_(["past_due", "on_hold", "unpaid"])
                )
            )
        ).scalar()
        or 0
    )
    failed_webhooks = int(
        (
            await db.execute(
                select(func.count(PaymentWebhookEvent.id)).where(
                    PaymentWebhookEvent.processing_status == "failed"
                )
            )
        ).scalar()
        or 0
    )
    failed_payments_30d = int(
        (
            await db.execute(
                select(func.count(PaymentTransaction.id)).where(
                    PaymentTransaction.status == "failed",
                    PaymentTransaction.created_at >= thirty_days_ago,
                )
            )
        ).scalar()
        or 0
    )
    disputed_open = int(
        (
            await db.execute(
                select(func.count(PaymentTransaction.id)).where(
                    PaymentTransaction.dispute_status.in_(["opened", "challenged", "open", "needs_response"])
                )
            )
        ).scalar()
        or 0
    )

    plan_rows = (
        await db.execute(select(Subscription.plan, func.count(Subscription.id)).group_by(Subscription.plan))
    ).all()
    by_plan = {str(r[0] or "free").lower(): int(r[1]) for r in plan_rows}

    status_rows = (
        await db.execute(select(Subscription.status, func.count(Subscription.id)).group_by(Subscription.status))
    ).all()
    by_status = {str(r[0] or "unknown").lower(): int(r[1]) for r in status_rows}

    prov_rows = (
        await db.execute(select(Subscription.provider, func.count(Subscription.id)).group_by(Subscription.provider))
    ).all()
    by_provider = {str(r[0] or "none").lower(): int(r[1]) for r in prov_rows}

    # Strictly isolated INR vs USD currency metrics (never cross-summed)
    active_by_curr_rows = (
        await db.execute(
            select(func.lower(Subscription.currency), func.count(Subscription.id))
            .where(Subscription.plan != "free", Subscription.status.in_(["active", "trialing"]))
            .group_by(func.lower(Subscription.currency))
        )
    ).all()
    active_by_curr = {str(r[0] or "inr"): int(r[1]) for r in active_by_curr_rows}

    succeeded_vol_rows = (
        await db.execute(
            select(func.lower(PaymentTransaction.currency), func.coalesce(func.sum(PaymentTransaction.amount), 0))
            .where(
                PaymentTransaction.status == "succeeded",
                PaymentTransaction.created_at >= thirty_days_ago,
            )
            .group_by(func.lower(PaymentTransaction.currency))
        )
    ).all()
    succeeded_vol = {str(r[0] or "inr"): int(r[1] or 0) for r in succeeded_vol_rows}

    refunded_vol_rows = (
        await db.execute(
            select(
                func.lower(PaymentTransaction.currency),
                func.coalesce(
                    func.sum(func.coalesce(PaymentTransaction.refund_amount, PaymentTransaction.amount)),
                    0,
                ),
            )
            .where(
                PaymentTransaction.status == "refunded",
                PaymentTransaction.created_at >= thirty_days_ago,
            )
            .group_by(func.lower(PaymentTransaction.currency))
        )
    ).all()
    refunded_vol = {str(r[0] or "inr"): int(r[1] or 0) for r in refunded_vol_rows}

    currencies_seen = ["inr", "usd"]
    for extra in sorted((set(active_by_curr) | set(succeeded_vol) | set(refunded_vol)) - {"inr", "usd"}):
        currencies_seen.append(extra)

    currency_breakdown = [
        AdminSubscriptionCurrencyVolume(
            currency=curr,
            active_paid_count=active_by_curr.get(curr, 0),
            succeeded_volume_30d_minor=succeeded_vol.get(curr, 0),
            refunded_volume_30d_minor=refunded_vol.get(curr, 0),
        )
        for curr in currencies_seen
    ]

    return AdminSubscriptionOverviewResponse(
        total_subscriptions=total_subscriptions,
        active_paid_subscriptions=active_paid,
        cancel_at_period_end_count=cancel_scheduled,
        past_due_or_on_hold_count=past_due_or_hold,
        failed_webhooks_count=failed_webhooks,
        failed_payments_30d_count=failed_payments_30d,
        disputed_open_count=disputed_open,
        by_plan=by_plan,
        by_status=by_status,
        by_provider=by_provider,
        currency_breakdown=currency_breakdown,
    )


async def get_admin_subscription_detail(
    db: AsyncSession,
    *,
    subscription_id: uuid.UUID,
) -> Optional[AdminSubscriptionDetailResponse]:
    """Loads full sanitized inspection context for one organization's subscription."""
    sub = await db.get(Subscription, subscription_id)
    if not sub:
        return None

    org = await db.get(Organization, sub.organization_id)
    owner = await db.get(User, org.owner_id) if (org and org.owner_id) else None

    websites_count = int(
        (
            await db.execute(
                select(func.count(Website.id)).where(Website.organization_id == sub.organization_id)
            )
        ).scalar()
        or 0
    )

    period_month, _, _ = get_current_usage_period()
    usage_row = (
        await db.execute(
            select(UsageRecord).where(
                UsageRecord.organization_id == sub.organization_id,
                UsageRecord.period_month == period_month,
            )
        )
    ).scalar_one_or_none()
    scans_used = usage_row.scans_count if usage_row else 0
    plan_cfg = get_plan_config(sub.plan)

    tx_rows = (
        await db.execute(
            select(PaymentTransaction)
            .where(PaymentTransaction.organization_id == sub.organization_id)
            .order_by(desc(PaymentTransaction.created_at))
            .limit(25)
        )
    ).scalars().all()

    webhook_filters = [PaymentWebhookEvent.organization_id == sub.organization_id]
    if sub.provider_subscription_id:
        webhook_filters.append(PaymentWebhookEvent.provider_subscription_id == sub.provider_subscription_id)
    if sub.provider_customer_id:
        webhook_filters.append(PaymentWebhookEvent.provider_customer_id == sub.provider_customer_id)

    wh_rows = (
        await db.execute(
            select(PaymentWebhookEvent)
            .where(or_(*webhook_filters))
            .order_by(desc(PaymentWebhookEvent.received_at))
            .limit(25)
        )
    ).scalars().all()

    failed_webhook_count = sum(1 for w in wh_rows if w.processing_status == "failed")

    email_rows = (
        await db.execute(
            select(EmailDelivery)
            .where(
                EmailDelivery.organization_id == sub.organization_id,
                or_(
                    EmailDelivery.category == "billing",
                    EmailDelivery.template_id.ilike("billing_%"),
                ),
            )
            .order_by(desc(EmailDelivery.created_at))
            .limit(15)
        )
    ).scalars().all()

    audit_rows = (
        await db.execute(
            select(AuditLog, User.email)
            .outerjoin(User, AuditLog.user_id == User.id)
            .where(
                or_(
                    AuditLog.organization_id == sub.organization_id,
                    AuditLog.entity_id.in_([str(sub.id), str(sub.organization_id)]),
                )
            )
            .order_by(desc(AuditLog.created_at))
            .limit(25)
        )
    ).all()

    has_dodo_checkout_context = any(
        a.action == "CHECKOUT_INITIATED"
        and str((a.metadata_json or {}).get("provider") or "").lower() == "dodo"
        for a, _ in audit_rows
    )

    sub_item = AdminSubscriptionItem(
        id=sub.id,
        organization_id=sub.organization_id,
        organization_name=org.name if org else "Unknown Organization",
        plan=sub.plan,
        status=sub.status,
        stripe_customer_id=_mask_identifier(sub.stripe_customer_id),
        stripe_subscription_id=_mask_identifier(sub.stripe_subscription_id),
        current_period_start=sub.current_period_start,
        current_period_end=sub.current_period_end,
        cancel_at_period_end=bool(sub.cancel_at_period_end),
        scans_used=scans_used,
        scans_limit=plan_cfg.get("max_scans_per_month", 10),
        created_at=sub.created_at,
        owner_email=owner.email if owner else None,
        provider=(sub.provider or "none").lower(),
        currency=(sub.currency or "inr").lower(),
        billing_interval=(sub.billing_interval or "month").lower(),
        amount_cents=sub.amount_cents,
        provider_customer_id_masked=_mask_identifier(sub.provider_customer_id),
        provider_subscription_id_masked=_mask_identifier(sub.provider_subscription_id),
        razorpay_subscription_id_masked=_mask_identifier(sub.razorpay_subscription_id),
        last_webhook_event_at=sub.last_webhook_event_at,
        last_payment_succeeded_at=sub.last_payment_succeeded_at,
        updated_at=sub.updated_at,
        failed_webhook_count=failed_webhook_count,
    )

    tx_summaries = [
        AdminPaymentTransactionSummary(
            id=tx.id,
            provider=tx.provider,
            provider_payment_id_masked=_mask_identifier(tx.provider_payment_id) or "***",
            provider_subscription_id_masked=_mask_identifier(tx.provider_subscription_id),
            amount=tx.amount,
            currency=tx.currency,
            status=tx.status,
            plan=tx.plan,
            billing_interval=tx.billing_interval,
            payment_method=tx.payment_method,
            error_code=tx.error_code,
            error_description=tx.error_description,
            refund_id_masked=_mask_identifier(tx.refund_id),
            refund_amount=tx.refund_amount,
            gross_amount_minor=tx.gross_amount_minor,
            tax_amount_minor=tx.tax_amount_minor,
            discount_amount_minor=tx.discount_amount_minor,
            net_amount_minor=tx.net_amount_minor,
            dispute_status=tx.dispute_status,
            disputed_amount_minor=tx.disputed_amount_minor,
            payment_succeeded_at=tx.payment_succeeded_at,
            created_at=tx.created_at,
        )
        for tx in tx_rows
    ]

    wh_summaries: List[AdminWebhookEventSummary] = []
    for wh in wh_rows:
        wh_meta = sanitize_metadata(wh.safe_metadata or {})
        can_retry = False
        retry_reason: Optional[str] = None
        if wh.processing_status == "failed":
            if (wh.provider or "").lower() == "dodo" and (
                wh.provider_subscription_id
                or wh_meta.get("checkout_session_id")
                or wh.provider_payment_id
            ):
                can_retry = True
            else:
                retry_reason = (
                    "Raw webhook payloads are not stored for replay; re-send from provider dashboard."
                )
        else:
            retry_reason = f"Webhook is already in status '{wh.processing_status}'."
        wh_summaries.append(
            AdminWebhookEventSummary(
                id=wh.id,
                provider=wh.provider,
                provider_event_id_masked=_mask_identifier(wh.provider_event_id) or "***",
                event_type=wh.event_type,
                processing_status=wh.processing_status,
                attempt_count=wh.attempt_count,
                last_error_code=wh.last_error_code,
                received_at=wh.received_at,
                processed_at=wh.processed_at,
                safe_metadata=wh_meta,
                can_retry_resync=can_retry,
                retry_disabled_reason=retry_reason,
            )
        )

    email_summaries = [
        AdminBillingEmailDeliverySummary(
            id=ed.id,
            recipient_email_masked=_mask_email_address(ed.recipient_email),
            template_id=ed.template_id,
            category=ed.category,
            status=ed.status,
            attempt_count=ed.attempt_count,
            is_retryable_failure=bool(ed.is_retryable_failure),
            last_error_code=ed.last_error_code,
            sent_at=ed.sent_at,
            delivered_at=ed.delivered_at,
            failed_at=ed.failed_at,
            created_at=ed.created_at,
        )
        for ed in email_rows
    ]

    audit_summaries = [
        AdminAuditLogItem(
            id=a.id,
            user_id=a.user_id,
            user_email=user_email,
            organization_id=a.organization_id,
            action=a.action,
            entity_type=a.entity_type,
            entity_id=a.entity_id,
            metadata_json=sanitize_metadata(a.metadata_json),
            ip_address=a.ip_address,
            created_at=a.created_at,
        )
        for a, user_email in audit_rows
    ]

    return AdminSubscriptionDetailResponse(
        subscription=sub_item,
        organization_type=org.type if org else "personal",
        onboarding_status=getattr(org, "onboarding_status", "completed") if org else "completed",
        owner_id=org.owner_id if org else None,
        owner_email=owner.email if owner else None,
        websites_count=websites_count,
        entitlements={
            "plan": sub.plan,
            "max_websites": plan_cfg.get("max_websites", 1),
            "max_scans_per_month": plan_cfg.get("max_scans_per_month", 10),
            "used_websites": websites_count,
            "used_scans": scans_used,
        },
        capabilities=_build_subscription_capabilities(
            sub, has_dodo_checkout_context=has_dodo_checkout_context
        ),
        transactions=tx_summaries,
        webhook_events=wh_summaries,
        email_deliveries=email_summaries,
        audit_logs=audit_summaries,
    )


def _apply_authoritative_dodo_subscription_snapshot(
    sub: Subscription,
    remote_data: Dict[str, Any],
) -> Dict[str, Any]:
    """Applies a verified Dodo retrieve_subscription payload onto local Subscription safely."""
    remote_meta = remote_data.get("metadata") if isinstance(remote_data.get("metadata"), dict) else {}
    remote_org = remote_meta.get("organization_id")
    if remote_org and str(remote_org) != str(sub.organization_id):
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "ORGANIZATION_MISMATCH",
                    "message": "Provider subscription metadata organization_id does not match this tenant.",
                }
            },
        )

    remote_currency = str(remote_data.get("currency") or "usd").strip().lower()
    if remote_currency != "usd":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "CURRENCY_MISMATCH",
                    "message": f"Unexpected Dodo currency '{remote_currency}' for USD subscription.",
                }
            },
        )

    status_map = {
        "active": "active",
        "cancelled": "canceled",
        "canceled": "canceled",
        "expired": "expired",
        "on_hold": "on_hold",
        "paused": "paused",
        "past_due": "past_due",
        "failed": "incomplete_expired",
        "pending": "pending",
    }
    raw_status = str(remote_data.get("status") or "").strip().lower()
    if raw_status not in status_map:
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail={
                "error": {
                    "code": "UNRECOGNIZED_PROVIDER_STATUS",
                    "message": f"Provider returned unsupported subscription status '{raw_status}'.",
                }
            },
        )

    prev = {
        "plan": sub.plan,
        "status": sub.status,
        "cancel_at_period_end": bool(sub.cancel_at_period_end),
    }

    mapped_status = status_map[raw_status]
    product_id = remote_data.get("product_id")
    if product_id:
        mapped_plan_tuple = resolve_plan_from_dodo_product_id(str(product_id))
        if mapped_plan_tuple:
            sub.plan, sub.billing_interval = mapped_plan_tuple

    if mapped_status in ("canceled", "expired"):
        sub.plan = "free"

    sub.status = mapped_status
    sub.cancel_at_period_end = bool(remote_data.get("cancel_at_next_billing_date", False))
    if remote_data.get("customer_id"):
        sub.provider_customer_id = str(remote_data["customer_id"])[:100]
    if remote_data.get("previous_billing_date"):
        sub.current_period_start = remote_data["previous_billing_date"]
    if remote_data.get("next_billing_date"):
        sub.current_period_end = remote_data["next_billing_date"]
    if isinstance(remote_data.get("recurring_pre_tax_amount"), int):
        sub.amount_cents = remote_data["recurring_pre_tax_amount"]
    sub.currency = "usd"
    sub.updated_at = datetime.now(timezone.utc)

    return {
        "previous": prev,
        "current": {
            "plan": sub.plan,
            "status": sub.status,
            "cancel_at_period_end": bool(sub.cancel_at_period_end),
        },
        "provider_status": raw_status,
    }


async def reconcile_admin_subscription(
    db: AsyncSession,
    *,
    admin_user: User,
    subscription_id: uuid.UUID,
    reason: str,
) -> AdminSubscriptionActionResponse:
    """Safely reconciles an eligible subscription from authoritative provider API state."""
    from app.services.payment_providers import get_dodo_provider
    from app.services.billing_service import reconcile_dodo_checkout_session_status
    from app.services.monitoring_service import (
        pause_organization_monitoring_for_lapse,
        restore_subscription_monitoring,
    )

    sub = await db.get(Subscription, subscription_id)
    if not sub:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "SUBSCRIPTION_NOT_FOUND", "message": "Subscription not found."}},
        )
    org = await db.get(Organization, sub.organization_id)
    if not org:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "ORGANIZATION_NOT_FOUND", "message": "Organization not found."}},
        )

    provider = (sub.provider or "none").lower()
    if provider != "dodo":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "RECONCILE_UNSUPPORTED_PROVIDER",
                    "message": f"Direct provider reconciliation is not enabled for provider '{provider}'.",
                }
            },
        )

    changes: Dict[str, Any] = {}
    if sub.provider_subscription_id:
        dodo = get_dodo_provider()
        remote_data = dodo.retrieve_subscription(sub.provider_subscription_id)
        changes = _apply_authoritative_dodo_subscription_snapshot(sub, remote_data)
        if sub.status in ("canceled", "expired", "on_hold", "paused", "past_due", "incomplete_expired"):
            await pause_organization_monitoring_for_lapse(db, sub.organization_id, new_plan=sub.plan)
        elif sub.status == "active" and sub.plan != "free":
            await restore_subscription_monitoring(db, sub.organization_id, new_plan=sub.plan)
    else:
        latest_checkout = (
            await db.execute(
                select(AuditLog)
                .where(
                    AuditLog.organization_id == sub.organization_id,
                    AuditLog.action == "CHECKOUT_INITIATED",
                )
                .order_by(desc(AuditLog.created_at))
                .limit(20)
            )
        ).scalars().all()
        dodo_audit = next(
            (a for a in latest_checkout if str((a.metadata_json or {}).get("provider") or "").lower() == "dodo"),
            None,
        )
        if not dodo_audit or not dodo_audit.entity_id:
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "RECONCILE_NO_PROVIDER_REF",
                        "message": "No Dodo subscription ID or checkout session was found to reconcile.",
                    }
                },
            )
        prev_snap = {"plan": sub.plan, "status": sub.status}
        session_id = str(dodo_audit.entity_id)
        result = await db.run_sync(
            lambda sync_s: reconcile_dodo_checkout_session_status(
                session_id=session_id,
                organization=org,
                sync_db=sync_s,
                subscription=sub,
                require_dodo_context=True,
                commit=False,
            )
        )
        changes = {"previous": prev_snap, "checkout_reconcile": result}

    await record_audit_event(
        db=db,
        action="ADMIN_SUBSCRIPTION_RECONCILED",
        entity_type="SUBSCRIPTION",
        organization_id=sub.organization_id,
        user_id=admin_user.id,
        entity_id=str(sub.id),
        metadata={"provider": provider, "reason": reason, "changes": changes},
    )
    await db.commit()
    await db.refresh(sub)

    return AdminSubscriptionActionResponse(
        status="reconciled",
        message="Subscription state verified and synchronized with Dodo Payments.",
        subscription_id=sub.id,
        organization_id=sub.organization_id,
        provider=sub.provider,
        plan=sub.plan,
        subscription_status=sub.status,
        cancel_at_period_end=bool(sub.cancel_at_period_end),
        changes=changes,
    )


async def cancel_admin_subscription(
    db: AsyncSession,
    *,
    admin_user: User,
    subscription_id: uuid.UUID,
    cancel_at_period_end: bool,
    reason: str,
) -> AdminSubscriptionActionResponse:
    """Cancels a customer subscription via provider adapter with mandatory admin audit justification."""
    from app.services.billing_service import cancel_subscription_service
    from app.services.monitoring_service import pause_organization_monitoring_for_lapse
    from app.services.billing_email_service import (
        build_subscription_canceled_spec,
        dispatch_billing_notifications_batch,
    )

    sub = await db.get(Subscription, subscription_id)
    if not sub:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "SUBSCRIPTION_NOT_FOUND", "message": "Subscription not found."}},
        )
    org = await db.get(Organization, sub.organization_id)
    if not org:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "ORGANIZATION_NOT_FOUND", "message": "Organization not found."}},
        )

    caps = _build_subscription_capabilities(sub)
    if cancel_at_period_end and not caps.can_cancel_period_end:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "CANCEL_NOT_ELIGIBLE", "message": caps.cancel_reason or "Subscription cannot be scheduled for period-end cancellation."}},
        )
    if not cancel_at_period_end and not caps.can_cancel_immediate:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "CANCEL_NOT_ELIGIBLE", "message": caps.cancel_reason or "Subscription cannot be canceled immediately."}},
        )

    prev_plan = sub.plan
    prev_status = sub.status
    old_provider = sub.provider
    old_sub_ref = sub.provider_subscription_id or sub.razorpay_subscription_id or sub.stripe_subscription_id or str(sub.id)
    old_access_end = sub.current_period_end

    res = cancel_subscription_service(
        organization=org,
        cancel_at_period_end=cancel_at_period_end,
        sync_db=None,
        subscription=sub,
    )
    sub.updated_at = datetime.now(timezone.utc)

    if not cancel_at_period_end:
        await pause_organization_monitoring_for_lapse(db, org.id, new_plan="free")

    changes = {
        "previous_plan": prev_plan,
        "previous_status": prev_status,
        "new_plan": sub.plan,
        "new_status": sub.status,
        "cancel_at_period_end": cancel_at_period_end,
    }
    await record_audit_event(
        db=db,
        action="ADMIN_SUBSCRIPTION_CANCELLED",
        entity_type="SUBSCRIPTION",
        organization_id=org.id,
        user_id=admin_user.id,
        entity_id=str(sub.id),
        metadata={"provider": old_provider, "reason": reason, **changes},
    )
    await db.commit()
    await db.refresh(sub)

    try:
        cancel_spec = build_subscription_canceled_spec(
            organization_id=org.id,
            provider=old_provider,
            plan=prev_plan,
            subscription_ref=old_sub_ref,
            cancellation_mode=("scheduled_period_end" if cancel_at_period_end else "immediate"),
            confirmation_at=datetime.now(timezone.utc),
            access_end_at=old_access_end if cancel_at_period_end else None,
        )
        if cancel_spec is not None and callable(getattr(db, "run_sync", None)):
            await db.run_sync(lambda sync_s: dispatch_billing_notifications_batch([cancel_spec], sync_db=sync_s))
    except Exception as exc:
        logger.warning("Admin cancellation email dispatch skipped safely: %s", type(exc).__name__)

    return AdminSubscriptionActionResponse(
        status=res.get("status", "canceled"),
        message=res.get("message", "Subscription cancellation updated."),
        subscription_id=sub.id,
        organization_id=org.id,
        provider=sub.provider,
        plan=sub.plan,
        subscription_status=sub.status,
        cancel_at_period_end=bool(sub.cancel_at_period_end),
        changes=changes,
    )


async def retry_admin_failed_webhook(
    db: AsyncSession,
    *,
    admin_user: User,
    webhook_event_id: uuid.UUID,
    reason: str,
) -> AdminSubscriptionActionResponse:
    """
    Retries a failed webhook event ONLY when safe authoritative provider resync is supported.
    Never invents fake webhook payloads or silently marks unsupported events processed.
    """
    from app.services.payment_providers import get_dodo_provider
    from app.services.billing_service import reconcile_dodo_checkout_session_status
    from app.services.monitoring_service import (
        pause_organization_monitoring_for_lapse,
        restore_subscription_monitoring,
    )

    wh = await db.get(PaymentWebhookEvent, webhook_event_id)
    if not wh:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "WEBHOOK_EVENT_NOT_FOUND", "message": "Webhook event not found."}},
        )

    if wh.processing_status != "failed":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "WEBHOOK_NOT_FAILED",
                    "message": f"Only failed webhook events can be retried (current status: '{wh.processing_status}').",
                }
            },
        )

    wh_meta = wh.safe_metadata or {}
    provider = (wh.provider or "").lower()
    checkout_session_id = wh_meta.get("checkout_session_id")
    has_corr = bool(wh.provider_subscription_id or checkout_session_id or wh.provider_payment_id)

    if provider != "dodo" or not has_corr:
        await record_audit_event(
            db=db,
            action="ADMIN_WEBHOOK_RETRY_REJECTED",
            entity_type="PAYMENT_WEBHOOK_EVENT",
            organization_id=wh.organization_id,
            user_id=admin_user.id,
            entity_id=str(wh.id),
            metadata={"provider": provider, "reason": reason, "error_code": "WEBHOOK_RAW_PAYLOAD_NOT_STORED"},
        )
        await db.commit()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "WEBHOOK_RAW_PAYLOAD_NOT_STORED",
                    "message": (
                        "Raw signed webhook payloads are not retained. Re-deliver the event from the "
                        "payment provider dashboard or reconcile the Dodo subscription directly."
                    ),
                }
            },
        )

    sub: Optional[Subscription] = None
    if wh.organization_id:
        sub = (
            await db.execute(select(Subscription).where(Subscription.organization_id == wh.organization_id).limit(1))
        ).scalar_one_or_none()
    if sub is None and wh.provider_subscription_id:
        sub = (
            await db.execute(
                select(Subscription).where(Subscription.provider_subscription_id == wh.provider_subscription_id).limit(1)
            )
        ).scalar_one_or_none()
    if sub is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "SUBSCRIPTION_NOT_FOUND", "message": "No target subscription found for webhook resync."}},
        )

    org = await db.get(Organization, sub.organization_id)
    if not org:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "ORGANIZATION_NOT_FOUND", "message": "Organization not found."}},
        )

    dodo = get_dodo_provider()
    wh.attempt_count = int(wh.attempt_count or 0) + 1
    changes: Dict[str, Any] = {}

    try:
        if wh.provider_subscription_id:
            remote_data = dodo.retrieve_subscription(wh.provider_subscription_id)
            changes = _apply_authoritative_dodo_subscription_snapshot(sub, remote_data)
            if sub.status in ("canceled", "expired", "on_hold", "paused", "past_due", "incomplete_expired"):
                await pause_organization_monitoring_for_lapse(db, sub.organization_id, new_plan=sub.plan)
            elif sub.status == "active" and sub.plan != "free":
                await restore_subscription_monitoring(db, sub.organization_id, new_plan=sub.plan)
        elif checkout_session_id:
            res = await db.run_sync(
                lambda sync_s: reconcile_dodo_checkout_session_status(
                    session_id=str(checkout_session_id),
                    organization=org,
                    sync_db=sync_s,
                    subscription=sub,
                    require_dodo_context=True,
                    commit=False,
                )
            )
            changes = {"checkout_reconcile": res}
        else:
            pay_data = dodo.retrieve_payment(str(wh.provider_payment_id))
            pay_status = str(pay_data.get("status") or "").strip().lower()
            changes = {"payment_status": pay_status}
    except HTTPException as exc:
        wh.last_error_code = str(
            (exc.detail or {}).get("error", {}).get("code", "DODO_RESYNC_FAILED")
            if isinstance(exc.detail, dict)
            else "DODO_RESYNC_FAILED"
        )[:100]
        await record_audit_event(
            db=db,
            action="ADMIN_WEBHOOK_RESYNC_FAILED",
            entity_type="PAYMENT_WEBHOOK_EVENT",
            organization_id=sub.organization_id,
            user_id=admin_user.id,
            entity_id=str(wh.id),
            metadata={"provider": provider, "reason": reason, "last_error_code": wh.last_error_code},
        )
        await db.commit()
        raise

    wh.processing_status = "processed"
    wh.processed_at = datetime.now(timezone.utc)
    wh.last_error_code = None

    await record_audit_event(
        db=db,
        action="ADMIN_WEBHOOK_RESYNC_RETRIED",
        entity_type="PAYMENT_WEBHOOK_EVENT",
        organization_id=sub.organization_id,
        user_id=admin_user.id,
        entity_id=str(wh.id),
        metadata={"provider": provider, "reason": reason, "attempt_count": wh.attempt_count, "changes": changes},
    )
    await db.commit()
    await db.refresh(sub)

    return AdminSubscriptionActionResponse(
        status="processed",
        message="Failed webhook reconciled successfully against authoritative Dodo API state.",
        subscription_id=sub.id,
        organization_id=sub.organization_id,
        provider=sub.provider,
        plan=sub.plan,
        subscription_status=sub.status,
        cancel_at_period_end=bool(sub.cancel_at_period_end),
        changes=changes,
    )


async def override_organization_plan(
    db: AsyncSession,
    admin_user: User,
    organization_id: uuid.UUID,
    new_plan: str,
    reason: str,
) -> Subscription:
    """
    Manually overrides an organization's subscription plan.
    Emits an immutable audit log entry documenting previous plan, new plan, and reason.
    """
    normalized = normalize_plan_name(new_plan)
    stmt = select(Subscription).where(Subscription.organization_id == organization_id)
    sub = (await db.execute(stmt)).scalar_one_or_none()

    now = datetime.now(timezone.utc)
    prev_plan = "free"

    if sub:
        prev_plan = sub.plan
        sub.plan = normalized
        sub.status = "active"
        sub.updated_at = now
    else:
        # Create subscription row
        sub = Subscription(
            id=uuid.uuid4(),
            organization_id=organization_id,
            provider="none",
            currency="inr",
            stripe_customer_id=None,
            plan=normalized,
            status="active",
            current_period_start=now,
            current_period_end=now + timedelta(days=365),
        )
        db.add(sub)

    await db.commit()
    await db.refresh(sub)

    await record_audit_event(
        db=db,
        action="MANUAL_PLAN_OVERRIDE",
        entity_type="ORGANIZATION",
        organization_id=organization_id,
        user_id=admin_user.id,
        entity_id=str(organization_id),
        metadata={
            "previous_plan": prev_plan,
            "new_plan": normalized,
            "reason": reason,
        },
    )
    return sub


# =========================================================================
# 7. Support & Contact Management
# =========================================================================

async def list_admin_support_tickets(
    db: AsyncSession,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[AdminSupportTicketItem]:
    """Lists customer support tickets."""
    query = select(SupportTicket)
    if status:
        query = query.where(SupportTicket.status == status.lower())
    query = query.order_by(desc(SupportTicket.created_at)).offset(offset).limit(limit)
    tickets = (await db.execute(query)).scalars().all()

    items: List[AdminSupportTicketItem] = []
    for t in tickets:
        user_email = None
        if t.user_id:
            user = await db.get(User, t.user_id)
            if user:
                user_email = user.email

        items.append(
            AdminSupportTicketItem(
                id=t.id,
                user_id=t.user_id,
                user_email=user_email,
                organization_id=t.organization_id,
                subject=t.subject,
                message=t.message,
                status=t.status,
                priority=t.priority,
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
        )
    return items


async def update_support_ticket(
    db: AsyncSession,
    admin_user: User,
    ticket_id: uuid.UUID,
    status: Optional[str] = None,
    priority: Optional[str] = None,
) -> Optional[SupportTicket]:
    """Updates ticket status or priority and records an audit log entry."""
    ticket = await db.get(SupportTicket, ticket_id)
    if not ticket:
        return None

    prev_status = ticket.status
    if status:
        ticket.status = status.lower()
    if priority:
        ticket.priority = priority.lower()

    await db.commit()
    await db.refresh(ticket)

    await record_audit_event(
        db=db,
        action="SUPPORT_TICKET_UPDATED",
        entity_type="SUPPORT_TICKET",
        organization_id=ticket.organization_id,
        user_id=admin_user.id,
        entity_id=str(ticket_id),
        metadata={
            "previous_status": prev_status,
            "new_status": ticket.status,
            "priority": ticket.priority,
        },
    )
    return ticket


async def list_admin_contact_messages(
    db: AsyncSession,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> List[AdminContactItem]:
    """Lists inquiries and contact messages."""
    query = select(ContactMessage)
    if status:
        query = query.where(ContactMessage.status == status.lower())
    query = query.order_by(desc(ContactMessage.created_at)).offset(offset).limit(limit)
    messages = (await db.execute(query)).scalars().all()

    return [
        AdminContactItem(
            id=m.id,
            name=m.name,
            email=m.email,
            subject=m.subject,
            message=m.message,
            status=m.status,
            created_at=m.created_at,
        )
        for m in messages
    ]


async def update_contact_message(
    db: AsyncSession,
    admin_user: User,
    contact_id: uuid.UUID,
    status: str,
) -> Optional[ContactMessage]:
    """Updates review status of a contact message."""
    msg = await db.get(ContactMessage, contact_id)
    if not msg:
        return None

    msg.status = status.lower()
    await db.commit()
    await db.refresh(msg)

    await record_audit_event(
        db=db,
        action="CONTACT_MESSAGE_UPDATED",
        entity_type="CONTACT_MESSAGE",
        user_id=admin_user.id,
        entity_id=str(contact_id),
        metadata={"new_status": msg.status},
    )
    return msg


# =========================================================================
# 8. Audit Logs
# =========================================================================

async def list_admin_audit_logs(
    db: AsyncSession,
    action: Optional[str] = None,
    entity_type: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Tuple[List[AdminAuditLogItem], int]:
    """Retrieves immutable security audit logs with filtering."""
    query = select(AuditLog)
    conditions = []
    if action:
        conditions.append(AuditLog.action == action.upper())
    if entity_type:
        conditions.append(AuditLog.entity_type == entity_type.upper())

    if conditions:
        query = query.where(and_(*conditions))

    count_stmt = select(func.count(AuditLog.id))
    if conditions:
        count_stmt = count_stmt.where(and_(*conditions))
    total = (await db.execute(count_stmt)).scalar() or 0

    query = query.order_by(desc(AuditLog.created_at)).offset(offset).limit(limit)
    logs = (await db.execute(query)).scalars().all()

    items: List[AdminAuditLogItem] = []
    for l in logs:
        user_email = None
        if l.user_id:
            user = await db.get(User, l.user_id)
            if user:
                user_email = user.email

        items.append(
            AdminAuditLogItem(
                id=l.id,
                user_id=l.user_id,
                user_email=user_email,
                organization_id=l.organization_id,
                action=l.action,
                entity_type=l.entity_type,
                entity_id=l.entity_id,
                metadata_json=l.metadata_json,
                ip_address=l.ip_address,
                created_at=l.created_at,
            )
        )
    return items, total


# =========================================================================
# 9. System Health Probes
# =========================================================================

async def get_admin_system_health(db: AsyncSession) -> AdminSystemHealth:
    """Performs non-blocking probes on database, Redis, Celery/Beat, monitoring backlog, and AI providers."""
    # Database + real Alembic migration head lookup
    db_status = "healthy"
    migration_rev = "unknown"
    try:
        res = await db.execute(select(func.now()))
        _ = res.scalar()
        try:
            ver_res = await db.execute(text("SELECT version_num FROM alembic_version LIMIT 1"))
            ver_row = ver_res.scalar_one_or_none()
            if ver_row:
                migration_rev = str(ver_row)
        except Exception:
            pass
    except Exception as e:
        db_status = f"unhealthy: {type(e).__name__}"

    # Redis & scheduler heartbeat probes
    redis_status = "unconfigured"
    redis_queue_depth: Optional[int] = None
    dispatcher_hb: Optional[Dict[str, Any]] = None
    watchdog_hb: Optional[Dict[str, Any]] = None
    try:
        r = redis.from_url(settings.REDIS_URL, socket_connect_timeout=0.5, socket_timeout=0.5)
        r.ping()
        redis_status = "connected"
        try:
            redis_queue_depth = int(r.llen("celery"))
        except Exception:
            redis_queue_depth = None
        try:
            raw_disp = r.get("sitesecura:monitoring:dispatcher_heartbeat")
            if raw_disp:
                dispatcher_hb = json.loads(raw_disp.decode("utf-8") if isinstance(raw_disp, bytes) else raw_disp)
            raw_wd = r.get("sitesecura:monitoring:watchdog_heartbeat")
            if raw_wd:
                watchdog_hb = json.loads(raw_wd.decode("utf-8") if isinstance(raw_wd, bytes) else raw_wd)
        except Exception:
            pass
    except Exception:
        redis_status = "disconnected"

    # Celery worker, queue consumption, and Beat liveness diagnostics
    celery_status = "operational"
    worker_count = 0
    subscribed_queues: List[str] = []
    consuming_expected_queue = False
    now_utc = datetime.now(timezone.utc)

    try:
        from app.tasks.celery_app import celery_app
        pong = celery_app.control.ping(timeout=1.0)
        worker_count = len(pong) if pong else 0
        celery_status = "operational" if worker_count > 0 else "no_active_workers"
        if worker_count > 0:
            try:
                inspect = celery_app.control.inspect(timeout=1.0)
                q_map = inspect.active_queues() or {}
                q_names = {
                    q_info.get("name")
                    for q_list in q_map.values()
                    for q_info in (q_list or [])
                    if isinstance(q_info, dict) and q_info.get("name")
                }
                subscribed_queues = sorted(q_names)
                consuming_expected_queue = "celery" in q_names
            except Exception:
                pass
    except Exception:
        celery_status = "unreachable"

    beat_status = "unknown"
    beat_heartbeat_age_seconds: Optional[int] = None
    watchdog_heartbeat_age_seconds: Optional[int] = None
    last_scheduler_dispatch_at: Optional[str] = None
    last_scheduler_dispatched_count: Optional[int] = None
    if dispatcher_hb and dispatcher_hb.get("last_run_at"):
        last_scheduler_dispatch_at = dispatcher_hb.get("last_run_at")
        last_scheduler_dispatched_count = dispatcher_hb.get("dispatched_count")
        try:
            hb_dt = datetime.fromisoformat(str(last_scheduler_dispatch_at))
            if hb_dt.tzinfo is None:
                hb_dt = hb_dt.replace(tzinfo=timezone.utc)
            beat_age_sec = max(0.0, (now_utc - hb_dt).total_seconds())
            beat_heartbeat_age_seconds = int(beat_age_sec)
            beat_status = "operational" if beat_age_sec <= 180 else "stale"
        except Exception:
            beat_status = "unknown"
    elif redis_status == "connected":
        beat_status = "no_heartbeat_recorded"

    if watchdog_hb and watchdog_hb.get("last_run_at"):
        try:
            wd_dt = datetime.fromisoformat(str(watchdog_hb.get("last_run_at")))
            if wd_dt.tzinfo is None:
                wd_dt = wd_dt.replace(tzinfo=timezone.utc)
            watchdog_heartbeat_age_seconds = max(0, int((now_utc - wd_dt).total_seconds()))
        except Exception:
            watchdog_heartbeat_age_seconds = None

    # Monitoring DB health diagnostics (sanitized aggregate counts only)
    db_diag_ok = db_status == "healthy"
    enabled_monitoring_count: Optional[int] = 0 if db_diag_ok else None
    overdue_monitoring_count: Optional[int] = 0 if db_diag_ok else None
    stuck_monitoring_count: Optional[int] = 0 if db_diag_ok else None
    failing_monitoring_count: Optional[int] = 0 if db_diag_ok else None
    active_scans_count: Optional[int] = 0 if db_diag_ok else None
    stale_queued_scans_count: Optional[int] = 0 if db_diag_ok else None
    stale_running_scans_count: Optional[int] = 0 if db_diag_ok else None
    oldest_pending_task_age_seconds: Optional[int] = None
    recent_completed_monitoring_scans_24h: Optional[int] = 0 if db_diag_ok else None
    recent_failed_monitoring_scans_24h: Optional[int] = 0 if db_diag_ok else None
    failed_scans_24h_count: Optional[int] = 0 if db_diag_ok else None
    last_successful_scan_at: Optional[str] = None
    last_successful_scan_age_seconds: Optional[int] = None
    last_successful_scan_stale = False

    if db_diag_ok:
        try:
            stale_running_cutoff = now_utc - timedelta(minutes=15)
            stale_dispatch_cutoff = now_utc - timedelta(minutes=5)
            stale_queued_scan_cutoff = now_utc - timedelta(minutes=10)

            enabled_res = await db.execute(
                select(func.count(Monitoring.id)).where(
                    Monitoring.enabled == True,
                    Monitoring.status != "paused",
                )
            )
            enabled_monitoring_count = enabled_res.scalar() or 0

            overdue_res = await db.execute(
                select(func.count(Monitoring.id)).where(
                    Monitoring.enabled == True,
                    Monitoring.status != "paused",
                    or_(Monitoring.next_run_at <= now_utc, Monitoring.next_run_at == None),
                )
            )
            overdue_monitoring_count = overdue_res.scalar() or 0

            stuck_res = await db.execute(
                select(func.count(Monitoring.id)).where(
                    Monitoring.enabled == True,
                    Monitoring.execution_state.in_(["queued", "running"]),
                    or_(
                        Monitoring.current_execution_id == None,
                        and_(
                            Monitoring.execution_state == "queued",
                            or_(
                                Monitoring.last_dispatched_at <= stale_dispatch_cutoff,
                                Monitoring.last_dispatched_at == None,
                            ),
                        ),
                        and_(
                            Monitoring.execution_state == "running",
                            or_(
                                Monitoring.last_scan_started_at <= stale_running_cutoff,
                                and_(
                                    Monitoring.last_scan_started_at == None,
                                    or_(
                                        Monitoring.last_dispatched_at <= stale_running_cutoff,
                                        Monitoring.last_dispatched_at == None,
                                    ),
                                ),
                            ),
                        ),
                    ),
                )
            )
            stuck_monitoring_count = stuck_res.scalar() or 0

            failing_res = await db.execute(
                select(func.count(Monitoring.id)).where(
                    Monitoring.enabled == True,
                    Monitoring.status == "failing",
                )
            )
            failing_monitoring_count = failing_res.scalar() or 0

            active_res = await db.execute(
                select(func.count(Scan.id)).where(Scan.status.in_(["pending", "queued", "running"]))
            )
            active_scans_count = active_res.scalar() or 0

            stale_q_res = await db.execute(
                select(func.count(Scan.id)).where(
                    Scan.status.in_(["pending", "queued"]),
                    Scan.created_at <= stale_queued_scan_cutoff,
                )
            )
            stale_queued_scans_count = stale_q_res.scalar() or 0

            stale_r_res = await db.execute(
                select(func.count(Scan.id)).where(
                    Scan.status == "running",
                    or_(
                        Scan.started_at <= stale_running_cutoff,
                        and_(Scan.started_at == None, Scan.created_at <= stale_running_cutoff),
                    ),
                )
            )
            stale_running_scans_count = stale_r_res.scalar() or 0

            oldest_pend_res = await db.execute(
                select(func.min(Scan.created_at)).where(Scan.status.in_(["pending", "queued"]))
            )
            oldest_pend_dt = oldest_pend_res.scalar()
            if oldest_pend_dt is not None:
                if oldest_pend_dt.tzinfo is None:
                    oldest_pend_dt = oldest_pend_dt.replace(tzinfo=timezone.utc)
                oldest_pending_task_age_seconds = max(0, int((now_utc - oldest_pend_dt).total_seconds()))

            day_ago = now_utc - timedelta(hours=24)
            failed_res = await db.execute(
                select(func.count(Scan.id)).where(Scan.status == "failed", Scan.created_at >= day_ago)
            )
            failed_scans_24h_count = failed_res.scalar() or 0

            mon_completed_res = await db.execute(
                select(func.count(Scan.id)).where(
                    Scan.scan_type == "monitoring",
                    Scan.status == "completed",
                    Scan.completed_at >= day_ago,
                )
            )
            recent_completed_monitoring_scans_24h = mon_completed_res.scalar() or 0

            mon_failed_res = await db.execute(
                select(func.count(Scan.id)).where(
                    Scan.scan_type == "monitoring",
                    Scan.status == "failed",
                    Scan.created_at >= day_ago,
                )
            )
            recent_failed_monitoring_scans_24h = mon_failed_res.scalar() or 0

            last_succ_res = await db.execute(
                select(func.max(Monitoring.last_success_at)).where(Monitoring.enabled == True)
            )
            last_succ_dt = last_succ_res.scalar()
            if last_succ_dt is not None:
                if last_succ_dt.tzinfo is None:
                    last_succ_dt = last_succ_dt.replace(tzinfo=timezone.utc)
                last_successful_scan_at = last_succ_dt.isoformat()
                last_successful_scan_age_seconds = max(0, int((now_utc - last_succ_dt).total_seconds()))
                last_successful_scan_stale = (
                    (enabled_monitoring_count or 0) > 0 and last_successful_scan_age_seconds > (8 * 86400)
                )
        except Exception as diag_err:
            db_diag_ok = False
            enabled_monitoring_count = None
            overdue_monitoring_count = None
            stuck_monitoring_count = None
            failing_monitoring_count = None
            active_scans_count = None
            stale_queued_scans_count = None
            stale_running_scans_count = None
            recent_completed_monitoring_scans_24h = None
            recent_failed_monitoring_scans_24h = None
            failed_scans_24h_count = None
            logger.warning(f"Could not query monitoring health diagnostics: {diag_err}")

    # AI providers: read directly from actual runtime orchestrator (same source of truth as Phase 3)
    from app.services.ai.orchestrator import orchestrator

    order = orchestrator.get_provider_order()
    providers_info = []

    for name in order:
        prov = orchestrator.providers.get(name)
        if prov:
            is_configured = bool(prov.api_key)
            is_healthy = False
            if is_configured:
                try:
                    is_healthy = await prov.health_check()
                except Exception:
                    is_healthy = False

            providers_info.append({
                "name": prov.name,
                "model": prov.model,
                "status": "configured" if is_configured else "not_configured",
                "health": "healthy" if is_healthy else "unavailable",
            })

    ai_status = {
        "providers": providers_info,
        "groq1": "configured" if (orchestrator.providers.get("groq1") and orchestrator.providers["groq1"].api_key) else "unconfigured",
        "groq2": "configured" if (orchestrator.providers.get("groq2") and orchestrator.providers["groq2"].api_key) else "unconfigured",
        "gemini": "configured" if (orchestrator.providers.get("gemini") and orchestrator.providers["gemini"].api_key) else "unconfigured",
        "fallback_enabled": settings.AI_ENABLE_FALLBACK,
    }

    if not db_diag_ok:
        monitoring_status = "unknown"
    elif (
        redis_status != "connected"
        or worker_count == 0
        or celery_status == "unreachable"
        or beat_status in ("stale", "no_heartbeat_recorded", "unknown")
    ):
        monitoring_status = "unavailable"
    elif (
        not consuming_expected_queue
        or (stuck_monitoring_count or 0) > 0
        or (stale_queued_scans_count or 0) > 0
        or (stale_running_scans_count or 0) > 0
        or (overdue_monitoring_count or 0) > 0
        or last_successful_scan_stale
    ):
        monitoring_status = "degraded"
    else:
        monitoring_status = "healthy"

    return AdminSystemHealth(
        database={
            "status": db_status,
            "engine": "PostgreSQL",
            "migration_head": migration_rev,
        },
        redis={
            "status": redis_status,
            "broker_reachable": redis_status == "connected",
            "queue_depth_celery": redis_queue_depth if redis_status == "connected" else "unknown",
        },
        celery={
            "status": celery_status,
            "monitoring_status": monitoring_status,
            "beat_status": beat_status,
            "beat_heartbeat_age_seconds": beat_heartbeat_age_seconds,
            "watchdog_heartbeat_age_seconds": watchdog_heartbeat_age_seconds,
            "active_workers": worker_count,
            "queues": subscribed_queues,
            "consuming_expected_queue": consuming_expected_queue,
            "redis_queue_depth": redis_queue_depth if redis_status == "connected" else "unknown",
            "last_scheduler_dispatch_at": last_scheduler_dispatch_at,
            "last_scheduler_dispatched_count": last_scheduler_dispatched_count,
            "last_watchdog_run_at": watchdog_hb.get("last_run_at") if watchdog_hb else None,
            "active_scans_queued_or_running": active_scans_count if db_diag_ok else "unknown",
            "stale_queued_scans": stale_queued_scans_count if db_diag_ok else "unknown",
            "stale_running_scans": stale_running_scans_count if db_diag_ok else "unknown",
            "oldest_pending_task_age_seconds": oldest_pending_task_age_seconds if db_diag_ok else "unknown",
            "enabled_monitored_websites": enabled_monitoring_count if db_diag_ok else "unknown",
            "overdue_monitored_websites": overdue_monitoring_count if db_diag_ok else "unknown",
            "stuck_monitoring_records": stuck_monitoring_count if db_diag_ok else "unknown",
            "failing_monitoring_records": failing_monitoring_count if db_diag_ok else "unknown",
            "recent_completed_monitoring_scans_24h": recent_completed_monitoring_scans_24h if db_diag_ok else "unknown",
            "recent_failed_monitoring_scans_24h": recent_failed_monitoring_scans_24h if db_diag_ok else "unknown",
            "failed_scans_24h": failed_scans_24h_count if db_diag_ok else "unknown",
            "last_successful_monitoring_scan_at": last_successful_scan_at,
            "last_successful_monitoring_scan_age_seconds": last_successful_scan_age_seconds,
            "last_successful_monitoring_scan_stale": last_successful_scan_stale,
        },
        ai_providers=ai_status,
        api={
            "status": "online",
            "app_name": settings.APP_NAME,
            "environment": settings.ENVIRONMENT,
            "version": "1.0.0",
        },
    )


# =========================================================================
# 10. Platform Analytics
# =========================================================================

async def get_admin_analytics(db: AsyncSession) -> AdminAnalyticsResponse:
    """Generates analytics from real database models."""
    # User growth (by date)
    growth_rows = (await db.execute(
        select(func.date(User.created_at).label("day"), func.count(User.id))
        .group_by("day")
        .order_by("day")
        .limit(30)
    )).fetchall()
    users_growth = [{"date": str(r[0]), "users": r[1]} for r in growth_rows]

    # Scans timeline
    scans_rows = (await db.execute(
        select(func.date(Scan.created_at).label("day"), func.count(Scan.id))
        .group_by("day")
        .order_by("day")
        .limit(30)
    )).fetchall()
    scans_timeline = [{"date": str(r[0]), "scans": r[1]} for r in scans_rows]

    # Plan distribution
    plan_rows = (await db.execute(
        select(User.role, func.count(User.id)).group_by(User.role)
    )).fetchall()
    plan_dist: Dict[str, int] = {}
    for role, count in plan_rows:
        plan_dist[normalize_plan_name(role)] = count

    # AI metrics from ai_generations
    total_ai = (await db.execute(select(func.count(AIGeneration.id)))).scalar() or 0
    fallback_cnt = (await db.execute(select(func.count(AIGeneration.id)).where(AIGeneration.fallback_used == True))).scalar() or 0
    avg_latency = (await db.execute(select(func.avg(AIGeneration.latency_ms)))).scalar() or 0

    prov_rows = (await db.execute(select(AIGeneration.provider, func.count(AIGeneration.id)).group_by(AIGeneration.provider))).fetchall()
    prov_dict = {r[0]: r[1] for r in prov_rows}

    feat_rows = (await db.execute(select(AIGeneration.feature_type, func.count(AIGeneration.id)).group_by(AIGeneration.feature_type))).fetchall()
    feat_dict = {r[0]: r[1] for r in feat_rows}

    ai_metrics = {
        "total_requests": total_ai,
        "fallback_count": fallback_cnt,
        "avg_latency_ms": round(float(avg_latency), 1),
        "by_provider": prov_dict,
        "by_feature": feat_dict,
    }

    return AdminAnalyticsResponse(
        users_growth=users_growth,
        scans_timeline=scans_timeline,
        plan_distribution=plan_dist,
        ai_metrics=ai_metrics,
    )
