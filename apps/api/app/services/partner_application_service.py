"""
SiteSecura - Agency Partner Program Intake Service (Phase 1B)

Handles transactional persistence, cryptographic public reference generation,
duplicate suppression for rapid identical replays, privacy-preserving audit logs,
and post-commit applicant + admin email dispatching via EmailDispatchService.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import logging
import math
import secrets
from typing import Any, Dict, List, Literal, Optional
import uuid

from fastapi import HTTPException, status as http_status
from sqlalchemy import and_, asc, desc, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_sync_db
from app.models.alert import AuditLog
from app.models.email import EmailDelivery
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerInvitation,
    PARTNER_APPLICATION_STATUSES,
)
from app.models.user import User
from app.repositories.email_ledger import (
    build_email_idempotency_key,
    compute_email_hmac_hash,
    normalize_email,
)
from app.schemas.partner import (
    AdminPartnerAccountSummary,
    AdminPartnerApplicationDetailResponse,
    AdminPartnerApplicationListItem,
    AdminPartnerApplicationListResponse,
    AdminPartnerApplicationStatsResponse,
    AdminPartnerAuditEventItem,
    AdminPartnerEmailDeliverySummary,
    AdminPartnerInvitationSummary,
    AdminPartnerReviewerSummary,
    AdminPartnerStatusUpdateResponse,
    PartnerApplicationCreate,
)
from app.services.audit_service import record_audit_event
from app.services.email_dispatch_service import (
    EmailDispatchService,
    resolve_internal_support_inbox,
)
from app.tasks.email_tasks import maybe_execute_local_delivery_without_worker

logger = logging.getLogger(__name__)

_DUPLICATE_REPLAY_WINDOW = timedelta(minutes=15)


@dataclass
class PartnerApplicationSubmissionResult:
    application_reference: str
    status: Literal["pending"]
    submitted_at: datetime
    acknowledgement_email_status: Literal["queued", "deferred"]
    message: str
    was_duplicate_replay: bool = False


def compute_submission_fingerprint(payload: PartnerApplicationCreate) -> str:
    """
    Produces a deterministic privacy-preserving digest of the submitted application content
    for short-window identical replay protection.
    """
    canonical = "|".join(
        [
            payload.business_email.lower().strip(),
            payload.business_name.lower().strip(),
            payload.business_type,
            payload.client_website_count,
            ",".join(sorted(payload.partnership_interests)),
            " ".join((payload.business_description or "").split()).lower(),
        ]
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def generate_unique_application_reference(db: AsyncSession, *, year: Optional[int] = None) -> str:
    """
    Generates a non-sequential, cryptographically random application reference
    formatted as `SP-YYYY-XXXXXXXX` verified unique against the database.
    """
    target_year = year or datetime.now(timezone.utc).year
    for _ in range(8):
        token = secrets.token_hex(4).upper()
        candidate = f"SP-{target_year}-{token}"
        existing = (
            await db.execute(
                select(AgencyPartnerApplication.id).where(
                    AgencyPartnerApplication.application_reference == candidate
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            return candidate
    raise RuntimeError("Unable to allocate a unique partner application reference.")


def _dispatch_partner_application_emails_safe(
    *,
    application_reference: str,
    full_name: str,
    business_name: str,
    business_email: str,
    country: str,
    business_type: str,
    website_url: Optional[str],
    client_website_count: str,
    partnership_interests: List[str],
    business_description: Optional[str],
    submitted_at: datetime,
) -> Literal["queued", "deferred"]:
    """
    Dispatches applicant confirmation and internal admin notification strictly AFTER
    the partner application transaction commits. A temporary email or broker failure
    never deletes or rolls back the committed application.
    """
    sync_db = None
    applicant_enqueued = False
    submitted_label = submitted_at.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    clean_business_subj = business_name.replace("\r", " ").replace("\n", " ").strip()[:120]

    try:
        sync_db = get_sync_db()

        applicant_result = EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=business_email,
            subject="Your SiteSecura Partner Application Has Been Received",
            text_content=(
                f"Hello {full_name},\n\n"
                "Thank you for applying to the SiteSecura Agency Partner Program.\n\n"
                "We have successfully received your application.\n\n"
                f"Application Reference: {application_reference}\n\n"
                "Our team will review your business details and contact you regarding the next steps.\n\n"
                "Please note that submitting an application does not automatically approve your participation in the program.\n\n"
                "Thank you,\n\n"
                "SiteSecura Team"
            ),
            category="support",
            scope="partner_application_ack",
            event_key=f"partner_app:{application_reference}:applicant",
            template_id="partner_application_ack",
            template_context={
                "full_name": full_name,
                "application_reference": application_reference,
            },
            commit=True,
        )
        applicant_enqueued = bool(applicant_result and applicant_result.enqueued)
        if applicant_result and applicant_result.delivery_id:
            maybe_execute_local_delivery_without_worker(sync_db, applicant_result.delivery_id)
    except Exception as exc:
        logger.warning(
            "email_metric=partner_applicant_dispatch_failed application_reference=%s error_type=%s",
            application_reference,
            type(exc).__name__,
        )

    try:
        if sync_db is None:
            sync_db = get_sync_db()
        admin_inbox = resolve_internal_support_inbox()
        if admin_inbox:
            admin_result = EmailDispatchService.dispatch_email(
                sync_db,
                recipient_email=admin_inbox,
                subject=f"New Agency Partner Application — {clean_business_subj}",
                text_content=(
                    f"New Agency Partner Application ({application_reference}) from "
                    f"{full_name} / {clean_business_subj} ({country}, {business_type})."
                ),
                category="admin",
                scope="partner_application_internal",
                event_key=f"partner_app:{application_reference}:admin",
                template_id="partner_application_internal",
                template_context={
                    "full_name": full_name,
                    "business_name": business_name,
                    "business_email": business_email,
                    "country": country,
                    "business_type": business_type,
                    "website_url": website_url,
                    "client_website_count": client_website_count,
                    "application_reference": application_reference,
                    "submitted_at": submitted_label,
                    "business_description": business_description,
                    "partnership_interests": partnership_interests,
                },
                commit=True,
            )
            if admin_result and admin_result.delivery_id:
                maybe_execute_local_delivery_without_worker(sync_db, admin_result.delivery_id)
    except Exception as exc:
        logger.warning(
            "email_metric=partner_admin_dispatch_failed application_reference=%s error_type=%s",
            application_reference,
            type(exc).__name__,
        )
    finally:
        if sync_db is not None:
            sync_db.close()

    return "queued" if applicant_enqueued else "deferred"


async def submit_partner_application(
    db: AsyncSession,
    payload: PartnerApplicationCreate,
) -> PartnerApplicationSubmissionResult:
    """
    Validates replay uniqueness, persists an AgencyPartnerApplication with status='pending',
    records an AuditLog entry, commits, and dispatches confirmation + admin alert emails.
    """
    now = datetime.now(timezone.utc)
    fingerprint = compute_submission_fingerprint(payload)
    cutoff = now - _DUPLICATE_REPLAY_WINDOW

    # Safe short-window identical replay deduplication:
    # Returns neutral acknowledgement for exact identical re-submission without leaking
    # whether arbitrary email addresses exist in customer or partner records.
    recent_identical = (
        await db.execute(
            select(AgencyPartnerApplication)
            .where(
                AgencyPartnerApplication.submission_fingerprint == fingerprint,
                AgencyPartnerApplication.created_at >= cutoff,
            )
            .order_by(AgencyPartnerApplication.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    if recent_identical is not None:
        ack_key = f"supp:partner_application_ack:partner_app:{recent_identical.application_reference}:applicant"
        ack_delivery = (
            await db.execute(
                select(EmailDelivery).where(EmailDelivery.idempotency_key == ack_key).limit(1)
            )
        ).scalar_one_or_none()
        ack_status: Literal["queued", "deferred"] = (
            "queued"
            if (ack_delivery is not None and ack_delivery.status in ("pending", "processing", "sent", "delivered"))
            else "deferred"
        )
        return PartnerApplicationSubmissionResult(
            application_reference=recent_identical.application_reference,
            status="pending",
            submitted_at=recent_identical.created_at,
            acknowledgement_email_status=ack_status,
            message="Your partner application has already been received and is awaiting review.",
            was_duplicate_replay=True,
        )

    application_reference = await generate_unique_application_reference(db, year=now.year)

    application = AgencyPartnerApplication(
        application_reference=application_reference,
        full_name=payload.full_name,
        business_email=payload.business_email,
        phone_country_code=payload.phone_country_code,
        phone_number=payload.phone_number,
        country=payload.country,
        business_name=payload.business_name,
        website_url=payload.website_url,
        business_type=payload.business_type,
        city=payload.city,
        region=payload.region,
        social_profile_url=payload.social_profile_url,
        client_website_count=payload.client_website_count,
        client_categories=list(payload.client_categories),
        current_security_approach=payload.current_security_approach,
        partnership_interests=list(payload.partnership_interests),
        business_description=payload.business_description,
        submission_fingerprint=fingerprint,
        status="pending",
    )
    db.add(application)

    audit_entry = AuditLog(
        action="PARTNER_APPLICATION_SUBMITTED",
        entity_type="AGENCY_PARTNER_APPLICATION",
        entity_id=application_reference,
        metadata_json={
            "application_reference": application_reference,
            "business_type": payload.business_type,
            "country": payload.country,
            "client_website_count": payload.client_website_count,
            "status": "pending",
        },
        ip_address=None,
    )
    db.add(audit_entry)

    # Commit first so downstream email tasks never wake up on uncommitted rows
    await db.commit()
    await db.refresh(application)

    logger.info(
        "partner_application_created reference=%s business_type=%s country=%s status=%s",
        application.application_reference,
        application.business_type,
        application.country,
        application.status,
    )

    email_status = _dispatch_partner_application_emails_safe(
        application_reference=application.application_reference,
        full_name=application.full_name,
        business_name=application.business_name,
        business_email=application.business_email,
        country=application.country,
        business_type=application.business_type,
        website_url=application.website_url,
        client_website_count=application.client_website_count,
        partnership_interests=list(application.partnership_interests or []),
        business_description=application.business_description,
        submitted_at=application.created_at or now,
    )

    return PartnerApplicationSubmissionResult(
        application_reference=application.application_reference,
        status="pending",
        submitted_at=application.created_at or now,
        acknowledgement_email_status=email_status,
        message="Thank you. Your Agency Partner Program application has been received and is pending manual review.",
        was_duplicate_replay=False,
    )


# =========================================================================
# Phase 1C: Admin Partner Application Management Services
# =========================================================================

ALLOWED_PARTNER_STATUS_TRANSITIONS: Dict[str, frozenset[str]] = {
    "pending": frozenset({"under_review", "approved", "rejected"}),
    "under_review": frozenset({"approved", "rejected"}),
    "approved": frozenset(),
    "rejected": frozenset(),
    "withdrawn": frozenset(),
}

ALLOWED_PARTNER_SORT_MODES = frozenset({"newest", "oldest", "recently_updated"})


def _escape_like_pattern(raw: str) -> str:
    return raw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


async def get_partner_application_stats(
    db: AsyncSession,
) -> AdminPartnerApplicationStatsResponse:
    """Computes real database counts grouped by application status using SQL aggregation."""
    rows = (
        await db.execute(
            select(AgencyPartnerApplication.status, func.count(AgencyPartnerApplication.id)).group_by(
                AgencyPartnerApplication.status
            )
        )
    ).all()

    counts: Dict[str, int] = {st: 0 for st in PARTNER_APPLICATION_STATUSES}
    for st_val, cnt in rows:
        if st_val in counts:
            counts[st_val] = int(cnt or 0)

    total = sum(counts.values())
    return AdminPartnerApplicationStatsResponse(
        total=total,
        pending=counts["pending"],
        under_review=counts["under_review"],
        approved=counts["approved"],
        rejected=counts["rejected"],
        withdrawn=counts["withdrawn"],
    )


async def list_partner_applications_admin(
    db: AsyncSession,
    *,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    business_type: Optional[str] = None,
    country: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 20,
) -> AdminPartnerApplicationListResponse:
    """Returns paginated, filtered, sorted partner applications alongside live status stats."""
    if sort not in ALLOWED_PARTNER_SORT_MODES:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "INVALID_SORT",
                    "message": "Sort must be one of: newest, oldest, recently_updated.",
                }
            },
        )

    filters = []
    if status_filter:
        clean_status = status_filter.strip().lower()
        if clean_status not in PARTNER_APPLICATION_STATUSES:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "INVALID_STATUS_FILTER",
                        "message": "Invalid partner application status filter.",
                    }
                },
            )
        filters.append(AgencyPartnerApplication.status == clean_status)

    if business_type and business_type.strip():
        filters.append(AgencyPartnerApplication.business_type == business_type.strip())

    if country and country.strip():
        filters.append(func.lower(AgencyPartnerApplication.country) == country.strip().lower())

    if date_from is not None:
        filters.append(AgencyPartnerApplication.created_at >= date_from)

    if date_to is not None:
        filters.append(AgencyPartnerApplication.created_at <= date_to)

    if search and search.strip():
        q = f"%{_escape_like_pattern(search.strip())}%"
        filters.append(
            or_(
                AgencyPartnerApplication.application_reference.ilike(q, escape="\\"),
                AgencyPartnerApplication.business_name.ilike(q, escape="\\"),
                AgencyPartnerApplication.full_name.ilike(q, escape="\\"),
                AgencyPartnerApplication.business_email.ilike(q, escape="\\"),
            )
        )

    count_stmt = select(func.count(AgencyPartnerApplication.id))
    if filters:
        count_stmt = count_stmt.where(and_(*filters))
    total = int((await db.execute(count_stmt)).scalar() or 0)

    list_stmt = select(AgencyPartnerApplication)
    if filters:
        list_stmt = list_stmt.where(and_(*filters))

    if sort == "oldest":
        list_stmt = list_stmt.order_by(asc(AgencyPartnerApplication.created_at), asc(AgencyPartnerApplication.id))
    elif sort == "recently_updated":
        list_stmt = list_stmt.order_by(desc(AgencyPartnerApplication.updated_at), desc(AgencyPartnerApplication.created_at))
    else:
        list_stmt = list_stmt.order_by(desc(AgencyPartnerApplication.created_at), desc(AgencyPartnerApplication.id))

    offset = (page - 1) * page_size
    list_stmt = list_stmt.offset(offset).limit(page_size)
    rows = (await db.execute(list_stmt)).scalars().all()

    items = [
        AdminPartnerApplicationListItem(
            id=row.id,
            application_reference=row.application_reference,
            business_name=row.business_name,
            full_name=row.full_name,
            business_type=row.business_type,
            country=row.country,
            client_website_count=row.client_website_count,
            status=row.status,  # type: ignore[arg-type]
            created_at=row.created_at,
            updated_at=row.updated_at,
            reviewed_at=row.reviewed_at,
        )
        for row in rows
    ]

    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    stats = await get_partner_application_stats(db)

    return AdminPartnerApplicationListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        stats=stats,
    )


async def _build_admin_application_detail(
    db: AsyncSession,
    application: AgencyPartnerApplication,
) -> AdminPartnerApplicationDetailResponse:
    """Assembles full admin application detail including reviewer, audit history, and email status."""
    # Fetch audit logs for this partner application reference
    audit_rows = (
        await db.execute(
            select(AuditLog)
            .where(
                AuditLog.entity_type == "AGENCY_PARTNER_APPLICATION",
                AuditLog.entity_id == application.application_reference,
            )
            .order_by(desc(AuditLog.created_at), desc(AuditLog.id))
        )
    ).scalars().all()

    actor_ids = {row.user_id for row in audit_rows if row.user_id is not None}
    if application.reviewed_by is not None:
        actor_ids.add(application.reviewed_by)

    actors_by_id: Dict[uuid.UUID, User] = {}
    if actor_ids:
        users = (
            await db.execute(select(User).where(User.id.in_(list(actor_ids))))
        ).scalars().all()
        for u in users:
            actors_by_id[u.id] = u

    reviewer_summary = None
    if application.reviewed_by and application.reviewed_by in actors_by_id:
        rev_user = actors_by_id[application.reviewed_by]
        reviewer_summary = AdminPartnerReviewerSummary(
            id=rev_user.id,
            name=rev_user.name,
            email=rev_user.email,
        )

    notes_updated_at: Optional[datetime] = None
    notes_updated_by: Optional[AdminPartnerReviewerSummary] = None
    audit_history: List[AdminPartnerAuditEventItem] = []

    for log_row in audit_rows:
        actor = actors_by_id.get(log_row.user_id) if log_row.user_id else None
        if log_row.action == "PARTNER_APPLICATION_NOTES_UPDATED" and notes_updated_at is None:
            notes_updated_at = log_row.created_at
            if actor:
                notes_updated_by = AdminPartnerReviewerSummary(
                    id=actor.id,
                    name=actor.name,
                    email=actor.email,
                )
        audit_history.append(
            AdminPartnerAuditEventItem(
                id=log_row.id,
                action=log_row.action,
                actor_id=log_row.user_id,
                actor_name=actor.name if actor else None,
                actor_email=actor.email if actor else None,
                metadata=log_row.metadata_json or {},
                created_at=log_row.created_at,
            )
        )

    # Fetch linked partner profile and invitations (Phase 1D; never exposes raw tokens or hashes)
    partner_row = (
        await db.execute(
            select(AgencyPartner).where(AgencyPartner.application_id == application.id)
        )
    ).scalar_one_or_none()
    partner_summary = (
        AdminPartnerAccountSummary(
            id=partner_row.id,
            partner_reference=partner_row.partner_reference,
            status=partner_row.status,  # type: ignore[arg-type]
            activated_at=partner_row.activated_at,
            created_at=partner_row.created_at,
        )
        if partner_row is not None
        else None
    )

    now_utc = datetime.now(timezone.utc)
    invitation_rows = (
        await db.execute(
            select(AgencyPartnerInvitation)
            .where(AgencyPartnerInvitation.application_id == application.id)
            .order_by(desc(AgencyPartnerInvitation.created_at))
        )
    ).scalars().all()

    invitation_summaries: List[AdminPartnerInvitationSummary] = []
    for inv in invitation_rows:
        exp = inv.expires_at.replace(tzinfo=timezone.utc) if inv.expires_at.tzinfo is None else inv.expires_at
        inv_expired = inv.status == "expired" or (inv.status == "pending" and exp <= now_utc)
        invitation_summaries.append(
            AdminPartnerInvitationSummary(
                id=inv.id,
                status=inv.status,  # type: ignore[arg-type]
                invited_email=inv.invited_email,
                expires_at=inv.expires_at,
                accepted_at=inv.accepted_at,
                revoked_at=inv.revoked_at,
                resend_count=int(inv.resend_count or 0),
                last_sent_at=inv.last_sent_at,
                created_at=inv.created_at,
                is_expired=inv_expired,
            )
        )
    latest_invitation = invitation_summaries[0] if invitation_summaries else None

    # Fetch deterministic EmailDelivery statuses for this applicant's partner lifecycle emails
    email_summaries: List[AdminPartnerEmailDeliverySummary] = []
    try:
        recipient_hash = compute_email_hmac_hash(normalize_email(application.business_email))
        ref = application.application_reference
        expected_keys = [
            build_email_idempotency_key(
                scope="partner_application_ack",
                event_key=f"partner_app:{ref}:applicant",
                recipient_hash=recipient_hash,
            ),
            build_email_idempotency_key(
                scope="partner_application_approved",
                event_key=f"partner_app:{ref}:approved",
                recipient_hash=recipient_hash,
            ),
            build_email_idempotency_key(
                scope="partner_application_rejected",
                event_key=f"partner_app:{ref}:rejected",
                recipient_hash=recipient_hash,
            ),
        ]
        for inv in invitation_rows:
            max_ver = min(int(inv.resend_count or 0), 25)
            for ver in range(max_ver + 1):
                expected_keys.append(
                    build_email_idempotency_key(
                        scope="partner_invitation",
                        event_key=f"partner_inv:{inv.id}:v{ver}",
                        recipient_hash=compute_email_hmac_hash(normalize_email(inv.invited_email)),
                    )
                )

        test_delivery_ids: List[uuid.UUID] = []
        for event_row in audit_rows:
            if getattr(event_row, "action", None) == "PARTNER_INVITATION_TEST_EMAIL_SENT":
                raw_did = (getattr(event_row, "metadata_json", None) or {}).get("delivery_id")
                if raw_did:
                    try:
                        test_delivery_ids.append(uuid.UUID(str(raw_did)))
                    except (ValueError, TypeError):
                        pass

        filter_clauses = [
            EmailDelivery.idempotency_key.in_(expected_keys),
            and_(
                EmailDelivery.recipient_hash == recipient_hash,
                EmailDelivery.template_id == "partner_activation_confirmation",
            ),
        ]
        if test_delivery_ids:
            filter_clauses.append(EmailDelivery.id.in_(test_delivery_ids))

        delivery_filter = or_(*filter_clauses)
        deliveries = (
            await db.execute(
                select(EmailDelivery)
                .where(delivery_filter)
                .order_by(desc(EmailDelivery.created_at))
            )
        ).scalars().all()

        inv_pending_by_id = {
            str(s.id): (s.status == "pending" and not s.is_expired)
            for s in invitation_summaries
        }

        def _is_delivery_retryable(d: EmailDelivery) -> bool:
            if d.status not in ("pending", "failed"):
                return False
            if d.template_id == "partner_invitation":
                dp = (d.metadata_json or {}).get("dispatch_payload") or {}
                tc = dp.get("template_context") or {}
                inv_id_str = str(tc.get("invitation_id") or "")
                if inv_id_str:
                    return inv_pending_by_id.get(inv_id_str, False)
                return bool(latest_invitation and latest_invitation.status == "pending" and not latest_invitation.is_expired)
            return True

        email_summaries = [
            AdminPartnerEmailDeliverySummary(
                id=d.id,
                recipient_email=d.recipient_email,
                template_id=d.template_id,
                status=d.status,
                provider=d.provider,
                provider_message_id=d.provider_message_id,
                attempt_count=int(d.attempt_count or 0),
                is_retryable_failure=bool(d.is_retryable_failure),
                can_retry=_is_delivery_retryable(d),
                last_error_code=d.last_error_code,
                last_error_message=d.last_error_message,
                created_at=d.created_at,
                updated_at=d.updated_at,
                sent_at=d.sent_at,
                delivered_at=d.delivered_at,
                bounced_at=d.bounced_at,
                complained_at=d.complained_at,
                failed_at=d.failed_at,
            )
            for d in deliveries
        ]
    except Exception as exc:
        logger.debug("Could not query email deliveries for partner detail: %s", type(exc).__name__)

    return AdminPartnerApplicationDetailResponse(
        id=application.id,
        application_reference=application.application_reference,
        status=application.status,  # type: ignore[arg-type]
        created_at=application.created_at,
        updated_at=application.updated_at,
        reviewed_at=application.reviewed_at,
        reviewer=reviewer_summary,
        full_name=application.full_name,
        business_email=application.business_email,
        phone_country_code=application.phone_country_code,
        phone_number=application.phone_number,
        country=application.country,
        business_name=application.business_name,
        website_url=application.website_url,
        business_type=application.business_type,
        city=application.city,
        region=application.region,
        social_profile_url=application.social_profile_url,
        client_website_count=application.client_website_count,
        client_categories=list(application.client_categories or []),
        current_security_approach=application.current_security_approach,
        partnership_interests=list(application.partnership_interests or []),
        business_description=application.business_description,
        admin_notes=application.admin_notes,
        notes_updated_at=notes_updated_at,
        notes_updated_by=notes_updated_by,
        audit_history=audit_history,
        email_deliveries=email_summaries,
        partner=partner_summary,
        latest_invitation=latest_invitation,
        invitations=invitation_summaries,
    )


async def get_partner_application_detail_admin(
    db: AsyncSession,
    *,
    application_id: uuid.UUID,
) -> AdminPartnerApplicationDetailResponse:
    stmt = select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == application_id)
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    application = (await db.execute(stmt)).scalar_one_or_none()
    if application is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "PARTNER_APPLICATION_NOT_FOUND",
                    "message": "Partner application not found.",
                }
            },
        )
    return await _build_admin_application_detail(db, application)


def _dispatch_partner_decision_email_safe(
    *,
    application_reference: str,
    full_name: str,
    business_email: str,
    decision: Literal["approved", "rejected"],
) -> Literal["queued", "deferred"]:
    """
    Dispatches applicant decision notification strictly AFTER transaction commit.
    Never exposes private internal notes or rejection reasoning.
    Never rolls back committed decision if broker/email fails.
    """
    sync_db = None
    enqueued = False
    try:
        sync_db = get_sync_db()
        if decision == "approved":
            subject = "Your SiteSecura Agency Partner Application Has Been Approved"
            template_id = "partner_application_approved"
            scope = "partner_application_approved"
            event_key = f"partner_app:{application_reference}:approved"
            text_content = (
                f"Hello {full_name},\n\n"
                "Good news!\n\n"
                "Your application to join the SiteSecura Agency Partner Program has been approved.\n\n"
                f"Application Reference: {application_reference}\n\n"
                "Please note that approval of your application and activation of your partner account are separate steps.\n\n"
                "Regards,\n\nSiteSecura Team"
            )
        else:
            subject = "Update on Your SiteSecura Partner Application"
            template_id = "partner_application_rejected"
            scope = "partner_application_rejected"
            event_key = f"partner_app:{application_reference}:rejected"
            text_content = (
                f"Hello {full_name},\n\n"
                "Thank you for applying to the SiteSecura Agency Partner Program.\n\n"
                "After reviewing your application, we are unable to approve it at this time.\n\n"
                f"Application Reference: {application_reference}\n\n"
                "Regards,\n\nSiteSecura Team"
            )

        res = EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=business_email,
            subject=subject,
            text_content=text_content,
            category="support",
            scope=scope,
            event_key=event_key,
            template_id=template_id,
            template_context={
                "full_name": full_name,
                "application_reference": application_reference,
            },
            commit=True,
        )
        enqueued = bool(res and res.enqueued)
        if res and res.delivery_id is not None:
            from app.tasks.email_tasks import maybe_execute_local_delivery_without_worker

            if maybe_execute_local_delivery_without_worker(sync_db, res.delivery_id):
                enqueued = True
    except Exception as exc:
        logger.warning(
            "email_metric=partner_decision_dispatch_failed application_reference=%s decision=%s error_type=%s",
            application_reference,
            decision,
            type(exc).__name__,
        )
    finally:
        if sync_db is not None:
            sync_db.close()

    return "queued" if enqueued else "deferred"


async def update_partner_application_status_admin(
    db: AsyncSession,
    *,
    application_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
    target_status: Literal["under_review", "approved", "rejected"],
    expected_current_status: Optional[str] = None,
    rejection_reason: Optional[str] = None,
) -> AdminPartnerStatusUpdateResponse:
    """
    Performs an audited, concurrency-safe admin transition on an AgencyPartnerApplication.
    Combines PostgreSQL FOR UPDATE row locking + atomic conditional UPDATE on previous status.
    """
    stmt = select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == application_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    application = (await db.execute(stmt)).scalar_one_or_none()
    if application is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "PARTNER_APPLICATION_NOT_FOUND",
                    "message": "Partner application not found.",
                }
            },
        )

    prev_status = application.status
    if expected_current_status is not None and prev_status != expected_current_status:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "STATUS_CONFLICT",
                    "message": f"Application status already changed to '{prev_status}'. Refresh before taking action.",
                    "current_status": prev_status,
                }
            },
        )

    # Idempotent no-op when an already-approved application receives a duplicate approve call
    if prev_status == "approved" and target_status == "approved":
        detail = await _build_admin_application_detail(db, application)
        return AdminPartnerStatusUpdateResponse(
            application=detail,
            previous_status="approved",
            new_status="approved",
            notification_email_status="skipped",
        )

    allowed_targets = ALLOWED_PARTNER_STATUS_TRANSITIONS.get(prev_status, frozenset())
    if target_status not in allowed_targets:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT
            if prev_status in ("approved", "rejected", "withdrawn")
            else http_status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "INVALID_STATUS_TRANSITION",
                    "message": f"Cannot transition application from '{prev_status}' to '{target_status}'.",
                    "current_status": prev_status,
                }
            },
        )

    now = datetime.now(timezone.utc)
    updated_notes = application.admin_notes
    if target_status == "rejected" and rejection_reason:
        stamp = now.strftime("%Y-%m-%d %H:%M UTC")
        reason_line = f"[Internal rejection reason — {stamp}]: {rejection_reason}"
        if updated_notes and updated_notes.strip():
            updated_notes = f"{updated_notes.strip()}\n\n{reason_line}"[:4000]
        else:
            updated_notes = reason_line[:4000]

    # Atomic conditional update guards against concurrent updates across dialects (including SQLite tests)
    cond_stmt = (
        update(AgencyPartnerApplication)
        .where(
            AgencyPartnerApplication.id == application_id,
            AgencyPartnerApplication.status == prev_status,
        )
        .values(
            status=target_status,
            reviewed_by=admin_user.id,
            reviewed_at=now,
            updated_at=now,
            admin_notes=updated_notes,
        )
    )
    res = await db.execute(cond_stmt)
    if (res.rowcount or 0) != 1:
        await db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "STATUS_CONFLICT",
                    "message": "Another administrator updated this application concurrently. Please refresh.",
                }
            },
        )

    if target_status == "approved":
        audit_action = "PARTNER_APPLICATION_APPROVED"
    elif target_status == "rejected":
        audit_action = "PARTNER_APPLICATION_REJECTED"
    else:
        audit_action = "PARTNER_APPLICATION_STATUS_CHANGED"

    await record_audit_event(
        db=db,
        action=audit_action,
        entity_type="AGENCY_PARTNER_APPLICATION",
        organization_id=admin_org_id,
        user_id=admin_user.id,
        entity_id=application.application_reference,
        metadata={
            "application_reference": application.application_reference,
            "previous_status": prev_status,
            "new_status": target_status,
            "has_private_rejection_reason": bool(target_status == "rejected" and rejection_reason),
        },
    )

    await db.commit()
    db.expire(application)
    refreshed = (
        await db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == application_id)
        )
    ).scalar_one()

    notification_status: Literal["queued", "deferred", "skipped"] = "skipped"
    if target_status in ("approved", "rejected"):
        notification_status = _dispatch_partner_decision_email_safe(
            application_reference=refreshed.application_reference,
            full_name=refreshed.full_name,
            business_email=refreshed.business_email,
            decision=target_status,
        )

    detail = await _build_admin_application_detail(db, refreshed)
    return AdminPartnerStatusUpdateResponse(
        application=detail,
        previous_status=prev_status,  # type: ignore[arg-type]
        new_status=refreshed.status,  # type: ignore[arg-type]
        notification_email_status=notification_status,
    )


async def update_partner_application_notes_admin(
    db: AsyncSession,
    *,
    application_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
    admin_notes: str,
) -> AdminPartnerApplicationDetailResponse:
    """Updates private internal admin notes cleanly and logs the change in AuditLog."""
    stmt = select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == application_id)
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    application = (await db.execute(stmt)).scalar_one_or_none()
    if application is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "PARTNER_APPLICATION_NOT_FOUND",
                    "message": "Partner application not found.",
                }
            },
        )

    cleaned_notes = admin_notes.strip()
    now = datetime.now(timezone.utc)
    application.admin_notes = cleaned_notes or None
    application.updated_at = now

    await record_audit_event(
        db=db,
        action="PARTNER_APPLICATION_NOTES_UPDATED",
        entity_type="AGENCY_PARTNER_APPLICATION",
        organization_id=admin_org_id,
        user_id=admin_user.id,
        entity_id=application.application_reference,
        metadata={
            "application_reference": application.application_reference,
            "note_length": len(cleaned_notes),
            "cleared": len(cleaned_notes) == 0,
        },
    )

    await db.commit()
    await db.refresh(application)
    return await _build_admin_application_detail(db, application)
