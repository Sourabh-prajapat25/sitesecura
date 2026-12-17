"""
SiteSecura - Partner Payout Profile Service (Phase 1G)

Manages:
- Method/country/currency validation (Bank Transfer, UPI)
- Fail-closed Fernet at-rest encryption & deterministic masked responses
- Single-default profile guarantee per partner per currency
- Lock enforcement preventing updates/deletion when referenced by active/paid payouts
- Admin manual verification workflow with AuditLog & post-commit email notifications
"""
from __future__ import annotations

import logging
import math
import re
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status as http_status
from sqlalchemy import and_, desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.payout_crypto import (
    decrypt_payout_secret,
    encrypt_payout_secret,
    is_payout_encryption_configured,
    mask_iban,
    mask_tail_identifier,
    mask_upi_id,
)
from app.models.alert import AuditLog
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerPayout,
    AgencyPartnerPayoutProfile,
    PARTNER_PAYOUT_PROFILE_STATUSES,
)
from app.models.user import User
from app.schemas.partner import SUPPORTED_PAYOUT_COUNTRIES
from app.services.audit_service import record_audit_event
from app.services.email_dispatch_service import EmailDispatchService

logger = logging.getLogger(__name__)

_IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")
_SWIFT_RE = re.compile(r"^[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?$")
_IBAN_RE = re.compile(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$")
_ROUTING_RE = re.compile(r"^[0-9]{9}$")
_UPI_RE = re.compile(r"^[a-z0-9._-]{2,64}@[a-z0-9]{2,32}$")
_ACCT_RE = re.compile(r"^[A-Za-z0-9-]{4,34}$")

_LOCKED_FOR_UPDATE_PAYOUT_STATUSES = ("draft", "pending_review", "approved", "processing", "on_hold", "paid")
_LOCKED_FOR_DELETE_PAYOUT_STATUSES = ("draft", "pending_review", "approved", "processing", "on_hold", "paid")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _generate_unique_profile_ref_sync(sync_db, now: datetime) -> str:
    year = now.strftime("%Y")
    for _ in range(10):
        cand = f"PP-{year}-{secrets.token_hex(4).upper()}"
        exists = sync_db.execute(
            select(AgencyPartnerPayoutProfile.id).where(AgencyPartnerPayoutProfile.profile_reference == cand)
        ).scalar_one_or_none()
        if exists is None:
            return cand
    return f"PP-{year}-{uuid.uuid4().hex[:8].upper()}"


async def _generate_unique_profile_ref(db: AsyncSession, now: datetime) -> str:
    year = now.strftime("%Y")
    for _ in range(10):
        cand = f"PP-{year}-{secrets.token_hex(4).upper()}"
        exists = (
            await db.execute(
                select(AgencyPartnerPayoutProfile.id).where(AgencyPartnerPayoutProfile.profile_reference == cand)
            )
        ).scalar_one_or_none()
        if exists is None:
            return cand
    return f"PP-{year}-{uuid.uuid4().hex[:8].upper()}"


def format_masked_destination_from_profile(profile: AgencyPartnerPayoutProfile) -> str:
    """Builds a completely non-sensitive display destination label for UI & snapshot persistence."""
    if profile.payout_method == "upi":
        return f"UPI · {profile.upi_id_masked or '••••@upi'}"
    if profile.iban_last4:
        return f"Bank Transfer ({profile.bank_name or profile.country_code}) · IBAN ••••{profile.iban_last4}"
    tail = profile.account_number_last4 or "••••"
    bank_label = profile.bank_name or profile.country_code
    return f"Bank Transfer ({bank_label}) · ••••{tail}"


def _serialize_profile_item(
    profile: AgencyPartnerPayoutProfile,
    *,
    is_locked: bool,
) -> Dict[str, Any]:
    return {
        "id": profile.id,
        "profile_reference": profile.profile_reference,
        "payout_method": profile.payout_method,
        "account_holder_name": profile.account_holder_name,
        "country_code": profile.country_code,
        "currency": profile.currency,
        "bank_name": profile.bank_name,
        "account_type": profile.account_type,
        "masked_account_number": (
            f"••••••{profile.account_number_last4}" if profile.account_number_last4 else None
        ),
        "masked_routing_number": (
            f"•••••{profile.routing_last4}" if profile.routing_last4 else None
        ),
        "ifsc_code": profile.ifsc_code,
        "swift_bic": profile.swift_bic,
        "masked_iban": f"{profile.country_code}••••••••{profile.iban_last4}" if profile.iban_last4 else None,
        "masked_upi_id": profile.upi_id_masked,
        "masked_destination": format_masked_destination_from_profile(profile),
        "verification_status": profile.verification_status,
        "verification_method": profile.verification_method,
        "verification_notes": profile.verification_notes,
        "verified_at": profile.verified_at,
        "is_default": bool(profile.is_default),
        "is_active": bool(profile.is_active),
        "is_locked_by_payout": is_locked,
        "created_at": profile.created_at,
        "updated_at": profile.updated_at,
    }


def _validate_and_encrypt_method_fields(
    *,
    payout_method: str,
    country_code: str,
    currency: str,
    bank_name: Optional[str],
    account_type: Optional[str],
    account_number: Optional[str],
    confirm_account_number: Optional[str],
    ifsc_code: Optional[str],
    routing_number: Optional[str],
    swift_bic: Optional[str],
    iban: Optional[str],
    upi_id: Optional[str],
) -> Dict[str, Any]:
    """Strictly validates payout method, country/currency parity, and encrypts secrets."""
    method = (payout_method or "").strip().lower()
    curr = (currency or "").strip().lower()
    country = (country_code or "").strip().upper()

    if method == "upi":
        if curr != "inr" or country != "IN":
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "UPI_INR_INDIA_ONLY",
                        "message": "UPI payouts are only supported for INR in India (IN).",
                    }
                },
            )
        clean_upi = (upi_id or "").strip().lower()
        if not _UPI_RE.match(clean_upi):
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "INVALID_UPI_ID",
                        "message": "Enter a valid UPI ID (e.g. name@bankhandle).",
                    }
                },
            )
        encrypted_upi = encrypt_payout_secret(clean_upi)
        return {
            "bank_name": None,
            "account_type": None,
            "account_number_encrypted": None,
            "account_number_last4": None,
            "ifsc_code": None,
            "routing_number_encrypted": None,
            "routing_last4": None,
            "swift_bic": None,
            "iban_encrypted": None,
            "iban_last4": None,
            "upi_id_encrypted": encrypted_upi,
            "upi_id_masked": mask_upi_id(clean_upi),
        }

    if method != "bank_transfer":
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "UNSUPPORTED_PAYOUT_METHOD", "message": "Unsupported payout method."}},
        )

    if not bank_name or len(bank_name.strip()) < 2:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "BANK_NAME_REQUIRED", "message": "Bank name is required for bank transfers."}},
        )

    clean_acct = "".join(ch for ch in (account_number or "").strip() if not ch.isspace())
    clean_conf = "".join(ch for ch in (confirm_account_number or "").strip() if not ch.isspace())
    clean_iban = "".join(ch for ch in (iban or "").strip().upper() if not ch.isspace()) or None
    clean_ifsc = (ifsc_code or "").strip().upper() or None
    clean_routing = "".join(ch for ch in (routing_number or "").strip() if ch.isdigit()) or None
    clean_swift = (swift_bic or "").strip().upper() or None

    if not clean_acct and not clean_iban:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "ACCOUNT_OR_IBAN_REQUIRED",
                    "message": "Account number (or IBAN) is required for bank transfers.",
                }
            },
        )

    if clean_acct:
        if not _ACCT_RE.match(clean_acct):
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "INVALID_ACCOUNT_NUMBER",
                        "message": "Bank account number must be 4-34 alphanumeric characters.",
                    }
                },
            )
        if not clean_conf or clean_acct != clean_conf:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "ACCOUNT_CONFIRMATION_MISMATCH",
                        "message": "Account number confirmation does not match.",
                    }
                },
            )

    if country == "IN":
        if not clean_ifsc or not _IFSC_RE.match(clean_ifsc):
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "INVALID_IFSC_CODE",
                        "message": "A valid 11-character IFSC code (e.g. HDFC0001234) is required for Indian bank accounts.",
                    }
                },
            )
    elif country == "US" and curr == "usd":
        if clean_routing and not _ROUTING_RE.match(clean_routing):
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "INVALID_ROUTING_NUMBER",
                        "message": "US ACH routing number must be 9 digits.",
                    }
                },
            )
        if not clean_routing and not clean_swift:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "ROUTING_OR_SWIFT_REQUIRED",
                        "message": "US bank accounts require a 9-digit ACH routing number or SWIFT/BIC.",
                    }
                },
            )
    else:
        if not clean_swift and not clean_iban:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "SWIFT_OR_IBAN_REQUIRED",
                        "message": "International bank transfers require a valid SWIFT/BIC or IBAN.",
                    }
                },
            )

    if clean_swift and not _SWIFT_RE.match(clean_swift):
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "INVALID_SWIFT_BIC",
                    "message": "SWIFT/BIC must be 8 or 11 alphanumeric characters.",
                }
            },
        )
    if clean_iban and not _IBAN_RE.match(clean_iban):
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "INVALID_IBAN",
                    "message": "IBAN format is invalid.",
                }
            },
        )

    return {
        "bank_name": bank_name.strip(),
        "account_type": account_type or "checking",
        "account_number_encrypted": encrypt_payout_secret(clean_acct) if clean_acct else None,
        "account_number_last4": clean_acct[-4:] if clean_acct else None,
        "ifsc_code": clean_ifsc,
        "routing_number_encrypted": encrypt_payout_secret(clean_routing) if clean_routing else None,
        "routing_last4": clean_routing[-4:] if clean_routing else None,
        "swift_bic": clean_swift,
        "iban_encrypted": encrypt_payout_secret(clean_iban) if clean_iban else None,
        "iban_last4": clean_iban[-4:] if clean_iban else None,
        "upi_id_encrypted": None,
        "upi_id_masked": None,
    }


