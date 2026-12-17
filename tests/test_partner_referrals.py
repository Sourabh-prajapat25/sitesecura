"""
SiteSecura - Phase 1E: Agency Partner Client Referrals, Customer Confirmation & Attribution Tests

Covers:
1. Partner authorization & workspace isolation (`require_active_partner`, User.role=='agency' separation, cross-partner scoping)
2. Website URL validation & SSRF safety without network calls, duplicate referral prevention
3. HMAC-SHA256 confirmation token security (at-rest hashing, sealed dispatch, rate limits, rotation/cooldown, withdrawal, expiry)
4. Customer confirmation workflow (auth, email_verified enforcement, email mismatch rejection, org role/ownership, prior paid payment & existing attribution blocking, decline flow, single-use replay rejection)
5. Admin triage & attribution engine (stats/search/filter/sort, eligibility checks + domain consistency signal, optimistic concurrency, atomic AgencyPartnerAttribution creation, mandatory rejection reason, privacy isolation of admin_notes & internal rejection_reason)
6. Partner dashboard live `referral_metrics` and email task pre-send validity guard & scrubbing
"""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

_ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_API_DIR = os.path.join(_ROOT_DIR, "apps", "api")
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from apps.api.main import app
import app.core.security as security_module
import app.db.session as session_module
import app.core.rate_limit as rate_limit_module
from app.core.config import settings
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
from app.db.session import get_db
from app.models.alert import AuditLog
from app.models.billing import PaymentTransaction, Subscription
from app.models.email import EmailDelivery
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerAttribution,
    AgencyPartnerReferral,
    AgencyPartnerReferralConfirmation,
)
from app.models.user import Organization, OrganizationMember, User
from app.models.website import Website
from app.services.email_dispatch_service import EmailDispatchResult
from app.services.email_providers.fake import FakeEmailProvider
import app.services.partner_account_service as partner_account_module
import app.services.partner_application_service as partner_app_module
import app.services.partner_referral_service as partner_ref_module
import app.tasks.email_tasks as email_tasks_module

TEST_DB_FILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "test_partner_referrals.sqlite3")
)
TEST_ASYNC_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_URL = f"sqlite:///{TEST_DB_FILE}"

