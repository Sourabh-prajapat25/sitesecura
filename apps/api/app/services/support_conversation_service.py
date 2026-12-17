"""
SiteSecura - Support Ticket Conversation Service (EMAIL-6)
Enforces strict visibility isolation (`public` vs `internal`), customer ownership guards,
admin reply controls, and post-commit EMAIL-3 notifications strictly on public staff replies
or customer replies.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy import asc, desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import AuthContext
from app.db.session import get_sync_db
from app.models.cms import SupportTicket, SupportTicketMessage
from app.models.user import Organization, User
from app.schemas.admin import AdminSupportTicketMessageItem
from app.schemas.shared import SupportTicketMessageResponse
from app.services.audit_service import record_audit_event
from app.services.email_dispatch_service import (
    EmailDispatchService,
    resolve_internal_support_inbox,
)

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _clean_subject_fragment(raw: Optional[str], fallback: str, max_len: int = 120) -> str:
    cleaned = str(raw or "").replace("\r", " ").replace("\n", " ").replace("\x00", " ").strip()
    return (cleaned or fallback)[:max_len]


def dispatch_staff_public_reply_email_after_commit(
    *,
    ticket: SupportTicket,
    message: SupportTicketMessage,
    customer_user: Optional[User],
    responder_name: Optional[str],
) -> None:
    """
    Sends a customer email notification ONLY when a PUBLIC staff reply commits.
    Internal notes MUST NEVER reach this function.
    """
    if message.visibility != "public":
        logger.error("Blocked accidental email dispatch for non-public message_id=%s", message.id)
        return
    if not customer_user or not customer_user.email:
        logger.warning(
            "email_metric=support_reply_no_recipient ticket_id=%s message_id=%s",
            ticket.id,
            message.id,
        )
        return

    sync_db = None
    try:
        sync_db = get_sync_db()
        ticket_ref = str(ticket.id)[:8].upper()
        safe_subj = _clean_subject_fragment(ticket.subject, "Support Ticket", max_len=100)
        EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=customer_user.email,
            subject=f"Re: [SiteSecura Support #{ticket_ref}] {safe_subj}",
            text_content=(
                f"Support posted a reply on ticket #{ticket_ref}: {(message.body or '')[:600]}"
            ),
            category="support",
            scope="support_ticket_public_reply",
            event_key=f"ticket:{ticket.id}:message:{message.id}:public_reply",
            template_id="support_ticket_public_reply",
            template_context={
                "user_name": getattr(customer_user, "name", None),
                "ticket_ref": ticket_ref,
                "ticket_subject": ticket.subject,
                "reply_body": message.body,
                "responder_name": responder_name or "SiteSecura Support",
            },
            organization_id=ticket.organization_id,
            user_id=customer_user.id,
            commit=True,
        )
    except Exception as exc:
        logger.warning(
            "email_metric=support_public_reply_dispatch_failed ticket_id=%s message_id=%s error_type=%s",
            ticket.id,
            message.id,
            type(exc).__name__,
        )
    finally:
        if sync_db is not None:
            sync_db.close()


def dispatch_customer_reply_internal_email_after_commit(
    *,
    ticket: SupportTicket,
    message: SupportTicketMessage,
    customer_user: User,
    organization: Optional[Organization],
) -> None:
    """Notifies the internal support inbox when a customer posts a new reply."""
    support_inbox = resolve_internal_support_inbox()
    if not support_inbox:
        return

    sync_db = None
    try:
        sync_db = get_sync_db()
        ticket_ref = str(ticket.id)[:8].upper()
        safe_subj = _clean_subject_fragment(ticket.subject, "Support Ticket", max_len=100)
        org_name = getattr(organization, "name", None) or "Workspace"
        EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=support_inbox,
            subject=f"[SiteSecura Support Reply] #{ticket_ref}: {safe_subj}",
            text_content=(
                f"Customer reply on ticket #{ticket_ref} in {_clean_subject_fragment(org_name, 'Workspace', 80)}: "
                f"{(message.body or '')[:500]}"
            ),
            category="support",
            scope="support_ticket_customer_reply_internal",
            event_key=f"ticket:{ticket.id}:message:{message.id}:customer_reply",
            template_id="support_ticket_customer_reply_internal",
            template_context={
                "organization_name": org_name,
                "ticket_ref": ticket_ref,
                "ticket_subject": ticket.subject,
                "reply_body": message.body,
                "customer_name": getattr(customer_user, "name", None) or customer_user.email,
            },
            organization_id=ticket.organization_id,
            commit=True,
        )
    except Exception as exc:
        logger.warning(
            "email_metric=support_customer_reply_dispatch_failed ticket_id=%s message_id=%s error_type=%s",
            ticket.id,
            message.id,
            type(exc).__name__,
        )
    finally:
        if sync_db is not None:
            sync_db.close()


async def list_customer_tickets(
    db: AsyncSession,
    *,
    user: User,
    org: Organization,
    limit: int = 50,
    offset: int = 0,
) -> List[SupportTicket]:
    bounded_limit = max(1, min(int(limit), 100))
    bounded_offset = max(0, int(offset))
    stmt = (
        select(SupportTicket)
        .where(
            or_(
                SupportTicket.organization_id == org.id,
                (SupportTicket.organization_id.is_(None) & (SupportTicket.user_id == user.id)),
            )
        )
        .order_by(desc(SupportTicket.updated_at), desc(SupportTicket.created_at))
        .offset(bounded_offset)
        .limit(bounded_limit)
    )
    return list((await db.execute(stmt)).scalars().all())


async def get_customer_ticket_with_public_messages(
    db: AsyncSession,
    *,
    ticket_id: uuid.UUID,
    user: User,
    org: Organization,
) -> Tuple[SupportTicket, List[SupportTicketMessageResponse]]:
    """
    Fetches a customer ticket and ONLY `visibility='public'` conversation messages.
    Enforces strict cross-tenant 404 isolation.
    """
    ticket_stmt = select(SupportTicket).where(
        SupportTicket.id == ticket_id,
        or_(
            SupportTicket.organization_id == org.id,
            (SupportTicket.organization_id.is_(None) & (SupportTicket.user_id == user.id)),
        ),
    )
    ticket = (await db.execute(ticket_stmt)).scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Support ticket not found.")

    # Enforce SQL-level visibility filter: internal staff notes are never selected for customers
    msg_stmt = (
        select(SupportTicketMessage, User)
        .outerjoin(User, User.id == SupportTicketMessage.author_user_id)
        .where(
            SupportTicketMessage.ticket_id == ticket.id,
            SupportTicketMessage.visibility == "public",
        )
        .order_by(asc(SupportTicketMessage.created_at))
    )
    rows = (await db.execute(msg_stmt)).all()
    public_messages: List[SupportTicketMessageResponse] = []
    for msg, author in rows:
        display_name = "SiteSecura Support" if msg.author_type == "staff" else (getattr(author, "name", None) or "Customer")
        public_messages.append(
            SupportTicketMessageResponse(
                id=msg.id,
                ticket_id=msg.ticket_id,
                author_type=msg.author_type,
                author_name=display_name,
                visibility="public",
                body=msg.body,
                created_at=msg.created_at,
            )
        )
    return ticket, public_messages


async def create_customer_ticket_reply(
    db: AsyncSession,
    *,
    ticket_id: uuid.UUID,
    user: User,
    org: Organization,
    body_text: str,
) -> Tuple[SupportTicket, SupportTicketMessage]:
    clean_body = (body_text or "").strip()
    if not clean_body:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reply message cannot be empty.",
        )

    ticket_stmt = select(SupportTicket).where(
        SupportTicket.id == ticket_id,
        or_(
            SupportTicket.organization_id == org.id,
            (SupportTicket.organization_id.is_(None) & (SupportTicket.user_id == user.id)),
        ),
    )
    ticket = (await db.execute(ticket_stmt)).scalar_one_or_none()
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Support ticket not found.")

    now = _utc_now()
    msg = SupportTicketMessage(
        id=uuid.uuid4(),
        ticket_id=ticket.id,
        author_user_id=user.id,
        author_type="customer",
        visibility="public",
        body=clean_body,
    )
    db.add(msg)
    if ticket.status == "closed":
        ticket.status = "open"
    ticket.updated_at = now
    await db.flush()

    await record_audit_event(
        db=db,
        action="SUPPORT_TICKET_CUSTOMER_REPLY",
        entity_type="SUPPORT_TICKET",
        organization_id=ticket.organization_id,
        user_id=user.id,
        entity_id=str(ticket.id),
        metadata={"message_id": str(msg.id)},
    )
    return ticket, msg


async def list_admin_ticket_messages(
    db: AsyncSession,
    *,
    ticket_id: uuid.UUID,
) -> Tuple[SupportTicket, List[AdminSupportTicketMessageItem]]:
    ticket = await db.get(SupportTicket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Support ticket not found.")

    stmt = (
        select(SupportTicketMessage, User)
        .outerjoin(User, User.id == SupportTicketMessage.author_user_id)
        .where(SupportTicketMessage.ticket_id == ticket.id)
        .order_by(asc(SupportTicketMessage.created_at))
    )
    rows = (await db.execute(stmt)).all()
    items: List[AdminSupportTicketMessageItem] = []
    for msg, author in rows:
        items.append(
            AdminSupportTicketMessageItem(
                id=msg.id,
                ticket_id=msg.ticket_id,
                author_user_id=msg.author_user_id,
                author_email=getattr(author, "email", None),
                author_name=getattr(author, "name", None) or ("SiteSecura Staff" if msg.author_type == "staff" else "Customer"),
                author_type=msg.author_type,
                visibility=msg.visibility,
                body=msg.body,
                created_at=msg.created_at,
            )
        )
    return ticket, items


async def create_admin_ticket_message(
    db: AsyncSession,
    *,
    admin_user: User,
    ticket_id: uuid.UUID,
    body_text: str,
    visibility: str,
) -> Tuple[SupportTicket, SupportTicketMessage, Optional[User]]:
    clean_vis = (visibility or "").strip().lower()
    if clean_vis not in ("public", "internal"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Visibility must be 'public' or 'internal'.",
        )

    clean_body = (body_text or "").strip()
    if not clean_body:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message body cannot be empty.",
        )

    ticket = await db.get(SupportTicket, ticket_id)
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Support ticket not found.")

    now = _utc_now()
    msg = SupportTicketMessage(
        id=uuid.uuid4(),
        ticket_id=ticket.id,
        author_user_id=admin_user.id,
        author_type="staff",
        visibility=clean_vis,
        body=clean_body,
    )
    db.add(msg)
    ticket.updated_at = now
    await db.flush()

    customer_user: Optional[User] = None
    if clean_vis == "public" and ticket.user_id:
        customer_user = await db.get(User, ticket.user_id)

    await record_audit_event(
        db=db,
        action="SUPPORT_TICKET_PUBLIC_REPLY" if clean_vis == "public" else "SUPPORT_TICKET_INTERNAL_NOTE",
        entity_type="SUPPORT_TICKET",
        organization_id=ticket.organization_id,
        user_id=admin_user.id,
        entity_id=str(ticket.id),
        metadata={"message_id": str(msg.id), "visibility": clean_vis},
    )
    return ticket, msg, customer_user