async def _get_locked_profile_ids_for_update_async(
    db: AsyncSession,
    profile_ids: List[uuid.UUID],
) -> set[uuid.UUID]:
    if not profile_ids:
        return set()
    rows = (
        await db.execute(
            select(AgencyPartnerPayout.payout_profile_id)
            .where(
                AgencyPartnerPayout.payout_profile_id.in_(profile_ids),
                AgencyPartnerPayout.status.in_(_LOCKED_FOR_UPDATE_PAYOUT_STATUSES),
            )
            .distinct()
        )
    ).scalars().all()
    return set(rows)


async def list_partner_payout_profiles_async(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
) -> Dict[str, Any]:
    rows = (
        await db.execute(
            select(AgencyPartnerPayoutProfile)
            .where(
                AgencyPartnerPayoutProfile.partner_id == partner.id,
                AgencyPartnerPayoutProfile.is_active.is_(True),
            )
            .order_by(desc(AgencyPartnerPayoutProfile.is_default), desc(AgencyPartnerPayoutProfile.created_at))
        )
    ).scalars().all()
    locked_ids = await _get_locked_profile_ids_for_update_async(db, [r.id for r in rows])
    return {
        "items": [_serialize_profile_item(r, is_locked=(r.id in locked_ids)) for r in rows],
        "encryption_configured": is_payout_encryption_configured(),
        "supported_countries": list(SUPPORTED_PAYOUT_COUNTRIES),
        "supported_currencies": ["inr", "usd"],
    }