test_async_engine = create_async_engine(
    TEST_ASYNC_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_async_engine.sync_engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestingAsyncSessionLocal = async_sessionmaker(
    bind=test_async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

test_sync_engine = create_engine(
    TEST_SYNC_URL,
    connect_args={"check_same_thread": False},
)
TestingSyncSessionLocal = sessionmaker(
    bind=test_sync_engine,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def _override_get_db():
    async with TestingAsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def _override_get_sync_db():
    return TestingSyncSessionLocal()


async def _reset_db():
    async with test_async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)


@pytest.fixture(autouse=True)
def setup_partner_referrals_db(monkeypatch):
    _memory_rate_limits.clear()
    async def _isolated_no_redis():
        raise ConnectionError("Isolated unit test uses in-memory rate limit fallback")

    monkeypatch.setattr(rate_limit_module, "get_redis_client", _isolated_no_redis)
    prev_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(session_module, "AsyncSessionLocal", TestingAsyncSessionLocal)
    monkeypatch.setattr(session_module, "sync_engine", test_sync_engine)
    monkeypatch.setattr(session_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(partner_app_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(partner_account_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(partner_ref_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(settings, "EMAIL_APP_URL", "https://sitesecura.com")
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "PARTNER_REFERRAL_RESEND_COOLDOWN_SECONDS", 60)
    asyncio.run(_reset_db())

    yield

    app.dependency_overrides = prev_overrides
    asyncio.run(test_async_engine.dispose())
    test_sync_engine.dispose()
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


def _admin_headers(uid: str = "adminref1") -> Dict[str, str]:
    return {"Authorization": f"Bearer dev-token-{uid}-admin"}


def _seed_partner(
    *,
    uid: str = "partner1",
    email: str = "partner1@agencyone.example",
    business_name: str = "Agency One Digital",
    partner_status: str = "active",
    user_role: str = "user",
) -> tuple[User, AgencyPartnerApplication, AgencyPartner]:
    with TestingSyncSessionLocal() as db:
        user = User(
            id=uuid.uuid4(),
            firebase_uid=uid,
            email=email,
            name="Partner Contact",
            role=user_role,
            is_active=True,
        )
        db.add(user)
        db.flush()

        org = Organization(
            id=uuid.uuid4(),
            name=f"{business_name} Org",
            owner_id=user.id,
            type="agency" if user_role == "agency" else "personal",
        )
        db.add(org)
        db.flush()
        user.organization_id = org.id
        db.add(
            OrganizationMember(
                id=uuid.uuid4(),
                organization_id=org.id,
                user_id=user.id,
                role="owner",
            )
        )

        app_row = AgencyPartnerApplication(
            id=uuid.uuid4(),
            application_reference=f"SP-2026-{uuid.uuid4().hex[:8].upper()}",
            full_name="Partner Contact",
            business_email=email,
            phone_country_code="+1",
            phone_number="4155550199",
            country="United States",
            business_name=business_name,
            website_url=f"https://{email.split('@')[1]}",
            business_type="Web Development Agency",
            city="Austin",
            region="Texas",
            social_profile_url="https://linkedin.com/company/agencyone",
            client_website_count="6-20",
            client_categories=["Small Business Websites"],
            current_security_approach="Manual security hygiene",
            partnership_interests=["Refer clients and earn commission."],
            business_description="Full-service web design and maintenance studio.",
            submission_fingerprint=uuid.uuid4().hex + uuid.uuid4().hex,
            status="approved",
            reviewed_at=datetime.now(timezone.utc),
        )
        db.add(app_row)
        db.flush()

        partner = AgencyPartner(
            id=uuid.uuid4(),
            partner_reference=f"PART-2026-{uuid.uuid4().hex[:8].upper()}",
            application_id=app_row.id,
            user_id=user.id,
            status=partner_status,
            activated_at=datetime.now(timezone.utc) if partner_status == "active" else None,
        )
        db.add(partner)
        db.commit()
        db.refresh(user)
        db.refresh(app_row)
        db.refresh(partner)
        return user, app_row, partner


def _seed_customer_user_and_org(
    *,
    uid: str = "custuser1",
    email: str = "jordan@brightleaf.example",
    org_name: str = "BrightLeaf Bakery",
    plan: str = "free",
    with_paid_tx: bool = False,
    with_paid_sub_marker: bool = False,
    website_domains: Optional[List[str]] = None,
    member_only_role: Optional[str] = None,
) -> tuple[User, Organization]:
    with TestingSyncSessionLocal() as db:
        owner_user = User(
            id=uuid.uuid4(),
            firebase_uid=uid,
            email=email,
            name="Jordan Customer",
            role="user",
            is_active=True,
        )
        db.add(owner_user)
        db.flush()

        actual_owner_id = owner_user.id
        if member_only_role:
            other_owner = User(
                id=uuid.uuid4(),
                firebase_uid=f"{uid}realowner",
                email=f"owner.{uid}@other.example",
                name="Real Owner",
                role="user",
                is_active=True,
            )
            db.add(other_owner)
            db.flush()
            actual_owner_id = other_owner.id

        org = Organization(
            id=uuid.uuid4(),
            name=org_name,
            owner_id=actual_owner_id,
            type="personal",
        )
        db.add(org)
        db.flush()
        owner_user.organization_id = org.id

        if member_only_role:
            db.add(
                OrganizationMember(
                    id=uuid.uuid4(),
                    organization_id=org.id,
                    user_id=other_owner.id,
                    role="owner",
                )
            )
            db.add(
                OrganizationMember(
                    id=uuid.uuid4(),
                    organization_id=org.id,
                    user_id=owner_user.id,
                    role=member_only_role,
                )
            )
        else:
            db.add(
                OrganizationMember(
                    id=uuid.uuid4(),
                    organization_id=org.id,
                    user_id=owner_user.id,
                    role="owner",
                )
            )

        sub = Subscription(
            id=uuid.uuid4(),
            organization_id=org.id,
            plan=plan,
            status="active",
            stripe_customer_id=f"cust_{org.id.hex[:12]}",
            amount_cents=2900 if with_paid_sub_marker else 0,
            last_payment_succeeded_at=datetime.now(timezone.utc) if with_paid_sub_marker else None,
            provider_subscription_id="sub_paid_123" if with_paid_sub_marker else None,
        )
        db.add(sub)

        if with_paid_tx:
            db.add(
                PaymentTransaction(
                    id=uuid.uuid4(),
                    organization_id=org.id,
                    provider="dodo",
                    provider_payment_id=f"pay_{uuid.uuid4().hex[:10]}",
                    amount=2900,
                    currency="USD",
                    status="succeeded",
                    plan=plan if plan != "free" else "basic",
                )
            )

        for dom in website_domains or []:
            db.add(
                Website(
                    id=uuid.uuid4(),
                    organization_id=org.id,
                    name=dom,
                    domain=dom,
                    normalized_domain=dom.lower(),
                )
            )

        db.commit()
        db.refresh(owner_user)
        db.refresh(org)
        return owner_user, org


def _valid_referral_payload(**overrides: Any) -> Dict[str, Any]:
    base = {
        "customer_business_name": "BrightLeaf Bakery",
        "customer_contact_name": "Jordan Patel",
        "customer_email": "jordan@brightleaf.example",
        "website_url": "https://www.brightleaf.example/shop",
        "relationship_description": "We redesigned BrightLeaf Bakery's storefront and provide ongoing website care.",
        "business_type": "E-commerce / Retail",
        "estimated_website_count": "1-5",
        "additional_context": "Preparing launch security audit.",
        "partner_consent_confirmed": True,
    }
    base.update(overrides)
    return base


def _submit_referral_capturing_token(
    client: TestClient,
    partner_uid: str,
    **payload_overrides: Any,
) -> tuple[Dict[str, Any], str]:
    captured: Dict[str, str] = {}

    def _capture_dispatch(sync_db, **kwargs):
        ctx = kwargs.get("template_context") or {}
        sealed = ctx.get("sealed_referral_token")
        if sealed:
            captured["raw_token"] = partner_ref_module.unseal_referral_confirmation_token(sealed)
        return EmailDispatchResult(enqueued=True, status="pending", delivery_id=uuid.uuid4())

    with patch.object(
        partner_ref_module.EmailDispatchService,
        "dispatch_email",
        side_effect=_capture_dispatch,
    ):
        resp = client.post(
            "/api/v1/partner/referrals",
            headers={"Authorization": f"Bearer dev-token-{partner_uid}-user"},
            json=_valid_referral_payload(**payload_overrides),
        )
    assert resp.status_code == 201, resp.text
    assert captured.get("raw_token"), "Expected sealed referral token in confirmation dispatch"
    return resp.json(), captured["raw_token"]


_ORIG_VERIFY_FIREBASE = security_module.verify_firebase_id_token


def _patch_firebase_identity(monkeypatch, *, uid: str, email: str, email_verified: bool = True):
    def _mock_verify(token: str):
        if token.strip().startswith("dev-token-"):
            return _ORIG_VERIFY_FIREBASE(token)
        return {
            "uid": uid,
            "email": email,
            "email_verified": email_verified,
            "name": "Verified Tester",
            "role": "user",
        }

    monkeypatch.setattr(security_module, "verify_firebase_id_token", _mock_verify)


# ---------------------------------------------------------------------------
# 1. Partner Authorization & Separation
# ---------------------------------------------------------------------------


def test_partner_referral_endpoints_require_active_partner_and_reject_saas_agency_role():
    client = TestClient(app)

    # Unauthenticated
    r_unauth = client.get("/api/v1/partner/referrals")
    assert r_unauth.status_code == 401

    # Ordinary user & SaaS agency user without AgencyPartner profile
    for uid, role in [("custregular", "user"), ("saasagency1", "agency")]:
        with TestingSyncSessionLocal() as db:
            db.add(
                User(
                    id=uuid.uuid4(),
                    firebase_uid=uid,
                    email=f"{uid}@example.com",
                    name="Test",
                    role=role,
                    is_active=True,
                )
            )
            db.commit()
        res_get = client.get(
            "/api/v1/partner/referrals",
            headers={"Authorization": f"Bearer dev-token-{uid}-{role}"},
        )
        assert res_get.status_code == 403
        res_post = client.post(
            "/api/v1/partner/referrals",
            headers={"Authorization": f"Bearer dev-token-{uid}-{role}"},
            json=_valid_referral_payload(),
        )
        assert res_post.status_code == 403

    # Invited / suspended / deactivated partner accounts
    for idx, pstatus in enumerate(("invited", "suspended", "deactivated")):
        uid = f"badpartner{idx}"
        _seed_partner(
            uid=uid,
            email=f"{uid}@studio{idx}.example",
            business_name=f"Studio {idx}",
            partner_status=pstatus,
        )
        r = client.post(
            "/api/v1/partner/referrals",
            headers={"Authorization": f"Bearer dev-token-{uid}-user"},
            json=_valid_referral_payload(),
        )
        assert r.status_code == 403


def test_cross_partner_referral_isolation():
    _seed_partner(uid="parta", email="a@agencya.example", business_name="Agency A")
    _seed_partner(uid="partb", email="b@agencyb.example", business_name="Agency B")
    client = TestClient(app)

    created, _ = _submit_referral_capturing_token(client, "parta")
    ref_id = created["id"]

    # Partner B cannot see Partner A's referral in list, detail, resend, or withdraw
    b_headers = {"Authorization": "Bearer dev-token-partb-user"}
    list_b = client.get("/api/v1/partner/referrals", headers=b_headers)
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0

    assert client.get(f"/api/v1/partner/referrals/{ref_id}", headers=b_headers).status_code in (403, 404)
    assert (
        client.post(f"/api/v1/partner/referrals/{ref_id}/resend-confirmation", headers=b_headers).status_code
        in (403, 404)
    )
    assert (
        client.post(f"/api/v1/partner/referrals/{ref_id}/withdraw", headers=b_headers).status_code
        in (403, 404)
    )


# ---------------------------------------------------------------------------
# 2. Validation, SSRF Protection, Duplicates & Token Cryptography
# ---------------------------------------------------------------------------


def test_referral_submission_validation_ssrf_and_self_referral_guards():
    _seed_partner(uid="partval", email="lead@northstar.example", business_name="Northstar")
    client = TestClient(app)
    headers = {"Authorization": "Bearer dev-token-partval-user"}

    bad_urls = [
        "http://127.0.0.1/admin",
        "http://localhost:3000",
        "http://169.254.169.254/latest/meta-data",
        "https://192.168.1.5",
        "ftp://example.com",
        "https://user:pass@example.com",
        "not-a-url",
    ]
    for bad in bad_urls:
        r = client.post(
            "/api/v1/partner/referrals",
            headers=headers,
            json=_valid_referral_payload(website_url=bad),
        )
        assert r.status_code in (400, 422), f"Expected rejection for URL {bad}, got {r.status_code}"

    # Consent unchecked
    r_no_consent = client.post(
        "/api/v1/partner/referrals",
        headers=headers,
        json=_valid_referral_payload(partner_consent_confirmed=False),
    )
    assert r_no_consent.status_code in (400, 422)

    # Self-referral using partner's own email
    r_self = client.post(
        "/api/v1/partner/referrals",
        headers=headers,
        json=_valid_referral_payload(customer_email="lead@northstar.example"),
    )
    assert r_self.status_code in (400, 409, 422)


def test_duplicate_referral_protection_and_resend_withdraw_lifecycle(monkeypatch):
    _seed_partner(uid="partdup", email="owner@alphaweb.example", business_name="Alpha Web")
    client = TestClient(app)
    headers = {"Authorization": "Bearer dev-token-partdup-user"}

    created, raw_token_1 = _submit_referral_capturing_token(
        client,
        "partdup",
        website_url="https://WWW.BrightLeaf.example/pricing",
    )
    assert created["normalized_website_domain"] == "www.brightleaf.example"
    ref_id = created["id"]

    # Confirm plaintext token is NOT stored in DB or dispatch payload
    with TestingSyncSessionLocal() as db:
        conf_rows = db.execute(select(AgencyPartnerReferralConfirmation)).scalars().all()
        assert len(conf_rows) == 1
        assert conf_rows[0].token_hash != raw_token_1
        assert len(conf_rows[0].token_hash) == 64

    # Duplicate active referral with same customer email -> 409
    with patch.object(
        partner_ref_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(enqueued=True, status="pending", delivery_id=uuid.uuid4()),
    ):
        dup = client.post(
            "/api/v1/partner/referrals",
            headers=headers,
            json=_valid_referral_payload(website_url="https://www.brightleaf.example"),
        )
    assert dup.status_code == 409

    # Cooldown prevents immediate resend
    monkeypatch.setattr(settings, "PARTNER_REFERRAL_RESEND_COOLDOWN_SECONDS", 60)
    r_cd = client.post(
        f"/api/v1/partner/referrals/{ref_id}/resend-confirmation",
        headers=headers,
    )
    assert r_cd.status_code == 429

    # Once cooldown passes, resend rotates token & invalidates old token
    monkeypatch.setattr(settings, "PARTNER_REFERRAL_RESEND_COOLDOWN_SECONDS", 0)
    captured_2: Dict[str, str] = {}

    def _capture_resend(sync_db, **kwargs):
        sealed = (kwargs.get("template_context") or {}).get("sealed_referral_token")
        if sealed:
            captured_2["tok"] = partner_ref_module.unseal_referral_confirmation_token(sealed)
        return EmailDispatchResult(enqueued=True, status="pending", delivery_id=uuid.uuid4())

    with patch.object(
        partner_ref_module.EmailDispatchService,
        "dispatch_email",
        side_effect=_capture_resend,
    ):
        r_resend = client.post(
            f"/api/v1/partner/referrals/{ref_id}/resend-confirmation",
            headers=headers,
        )
    assert r_resend.status_code == 200
    assert r_resend.json()["referral"]["confirmation_resend_count"] == 1
    raw_token_2 = captured_2["tok"]
    assert raw_token_2 != raw_token_1

    # Old token is revoked; new token validates cleanly
    v1 = client.post("/api/v1/customer-referrals/validate", json={"token": raw_token_1})
    assert v1.status_code == 200
    assert v1.json()["valid"] is False
    v2 = client.post("/api/v1/customer-referrals/validate", json={"token": raw_token_2})
    assert v2.status_code == 200
    assert v2.json()["valid"] is True

    # Withdraw marks withdrawn & revokes active token, allowing a fresh submission later
    r_wd = client.post(f"/api/v1/partner/referrals/{ref_id}/withdraw", headers=headers)
    assert r_wd.status_code == 200
    assert r_wd.json()["referral"]["status"] == "withdrawn"

    v_after_wd = client.post("/api/v1/customer-referrals/validate", json={"token": raw_token_2})
    assert v_after_wd.json()["valid"] is False

    # Re-submission now succeeds cleanly
    recreated, _ = _submit_referral_capturing_token(client, "partdup")
    assert recreated["referral_reference"] != created["referral_reference"]


def test_validate_customer_referral_rate_limiting():
    client = TestClient(app)
    for i in range(20):
        res = client.post("/api/v1/customer-referrals/validate", json={"token": f"invalidtoken_{i:010d}"})
        assert res.status_code == 200
        assert res.json()["valid"] is False
    res_21 = client.post("/api/v1/customer-referrals/validate", json={"token": "invalidtoken_overflow_21"})
    assert res_21.status_code == 429


# ---------------------------------------------------------------------------
# 3. Customer Confirmation, Eligibility & Decline Flows
# ---------------------------------------------------------------------------


def test_customer_confirmation_auth_verification_and_email_mismatch_guards(monkeypatch):
    _seed_partner(uid="partc1", email="hello@studio1.example")
    customer_user, org = _seed_customer_user_and_org(
        uid="custjordan",
        email="jordan@brightleaf.example",
        org_name="BrightLeaf Free Org",
        plan="free",
    )
    client = TestClient(app)
    created, raw_token = _submit_referral_capturing_token(client, "partc1")

    # 1. Unauthenticated confirm -> 401
    r_unauth = client.post(
        "/api/v1/customer-referrals/confirm",
        json={"token": raw_token, "organization_id": str(org.id)},
    )
    assert r_unauth.status_code == 401

    # 2. Unverified Firebase email -> 403
    _patch_firebase_identity(
        monkeypatch,
        uid="custjordan",
        email="jordan@brightleaf.example",
        email_verified=False,
    )
    r_unver = client.post(
        "/api/v1/customer-referrals/confirm",
        headers={"Authorization": "Bearer fake-jwt-token"},
        json={"token": raw_token, "organization_id": str(org.id)},
    )
    assert r_unver.status_code == 403
    assert r_unver.json()["detail"]["error"]["code"] == "EMAIL_VERIFICATION_REQUIRED"

    # 3. Verified email mismatch -> 403
    _seed_customer_user_and_org(
        uid="custwrong",
        email="someoneelse@other.example",
        org_name="Wrong Email Org",
    )
    _patch_firebase_identity(
        monkeypatch,
        uid="custwrong",
        email="someoneelse@other.example",
        email_verified=True,
    )
    r_mismatch = client.post(
        "/api/v1/customer-referrals/confirm",
        headers={"Authorization": "Bearer fake-jwt-token"},
        json={"token": raw_token, "organization_id": str(org.id)},
    )
    assert r_mismatch.status_code == 403
    assert r_mismatch.json()["detail"]["error"]["code"] == "REFERRAL_EMAIL_MISMATCH"


def test_customer_eligible_orgs_and_paid_attribution_blocking(monkeypatch):
    _, _, partner_a = _seed_partner(uid="partelig", email="p@studioelig.example", business_name="Elig Studio")
    _, _, partner_b = _seed_partner(uid="partother", email="p2@otherelig.example", business_name="Other Studio")

    # One customer user with multiple organizations: free eligible, prior paid tx, attributed org, viewer-only org
    cust_user, org_free = _seed_customer_user_and_org(
        uid="multiuser",
        email="jordan@brightleaf.example",
        org_name="BrightLeaf New Org",
        plan="free",
        website_domains=["brightleaf.example"],
    )
    with TestingSyncSessionLocal() as db:
        org_paid = Organization(
            id=uuid.uuid4(),
            name="BrightLeaf Paid Org",
            owner_id=cust_user.id,
            type="personal",
        )
        org_attr = Organization(
            id=uuid.uuid4(),
            name="BrightLeaf Already Attributed Org",
            owner_id=cust_user.id,
            type="personal",
        )
        other_owner = User(
            id=uuid.uuid4(),
            firebase_uid="someoneelse9",
            email="lead@someoneelse9.example",
            name="Lead",
            role="user",
            is_active=True,
        )
        db.add_all([org_paid, org_attr, other_owner])
        db.flush()
        org_viewer = Organization(
            id=uuid.uuid4(),
            name="Viewer Only Org",
            owner_id=other_owner.id,
            type="personal",
        )
        db.add(org_viewer)
        db.flush()
        db.add_all(
            [
                OrganizationMember(id=uuid.uuid4(), organization_id=org_paid.id, user_id=cust_user.id, role="owner"),
                OrganizationMember(id=uuid.uuid4(), organization_id=org_attr.id, user_id=cust_user.id, role="owner"),
                OrganizationMember(id=uuid.uuid4(), organization_id=org_viewer.id, user_id=cust_user.id, role="viewer"),
                PaymentTransaction(
                    id=uuid.uuid4(),
                    organization_id=org_paid.id,
                    provider="dodo",
                    provider_payment_id="pay_hist_001",
                    amount=2900,
                    currency="USD",
                    status="succeeded",
                    plan="basic",
                ),
                AgencyPartnerReferral(
                    id=uuid.uuid4(),
                    referral_reference="REF-2026-PREV0001",
                    partner_id=partner_b.id,
                    customer_business_name="BrightLeaf Old",
                    customer_contact_name="Other Owner",
                    customer_email_normalized="other.owner@oldbright.example",
                    submitted_website_url="https://oldbright.example",
                    normalized_website_domain="oldbright.example",
                    relationship_description="Prior relationship verified by another partner.",
                    partner_consent_confirmed=True,
                    status="approved",
                    expires_at=datetime.now(timezone.utc) + timedelta(days=7),
                ),
            ]
        )
        db.flush()
        prev_ref_id = db.execute(
            select(AgencyPartnerReferral.id).where(AgencyPartnerReferral.referral_reference == "REF-2026-PREV0001")
        ).scalar_one()
        db.add(
            AgencyPartnerAttribution(
                id=uuid.uuid4(),
                referral_id=prev_ref_id,
                partner_id=partner_b.id,
                organization_id=org_attr.id,
                customer_user_id=cust_user.id,
                status="active",
                attributed_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
        org_paid_id, org_attr_id, org_viewer_id = org_paid.id, org_attr.id, org_viewer.id

    client = TestClient(app)
    created, raw_token = _submit_referral_capturing_token(client, "partelig")

    _patch_firebase_identity(monkeypatch, uid="multiuser", email="jordan@brightleaf.example", email_verified=True)
    auth_headers = {"Authorization": "Bearer fake-jwt-token"}

    r_orgs = client.get(
        "/api/v1/customer-referrals/eligible-organizations?submitted_domain=brightleaf.example",
        headers=auth_headers,
    )
    assert r_orgs.status_code == 200
    items_by_id = {x["organization_id"]: x for x in r_orgs.json()["organizations"]}
    assert str(org_free.id) in items_by_id
    assert items_by_id[str(org_free.id)]["eligible"] is True
    assert items_by_id[str(org_free.id)]["domain_match_status"] == "matched_website_in_org"

    # Also verify non-matching submitted_domain flags non-blocking review signal
    r_orgs_diff = client.get(
        "/api/v1/customer-referrals/eligible-organizations?submitted_domain=unrelated-site.example",
        headers=auth_headers,
    )
    assert r_orgs_diff.status_code == 200
    assert (
        {x["organization_id"]: x for x in r_orgs_diff.json()["organizations"]}[str(org_free.id)][
            "domain_match_status"
        ]
        == "different_domain_in_org_admin_review_required"
    )

    assert items_by_id[str(org_paid_id)]["eligible"] is False
    assert "paid subscription" in (items_by_id[str(org_paid_id)]["ineligible_reason"] or "").lower()

    assert items_by_id[str(org_attr_id)]["eligible"] is False
    assert "attributed" in (items_by_id[str(org_attr_id)]["ineligible_reason"] or "").lower()

    # Viewer-only org must not appear in eligible organizations list & confirm must fail
    assert str(org_viewer_id) not in items_by_id

    for blocked_id, expected_status in [(org_paid_id, 409), (org_attr_id, 409), (org_viewer_id, 403)]:
        r_blk = client.post(
            "/api/v1/customer-referrals/confirm",
            headers=auth_headers,
            json={"token": raw_token, "organization_id": str(blocked_id)},
        )
        assert r_blk.status_code == expected_status

    # Confirming with eligible free org succeeds cleanly & replay fails
    with patch.object(
        partner_ref_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(enqueued=True, status="pending", delivery_id=uuid.uuid4()),
    ):
        r_ok = client.post(
            "/api/v1/customer-referrals/confirm",
            headers=auth_headers,
            json={"token": raw_token, "organization_id": str(org_free.id)},
        )
    assert r_ok.status_code == 200, r_ok.text
    assert r_ok.json()["status"] == "customer_confirmed"

    # Single-use token replay fails
    r_replay = client.post(
        "/api/v1/customer-referrals/confirm",
        headers=auth_headers,
        json={"token": raw_token, "organization_id": str(org_free.id)},
    )
    assert r_replay.status_code == 409


def test_customer_decline_flow_closes_referral_and_blocks_confirmation(monkeypatch):
    _seed_partner(uid="partdec", email="p@decstudio.example")
    _, org = _seed_customer_user_and_org(uid="custdec", email="jordan@brightleaf.example")
    client = TestClient(app)

    created, raw_token = _submit_referral_capturing_token(client, "partdec")
    with patch.object(
        partner_ref_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(enqueued=True, status="pending", delivery_id=uuid.uuid4()),
    ):
        r_dec = client.post(
            "/api/v1/customer-referrals/decline",
            json={"token": raw_token, "reason": "We already handle security in-house."},
        )
    assert r_dec.status_code == 200
    assert r_dec.json()["status"] == "declined"

    # Subsequent validate & confirm fail
    assert client.post("/api/v1/customer-referrals/validate", json={"token": raw_token}).json()["valid"] is False
    _patch_firebase_identity(monkeypatch, uid="custdec", email="jordan@brightleaf.example", email_verified=True)
    r_conf = client.post(
        "/api/v1/customer-referrals/confirm",
        headers={"Authorization": "Bearer fake-jwt-token"},
        json={"token": raw_token, "organization_id": str(org.id)},
    )
    assert r_conf.status_code == 409


# ---------------------------------------------------------------------------
# 4. Admin Triage, Attribution Approval, Rejection Privacy & Partner Dashboard
# ---------------------------------------------------------------------------


def test_admin_referral_review_approve_attribution_and_dashboard_metrics(monkeypatch):
    _, _, partner = _seed_partner(uid="partrev", email="hello@northstar.example", business_name="Northstar")
    cust_user, cust_org = _seed_customer_user_and_org(
        uid="custrev",
        email="jordan@brightleaf.example",
        org_name="BrightLeaf Bakery Org",
        plan="free",
        website_domains=["other-domain.example"],  # different domain -> flagged non-blocking review signal
    )
    client = TestClient(app)
    part_headers = {"Authorization": "Bearer dev-token-partrev-user"}

    # Initial partner dashboard shows zeros
    d0 = client.get("/api/v1/partner/dashboard", headers=part_headers)
    assert d0.status_code == 200
    assert d0.json()["referral_metrics"]["total"] == 0

    created, raw_token = _submit_referral_capturing_token(client, "partrev")
    ref_id = created["id"]

    # Dashboard shows awaiting_customer_confirmation == 1
    d1 = client.get("/api/v1/partner/dashboard", headers=part_headers)
    assert d1.json()["referral_metrics"]["awaiting_customer_confirmation"] == 1

    # Non-admin blocked from admin endpoints
    assert client.get("/api/v1/admin/partner-referrals", headers=part_headers).status_code == 403

    # Customer confirms
    _patch_firebase_identity(monkeypatch, uid="custrev", email="jordan@brightleaf.example", email_verified=True)
    with patch.object(
        partner_ref_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(enqueued=True, status="pending", delivery_id=uuid.uuid4()),
    ):
        rc = client.post(
            "/api/v1/customer-referrals/confirm",
            headers={"Authorization": "Bearer fake-jwt-token"},
            json={"token": raw_token, "organization_id": str(cust_org.id)},
        )
    assert rc.status_code == 200

    # Admin inspects list, stats, detail & eligibility checks
    admin_headers = _admin_headers()
    r_stats = client.get("/api/v1/admin/partner-referrals/stats", headers=admin_headers)
    assert r_stats.status_code == 200
    assert r_stats.json()["customer_confirmed"] == 1

    r_list = client.get(
        f"/api/v1/admin/partner-referrals?status=customer_confirmed&partner_id={partner.id}&search=BrightLeaf",
        headers=admin_headers,
    )
    assert r_list.status_code == 200
    assert r_list.json()["total"] == 1

    r_detail = client.get(f"/api/v1/admin/partner-referrals/{ref_id}", headers=admin_headers)
    assert r_detail.status_code == 200
    detail = r_detail.json()
    assert detail["eligibility_checks"]["all_hard_checks_passed"] is True
    assert (
        detail["eligibility_checks"]["domain_consistency_status"]
        == "different_domain_in_org_admin_review_required"
    )

    # Admin saves private notes
    r_notes = client.patch(
        f"/api/v1/admin/partner-referrals/{ref_id}/notes",
        headers=admin_headers,
        json={"admin_notes": "PRIVATE_SECRET_NOTE_DO_NOT_LEAK"},
    )
    assert r_notes.status_code == 200
    assert r_notes.json()["admin_notes"] == "PRIVATE_SECRET_NOTE_DO_NOT_LEAK"

    # Admin marks under_review, stale concurrency check fails on wrong expected_current_status
    r_ur = client.patch(
        f"/api/v1/admin/partner-referrals/{ref_id}/status",
        headers=admin_headers,
        json={"target_status": "under_review", "expected_current_status": "customer_confirmed"},
    )
    assert r_ur.status_code == 200
    assert r_ur.json()["new_status"] == "under_review"

    r_stale = client.patch(
        f"/api/v1/admin/partner-referrals/{ref_id}/status",
        headers=admin_headers,
        json={"target_status": "approved", "expected_current_status": "customer_confirmed"},
    )
    assert r_stale.status_code == 409

    # Admin approves attribution
    dispatched_templates: List[str] = []

    def _rec_dispatch(sync_db, **kwargs):
        dispatched_templates.append(str(kwargs.get("template_id")))
        return EmailDispatchResult(enqueued=True, status="pending", delivery_id=uuid.uuid4())

    with patch.object(
        partner_ref_module.EmailDispatchService,
        "dispatch_email",
        side_effect=_rec_dispatch,
    ):
        r_app = client.patch(
            f"/api/v1/admin/partner-referrals/{ref_id}/status",
            headers=admin_headers,
            json={"target_status": "approved", "expected_current_status": "under_review"},
        )
    assert r_app.status_code == 200, r_app.text
    assert r_app.json()["new_status"] == "approved"
    assert r_app.json()["referral"]["attribution"]["status"] == "active"
    assert set(dispatched_templates) == {
        "partner_referral_attribution_approved",
        "partner_referral_partner_status",
    }

    # Verify DB attribution & audit log
    with TestingSyncSessionLocal() as db:
        attr = db.execute(select(AgencyPartnerAttribution)).scalar_one()
        assert attr.organization_id == cust_org.id
        assert attr.partner_id == partner.id
        assert attr.status == "active"

        audits = db.execute(select(AuditLog.action)).scalars().all()
        assert "PARTNER_ATTRIBUTION_APPROVED" in audits

    # Partner detail shows Approved but NEVER leaks private admin notes; customer email stays masked
    p_det = client.get(f"/api/v1/partner/referrals/{ref_id}", headers=part_headers).json()
    assert p_det["status"] == "approved"
    assert "PRIVATE_SECRET_NOTE_DO_NOT_LEAK" not in str(p_det)
    assert "jordan@brightleaf.example" not in str(p_det)

    d2 = client.get("/api/v1/partner/dashboard", headers=part_headers).json()
    assert d2["referral_metrics"]["approved"] == 1


def test_admin_reject_privacy_and_late_paid_subscription_blocks_approval(monkeypatch):
    _seed_partner(uid="partrej", email="p@rejstudio.example")
    _, org1 = _seed_customer_user_and_org(uid="custrej1", email="c1@biz1.example", plan="free")
    _, org2 = _seed_customer_user_and_org(uid="custrej2", email="c2@biz2.example", plan="free")
    client = TestClient(app)

    _, tok1 = _submit_referral_capturing_token(
        client,
        "partrej",
        customer_email="c1@biz1.example",
        website_url="https://biz1.example",
    )
    ref1_list = client.get(
        "/api/v1/partner/referrals",
        headers={"Authorization": "Bearer dev-token-partrej-user"},
    ).json()["items"]
    ref1_id = ref1_list[0]["id"]

    _patch_firebase_identity(monkeypatch, uid="custrej1", email="c1@biz1.example", email_verified=True)
    with patch.object(
        partner_ref_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(enqueued=True, status="pending", delivery_id=uuid.uuid4()),
    ):
        client.post(
            "/api/v1/customer-referrals/confirm",
            headers={"Authorization": "Bearer fake-jwt-token"},
            json={"token": tok1, "organization_id": str(org1.id)},
        )

    admin_headers = _admin_headers()

    # Rejection without internal reason fails
    r_no_reason = client.patch(
        f"/api/v1/admin/partner-referrals/{ref1_id}/status",
        headers=admin_headers,
        json={"target_status": "rejected", "rejection_reason": "   "},
    )
    assert r_no_reason.status_code == 400

    # Reject with internal reason & safe external reason isolates private reason
    with patch.object(
        partner_ref_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(enqueued=True, status="pending", delivery_id=uuid.uuid4()),
    ):
        r_rej = client.patch(
            f"/api/v1/admin/partner-referrals/{ref1_id}/status",
            headers=admin_headers,
            json={
                "target_status": "rejected",
                "rejection_reason": "INTERNAL_FRAUD_SIGNAL_42",
                "customer_visible_rejection_reason": "Organization eligibility requirements were not met.",
            },
        )
    assert r_rej.status_code == 200
    p_det = client.get(
        f"/api/v1/partner/referrals/{ref1_id}",
        headers={"Authorization": "Bearer dev-token-partrej-user"},
    ).json()
    assert "INTERNAL_FRAUD_SIGNAL_42" not in str(p_det)
    assert p_det["customer_visible_rejection_reason"] == "Organization eligibility requirements were not met."

    # Scenario 2: Org receives a paid payment AFTER customer confirmation and BEFORE admin approval
    r2_created, tok2 = _submit_referral_capturing_token(
        client,
        "partrej",
        customer_email="c2@biz2.example",
        website_url="https://biz2.example",
    )
    ref2_id = r2_created["id"]
    _patch_firebase_identity(monkeypatch, uid="custrej2", email="c2@biz2.example", email_verified=True)
    with patch.object(
        partner_ref_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(enqueued=True, status="pending", delivery_id=uuid.uuid4()),
    ):
        client.post(
            "/api/v1/customer-referrals/confirm",
            headers={"Authorization": "Bearer fake-jwt-token"},
            json={"token": tok2, "organization_id": str(org2.id)},
        )

    # Simulate subscription payment arriving before admin approves
    with TestingSyncSessionLocal() as db:
        db.add(
            PaymentTransaction(
                id=uuid.uuid4(),
                organization_id=org2.id,
                provider="dodo",
                provider_payment_id="pay_race_99",
                amount=4900,
                currency="USD",
                status="succeeded",
                plan="pro",
            )
        )
        db.commit()

    r_late_blk = client.patch(
        f"/api/v1/admin/partner-referrals/{ref2_id}/status",
        headers=admin_headers,
        json={"target_status": "approved"},
    )
    assert r_late_blk.status_code == 409


# ---------------------------------------------------------------------------
# 5. Email Worker Delivery Guard & Token Scrubbing
# ---------------------------------------------------------------------------


def test_email_worker_referral_delivery_guard_and_token_scrubbing():
    _seed_partner(uid="partem", email="p@emstudio.example")
    client = TestClient(app)

    # Capture queued delivery via real DB without Celery broker
    created, raw_tok = _submit_referral_capturing_token(client, "partem")
    with TestingSyncSessionLocal() as db:
        conf = db.execute(select(AgencyPartnerReferralConfirmation)).scalar_one()
        ref = db.execute(select(AgencyPartnerReferral)).scalar_one()

        delivery_id = uuid.uuid4()
        sealed = partner_ref_module.seal_referral_confirmation_token(raw_tok)
        delivery = EmailDelivery(
            id=delivery_id,
            idempotency_key=f"test-ref-guard-{delivery_id}",
            recipient_email="jordan@brightleaf.example",
            recipient_hash="abc123",
            category="support",
            template_id="partner_referral_customer_confirmation",
            status="pending",
            attempt_count=0,
            metadata_json={
                "dispatch_payload": {
                    "template_context": {
                        "partner_business_name": "Agency One Digital",
                        "customer_business_name": "BrightLeaf Bakery",
                        "submitted_website_domain": "www.brightleaf.example",
                        "referral_reference": ref.referral_reference,
                        "expires_at": "2026-12-20 12:00 UTC",
                        "confirmation_id": str(conf.id),
                        "sealed_referral_token": sealed,
                    }
                },
            },
        )
        db.add(delivery)
        db.commit()

        # First test valid active send via FakeEmailProvider
        fake_provider = FakeEmailProvider()
        with patch.object(
            email_tasks_module.default_email_service, "_provider", fake_provider
        ):
            res = email_tasks_module._execute_claimed_delivery(
                delivery_id=delivery_id,
                task_retries=0,
                max_retries=2,
                worker_id="test-worker-1",
                session_factory=TestingSyncSessionLocal,
            )
        assert res["status"] == "sent"
        assert len(fake_provider.sent_messages) == 1
        assert f"/partner/confirm-referral#token={raw_tok}" in fake_provider.sent_messages[0].text_body

        # Token must be scrubbed from stored metadata
        db.expire_all()
        updated_del = db.execute(select(EmailDelivery).where(EmailDelivery.id == delivery_id)).scalar_one()
        tcc = (updated_del.metadata_json or {}).get("dispatch_payload", {}).get("template_context", {})
        assert "sealed_referral_token" not in tcc
        assert "confirm_url" not in tcc

        # Second: if referral is withdrawn before worker executes, worker cancels delivery cleanly
        ref.status = "withdrawn"
        conf.status = "revoked"
        deliv_2_id = uuid.uuid4()
        db.add(
            EmailDelivery(
                id=deliv_2_id,
                idempotency_key=f"test-ref-guard-{deliv_2_id}",
                recipient_email="jordan@brightleaf.example",
                recipient_hash="abc123",
                category="support",
                template_id="partner_referral_customer_confirmation",
                status="pending",
                attempt_count=0,
                metadata_json={
                    "dispatch_payload": {
                        "template_context": {
                            "confirmation_id": str(conf.id),
                            "sealed_referral_token": sealed,
                        }
                    },
                },
            )
        )
        db.commit()

        fake_provider_2 = FakeEmailProvider()
        with patch.object(
            email_tasks_module.default_email_service, "_provider", fake_provider_2
        ):
            res_2 = email_tasks_module._execute_claimed_delivery(
                delivery_id=deliv_2_id,
                task_retries=0,
                max_retries=2,
                worker_id="test-worker-2",
                session_factory=TestingSyncSessionLocal,
            )
        assert res_2["status"] == "cancelled_inactive_partner_referral"
        assert len(fake_provider_2.sent_messages) == 0