async def create_partner_payout_profile_async(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
    actor_user: User,
    actor_org_id: Optional[uuid.UUID],
    payload: Any,
) -> Dict[str, Any]:
    processed = _validate_and_encrypt_method_fields(
        payout_method=payload.payout_method,
        country_code=payload.country_code,
        currency=payload.currency,
        bank_name=payload.bank_name,
        account_type=payload.account_type,
        account_number=payload.account_number,
        confirm_account_number=payload.confirm_account_number,
        ifsc_code=payload.ifsc_code,
        routing_number=payload.routing_number,
        swift_bic=payload.swift_bic,
        iban=payload.iban,
        upi_id=payload.upi_id,
    )

    if payload.is_default:
        existing_defaults = (
            await db.execute(
                select(AgencyPartnerPayoutProfile).where(
                    AgencyPartnerPayoutProfile.partner_id == partner.id,
                    AgencyPartnerPayoutProfile.currency == payload.currency,
                    AgencyPartnerPayoutProfile.is_default.is_(True),
                    AgencyPartnerPayoutProfile.is_active.is_(True),
                )
            )
        ).scalars().all()
        for prev in existing_defaults:
            prev.is_default = False
        await db.flush()

    now_utc = _utc_now()
    ref = await _generate_unique_profile_ref(db, now_utc)
    profile = AgencyPartnerPayoutProfile(
        id=uuid.uuid4(),
        profile_reference=ref,
        partner_id=partner.id,
        payout_method=payload.payout_method,
        account_holder_name=payload.account_holder_name,
        country_code=payload.country_code,
        currency=payload.currency,
        verification_status="pending_review",
        verification_method="manual_admin_review",
        is_default=bool(payload.is_default),
        is_active=True,
        **processed,
    )
    db.add(profile)
    await db.flush()

    await record_audit_event(
        db=db,
        action="PARTNER_PAYOUT_PROFILE_CREATED",
        entity_type="AGENCY_PARTNER_PAYOUT_PROFILE",
        user_id=actor_user.id,
        organization_id=actor_org_id,
        entity_id=str(profile.id),
        metadata={
            "profile_reference": ref,
            "partner_id": str(partner.id),
            "payout_method": payload.payout_method,
            "country_code": payload.country_code,
            "currency": payload.currency,
            "masked_destination": format_masked_destination_from_profile(profile),
        },
    )
    await db.commit()
    await db.refresh(profile)
    return _serialize_profile_item(profile, is_locked=False)


async def update_partner_payout_profile_async(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
    actor_user: User,
    actor_org_id: Optional[uuid.UUID],
    profile_id: uuid.UUID,
    payload: Any,
) -> Dict[str, Any]:
    profile = (
        await db.execute(
            select(AgencyPartnerPayoutProfile).where(
                AgencyPartnerPayoutProfile.id == profile_id,
                AgencyPartnerPayoutProfile.partner_id == partner.id,
                AgencyPartnerPayoutProfile.is_active.is_(True),
            ).limit(1)
        )
    ).scalar_one_or_none()
    if profile is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "PAYOUT_PROFILE_NOT_FOUND", "message": "Payout profile not found."}},
        )

    locked = (
        await db.execute(
            select(AgencyPartnerPayout.id).where(
                AgencyPartnerPayout.payout_profile_id == profile.id,
                AgencyPartnerPayout.status.in_(_LOCKED_FOR_UPDATE_PAYOUT_STATUSES),
            ).limit(1)
        )
    ).scalar_one_or_none()

    # Checking sensitive credential/destination modification while locked
    cred_changed = any(
        val is not None
        for val in (
            payload.payout_method,
            payload.account_holder_name,
            payload.country_code,
            payload.currency,
            payload.bank_name,
            payload.account_type,
            payload.account_number,
            payload.ifsc_code,
            payload.routing_number,
            payload.swift_bic,
            payload.iban,
            payload.upi_id,
        )
    )
    if locked is not None and cred_changed:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "PAYOUT_PROFILE_LOCKED",
                    "message": "Payout details cannot be modified while locked in an active or processing payout.",
                }
            },
        )

    if payload.is_default is True:
        target_curr = payload.currency or profile.currency
        existing_defaults = (
            await db.execute(
                select(AgencyPartnerPayoutProfile).where(
                    AgencyPartnerPayoutProfile.partner_id == partner.id,
                    AgencyPartnerPayoutProfile.currency == target_curr,
                    AgencyPartnerPayoutProfile.is_default.is_(True),
                    AgencyPartnerPayoutProfile.is_active.is_(True),
                    AgencyPartnerPayoutProfile.id != profile.id,
                )
            )
        ).scalars().all()
        for prev in existing_defaults:
            prev.is_default = False
        profile.is_default = True
        await db.flush()
    elif payload.is_default is False:
        profile.is_default = False

    if cred_changed:
        new_method = payload.payout_method or profile.payout_method
        new_country = payload.country_code or profile.country_code
        new_curr = payload.currency or profile.currency
        new_holder = payload.account_holder_name or profile.account_holder_name

        acct_val = payload.account_number
        conf_val = payload.confirm_account_number
        if acct_val is None and profile.account_number_encrypted:
            acct_val = decrypt_payout_secret(profile.account_number_encrypted)
            conf_val = acct_val
        routing_val = payload.routing_number
        if routing_val is None and profile.routing_number_encrypted:
            routing_val = decrypt_payout_secret(profile.routing_number_encrypted)
        iban_val = payload.iban
        if iban_val is None and profile.iban_encrypted:
            iban_val = decrypt_payout_secret(profile.iban_encrypted)
        upi_val = payload.upi_id
        if upi_val is None and profile.upi_id_encrypted:
            upi_val = decrypt_payout_secret(profile.upi_id_encrypted)

        processed = _validate_and_encrypt_method_fields(
            payout_method=new_method,
            country_code=new_country,
            currency=new_curr,
            bank_name=payload.bank_name if payload.bank_name is not None else profile.bank_name,
            account_type=payload.account_type if payload.account_type is not None else profile.account_type,
            account_number=acct_val,
            confirm_account_number=conf_val,
            ifsc_code=payload.ifsc_code if payload.ifsc_code is not None else profile.ifsc_code,
            routing_number=routing_val,
            swift_bic=payload.swift_bic if payload.swift_bic is not None else profile.swift_bic,
            iban=iban_val,
            upi_id=upi_val,
        )
        profile.payout_method = new_method
        profile.country_code = new_country
        profile.currency = new_curr
        profile.account_holder_name = new_holder
        for k, v in processed.items():
            setattr(profile, k, v)
        profile.verification_status = "pending_review"
        profile.verification_notes = None
        profile.verified_at = None
        profile.verified_by_user_id = None

    await record_audit_event(
        db=db,
        action="PARTNER_PAYOUT_PROFILE_UPDATED",
        entity_type="AGENCY_PARTNER_PAYOUT_PROFILE",
        user_id=actor_user.id,
        organization_id=actor_org_id,
        entity_id=str(profile.id),
        metadata={
            "profile_reference": profile.profile_reference,
            "partner_id": str(partner.id),
            "credentials_updated": cred_changed,
            "masked_destination": format_masked_destination_from_profile(profile),
        },
    )
    await db.commit()
    await db.refresh(profile)
    return _serialize_profile_item(profile, is_locked=(locked is not None))


async def delete_partner_payout_profile_async(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
    actor_user: User,
    actor_org_id: Optional[uuid.UUID],
    profile_id: uuid.UUID,
) -> Dict[str, Any]:
    profile = (
        await db.execute(
            select(AgencyPartnerPayoutProfile).where(
                AgencyPartnerPayoutProfile.id == profile_id,
                AgencyPartnerPayoutProfile.partner_id == partner.id,
                AgencyPartnerPayoutProfile.is_active.is_(True),
            ).limit(1)
        )
    ).scalar_one_or_none()
    if profile is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "PAYOUT_PROFILE_NOT_FOUND", "message": "Payout profile not found."}},
        )

    referenced = (
        await db.execute(
            select(AgencyPartnerPayout.id).where(
                AgencyPartnerPayout.payout_profile_id == profile.id,
                AgencyPartnerPayout.status.in_(_LOCKED_FOR_DELETE_PAYOUT_STATUSES),
            ).limit(1)
        )
    ).scalar_one_or_none()
    if referenced is not None:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "PAYOUT_PROFILE_IN_USE",
                    "message": "This payout profile is linked to a pending or completed payout and cannot be removed.",
                }
            },
        )

    profile.is_active = False
    profile.is_default = False
    await record_audit_event(
        db=db,
        action="PARTNER_PAYOUT_PROFILE_DEACTIVATED",
        entity_type="AGENCY_PARTNER_PAYOUT_PROFILE",
        user_id=actor_user.id,
        organization_id=actor_org_id,
        entity_id=str(profile.id),
        metadata={"profile_reference": profile.profile_reference, "partner_id": str(partner.id)},
    )
    await db.commit()
    return {"status": "removed", "profile_id": str(profile.id)}


async def list_admin_payout_profiles_async(
    db: AsyncSession,
    *,
    verification_status: Optional[str] = None,
    currency: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    page = max(1, page)
    page_size = max(1, min(100, page_size))

    conditions = [AgencyPartnerPayoutProfile.is_active.is_(True)]
    if verification_status and verification_status in PARTNER_PAYOUT_PROFILE_STATUSES:
        conditions.append(AgencyPartnerPayoutProfile.verification_status == verification_status)
    if currency and currency in ("inr", "usd"):
        conditions.append(AgencyPartnerPayoutProfile.currency == currency)
    if search and search.strip():
        q = f"%{search.strip().lower()}%"
        matching_partner_ids = select(AgencyPartner.id).join(
            AgencyPartnerApplication, AgencyPartnerApplication.id == AgencyPartner.application_id
        ).where(
            or_(
                func.lower(AgencyPartner.partner_reference).like(q),
                func.lower(AgencyPartnerApplication.business_name).like(q),
            )
        )
        conditions.append(
            or_(
                func.lower(AgencyPartnerPayoutProfile.profile_reference).like(q),
                func.lower(AgencyPartnerPayoutProfile.account_holder_name).like(q),
                AgencyPartnerPayoutProfile.partner_id.in_(matching_partner_ids),
            )
        )

    where_clause = and_(*conditions)
    total = int(
        (await db.execute(select(func.count(AgencyPartnerPayoutProfile.id)).where(where_clause))).scalar_one() or 0
    )
    offset = (page - 1) * page_size
    rows = (
        await db.execute(
            select(AgencyPartnerPayoutProfile)
            .where(where_clause)
            .order_by(desc(AgencyPartnerPayoutProfile.created_at))
            .offset(offset)
            .limit(page_size)
        )
    ).scalars().all()

    partner_ids = list({r.partner_id for r in rows})
    partners: Dict[uuid.UUID, AgencyPartner] = {}
    apps: Dict[uuid.UUID, AgencyPartnerApplication] = {}
    if partner_ids:
        p_rows = (await db.execute(select(AgencyPartner).where(AgencyPartner.id.in_(partner_ids)))).scalars().all()
        partners = {p.id: p for p in p_rows}
        app_ids = [p.application_id for p in p_rows if p.application_id]
        if app_ids:
            a_rows = (
                await db.execute(select(AgencyPartnerApplication).where(AgencyPartnerApplication.id.in_(app_ids)))
            ).scalars().all()
            apps = {a.id: a for a in a_rows}

    locked_ids = await _get_locked_profile_ids_for_update_async(db, [r.id for r in rows])
    items: List[Dict[str, Any]] = []
    for r in rows:
        p = partners.get(r.partner_id)
        app_row = apps.get(p.application_id) if p else None
        base = _serialize_profile_item(r, is_locked=(r.id in locked_ids))
        items.append(
            {
                **base,
                "partner_id": r.partner_id,
                "partner_reference": p.partner_reference if p else "UNKNOWN",
                "partner_business_name": app_row.business_name if app_row else "Partner",
                "partner_status": p.status if p else "unknown",
                "admin_notes": r.admin_notes,
            }
        )

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, math.ceil(total / page_size)) if total > 0 else 1,
    }


def _dispatch_profile_status_email_sync(
    sync_db,
    *,
    partner_email: str,
    partner_name: str,
    partner_user_id: Optional[uuid.UUID],
    profile_reference: str,
    masked_destination: str,
    new_status: str,
    safe_notes: Optional[str],
) -> str:
    if not partner_email:
        return "skipped"
    try:
        res = EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=partner_email.strip().lower(),
            subject=f"SiteSecura Payout Details Update ({profile_reference})",
            text_content=f"Your payout profile {profile_reference} status is now {new_status}.",
            category="support",
            scope="partner_payout_profile_status",
            event_key=f"partner_pp_status:{profile_reference}:{new_status}",
            template_id="partner_payout_profile_status",
            template_context={
                "partner_name": partner_name,
                "profile_reference": profile_reference,
                "masked_destination": masked_destination,
                "new_status": new_status,
                "safe_notes": safe_notes or "",
            },
            user_id=partner_user_id,
            organization_id=None,
            commit=True,
        )
        return "queued" if (res and res.enqueued) else "deferred"
    except Exception as exc:
        logger.warning("payout_profile_email_failed ref=%s error=%s", profile_reference, type(exc).__name__)
        return "deferred"


async def admin_verify_payout_profile_async(
    db: AsyncSession,
    *,
    profile_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
    target_status: str,
    verification_notes: Optional[str],
    admin_notes: Optional[str],
) -> Dict[str, Any]:
    profile = (
        await db.execute(
            select(AgencyPartnerPayoutProfile).where(
                AgencyPartnerPayoutProfile.id == profile_id,
                AgencyPartnerPayoutProfile.is_active.is_(True),
            ).limit(1)
        )
    ).scalar_one_or_none()
    if profile is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "PAYOUT_PROFILE_NOT_FOUND", "message": "Payout profile not found."}},
        )

    if target_status in ("rejected", "needs_update") and (not verification_notes or len(verification_notes.strip()) < 5):
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "VERIFICATION_NOTES_REQUIRED",
                    "message": "Provide a clear reason (min 5 characters) when rejecting or requesting profile updates.",
                }
            },
        )

    prev_status = profile.verification_status
    now_utc = _utc_now()
    profile.verification_status = target_status
    profile.verification_method = "manual_admin_review"
    profile.verification_notes = verification_notes
    if admin_notes is not None:
        profile.admin_notes = admin_notes
    if target_status == "verified":
        profile.verified_at = now_utc
        profile.verified_by_user_id = admin_user.id
    else:
        profile.verified_at = None
        profile.verified_by_user_id = None

    await record_audit_event(
        db=db,
        action=f"ADMIN_PAYOUT_PROFILE_{target_status.upper()}",
        entity_type="AGENCY_PARTNER_PAYOUT_PROFILE",
        user_id=admin_user.id,
        organization_id=admin_org_id,
        entity_id=str(profile.id),
        metadata={
            "profile_reference": profile.profile_reference,
            "partner_id": str(profile.partner_id),
            "previous_status": prev_status,
            "new_status": target_status,
            "masked_destination": format_masked_destination_from_profile(profile),
        },
    )

    partner = (await db.execute(select(AgencyPartner).where(AgencyPartner.id == profile.partner_id))).scalar_one()
    app_row = (
        await db.execute(select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == partner.application_id))
    ).scalar_one_or_none()
    user_row = (
        await db.execute(select(User).where(User.id == partner.user_id))
    ).scalar_one_or_none() if partner.user_id else None

    await db.commit()
    await db.refresh(profile)

    partner_email = (user_row.email if user_row else (app_row.business_email if app_row else "")) or ""
    partner_name = (app_row.full_name if app_row else (user_row.name if user_row else "Partner")) or "Partner"
    masked_dest = format_masked_destination_from_profile(profile)
    email_status = await db.run_sync(
        lambda sync_db: _dispatch_profile_status_email_sync(
            sync_db,
            partner_email=partner_email,
            partner_name=partner_name,
            partner_user_id=partner.user_id,
            profile_reference=profile.profile_reference,
            masked_destination=masked_dest,
            new_status=target_status,
            safe_notes=verification_notes,
        )
    )
    await db.commit()

    locked_ids = await _get_locked_profile_ids_for_update_async(db, [profile.id])
    base = _serialize_profile_item(profile, is_locked=(profile.id in locked_ids))
    return {
        "profile": {
            **base,
            "partner_id": profile.partner_id,
            "partner_reference": partner.partner_reference,
            "partner_business_name": app_row.business_name if app_row else "Partner",
            "partner_status": partner.status,
            "admin_notes": profile.admin_notes,
        },
        "previous_status": prev_status,
        "new_status": target_status,
        "notification_email_status": email_status,
    }
