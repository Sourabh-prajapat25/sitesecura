"""
Isolated PostgreSQL seed/simulation/cleanup helper for Phase 1H repeatable Playwright E2E scenarios (A-H).
Uses strictly simulated PaymentTransactions, mocked/test credentials, and dev/local tokens.
"""
from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timedelta, timezone

import redis
from sqlalchemy import select, text
from sqlalchemy.orm import Session

sys.path.insert(0, "D:/Sitesecura/scanly/apps/api")
from app.core.config import settings
from app.db.session import sync_engine
from app.models.billing import PaymentTransaction, Subscription
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerAttribution,
    AgencyPartnerCommissionLedger,
    AgencyPartnerInvitation,
    AgencyPartnerReferral,
    AgencyPartnerReferralConfirmation,
)
from app.models.user import Organization, OrganizationMember, User
from app.services.partner_account_service import generate_partner_invitation_token_pair, seal_partner_invitation_token
from app.services.partner_commission_service import (
    process_dispute_for_commission,
    process_payment_transaction_for_commission,
    process_refund_for_commission,
)
from app.services.partner_referral_service import generate_referral_token_pair, seal_referral_confirmation_token


def seed(ts: str) -> None:
    admin_uid = f"p1he2eadm{ts}"
    admin_email = f"{admin_uid}@example.com"
    partner_a_uid = f"p1he2eparta{ts}"
    partner_a_email = f"{partner_a_uid}@example.com"
    partner_b_uid = f"p1he2epartb{ts}"
    partner_b_email = f"{partner_b_uid}@example.com"
    cust_inr_uid = f"p1he2ecustinr{ts}"
    cust_inr_email = f"{cust_inr_uid}@example.com"
    cust_usd_uid = f"p1he2ecustusd{ts}"
    cust_usd_email = f"{cust_usd_uid}@example.com"

    now = datetime.now(timezone.utc)
    last_month_mid = (now.replace(day=1) - timedelta(days=1)).replace(day=15, hour=12, minute=0, second=0, microsecond=0)
    period_start = last_month_mid.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    period_end = ((period_start + timedelta(days=32)).replace(day=1)) - timedelta(seconds=1)

    with Session(sync_engine) as db:
        adm = User(id=uuid.uuid4(), firebase_uid=admin_uid, email=admin_email, name="Phase 1H Admin", role="admin", is_active=True)
        # Partner A Firebase user (created clean with verified email so /accept-invitation signs right in)
        pa_user = User(id=uuid.uuid4(), firebase_uid=partner_a_uid, email=partner_a_email, name="Partner Alpha", role="user", is_active=True)
        pb_user = User(id=uuid.uuid4(), firebase_uid=partner_b_uid, email=partner_b_email, name="Partner Beta", role="user", is_active=True)
        cu_inr = User(id=uuid.uuid4(), firebase_uid=cust_inr_uid, email=cust_inr_email, name="Client INR Owner", role="user", is_active=True)
        cu_usd = User(id=uuid.uuid4(), firebase_uid=cust_usd_uid, email=cust_usd_email, name="Client USD Owner", role="user", is_active=True)
        db.add_all([adm, pa_user, pb_user, cu_inr, cu_usd])
        db.flush()

        adm_org = Organization(id=uuid.uuid4(), name=f"P1H Adm Org {ts[-4:]}", type="personal", owner_id=adm.id)
        pa_org = Organization(id=uuid.uuid4(), name=f"P1H PartA Org {ts[-4:]}", type="personal", owner_id=pa_user.id)
        pb_org = Organization(id=uuid.uuid4(), name=f"P1H PartB Org {ts[-4:]}", type="personal", owner_id=pb_user.id)
        inr_org = Organization(id=uuid.uuid4(), name=f"BrightLeaf INR {ts[-4:]}", type="team", owner_id=cu_inr.id)
        usd_org = Organization(id=uuid.uuid4(), name=f"CloudPeak USD {ts[-4:]}", type="team", owner_id=cu_usd.id)
        db.add_all([adm_org, pa_org, pb_org, inr_org, usd_org])
        db.flush()

        for u, o in [(adm, adm_org), (pa_user, pa_org), (pb_user, pb_org), (cu_inr, inr_org), (cu_usd, usd_org)]:
            u.organization_id = o.id
            db.add(OrganizationMember(id=uuid.uuid4(), organization_id=o.id, user_id=u.id, role="owner"))

        db.add_all([
            Subscription(id=uuid.uuid4(), organization_id=adm_org.id, plan="free", status="active"),
            Subscription(id=uuid.uuid4(), organization_id=pa_org.id, plan="free", status="active"),
            Subscription(id=uuid.uuid4(), organization_id=pb_org.id, plan="free", status="active"),
            Subscription(id=uuid.uuid4(), organization_id=inr_org.id, plan="free", status="active"),
            Subscription(id=uuid.uuid4(), organization_id=usd_org.id, provider="dodo", provider_subscription_id=f"sub_usd_{ts}", plan="pro", status="active", currency="usd", billing_interval="month", amount_cents=4900),
        ])

        # Partner B + verified USD client for Scenario D (cross-partner IDOR check) & Scenario H (USD separation)
        app_b = AgencyPartnerApplication(
            id=uuid.uuid4(),
            application_reference=f"SP-2026-B{ts[-6:]}",
            full_name="Partner Beta",
            business_email=partner_b_email,
            phone_country_code="+1",
            phone_number="4155550111",
            country="United States",
            business_name=f"BetaSec Studio {ts[-5:]}",
            business_type="Web Development Agency",
            city="Austin",
            region="Texas",
            client_website_count="1-5",
            client_categories=["SaaS"],
            partnership_interests=["Earn commission"],
            business_description="Beta E2E studio.",
            submission_fingerprint=uuid.uuid4().hex,
            status="approved",
            reviewed_at=now,
        )
        db.add(app_b)
        db.flush()
        partner_b = AgencyPartner(
            id=uuid.uuid4(),
            partner_reference=f"PRT-2026-B{ts[-6:]}",
            application_id=app_b.id,
            user_id=pb_user.id,
            status="active",
            activated_at=now - timedelta(days=30),
        )
        db.add(partner_b)
        db.flush()

        ref_usd = AgencyPartnerReferral(
            id=uuid.uuid4(),
            referral_reference=f"REF-2026-U{ts[-6:]}",
            partner_id=partner_b.id,
            customer_business_name=usd_org.name,
            customer_contact_name="Client USD Owner",
            customer_email_normalized=cust_usd_email,
            submitted_website_url="https://cloudpeak.example",
            normalized_website_domain="cloudpeak.example",
            relationship_description="Security retainers",
            partner_consent_confirmed=True,
            status="approved",
            selected_organization_id=usd_org.id,
            customer_user_id=cu_usd.id,
            expires_at=now + timedelta(days=14),
            customer_confirmed_at=last_month_mid - timedelta(days=2),
        )
        db.add(ref_usd)
        db.flush()
        db.add(
            AgencyPartnerAttribution(
                id=uuid.uuid4(),
                partner_id=partner_b.id,
                referral_id=ref_usd.id,
                organization_id=usd_org.id,
                customer_user_id=cu_usd.id,
                status="active",
                attributed_at=last_month_mid - timedelta(days=1),
            )
        )
        tx_usd = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=usd_org.id,
            provider="dodo",
            provider_payment_id=f"dodo_1h_usd_{ts}",
            provider_subscription_id=f"sub_usd_{ts}",
            amount=4900,
            gross_amount_minor=4900,
            tax_amount_minor=0,
            discount_amount_minor=0,
            net_amount_minor=4900,
            currency="usd",
            status="succeeded",
            plan="pro",
            billing_interval="month",
            payment_succeeded_at=last_month_mid,
        )
        db.add(tx_usd)
        db.flush()
        c_usd = process_payment_transaction_for_commission(db, payment_tx_id=tx_usd.id).entry
        c_usd.created_at = last_month_mid
        db.commit()

        print(
            json.dumps(
                {
                    "adminUid": admin_uid,
                    "adminEmail": admin_email,
                    "partnerAUid": partner_a_uid,
                    "partnerAEmail": partner_a_email,
                    "partnerBUid": partner_b_uid,
                    "partnerBEmail": partner_b_email,
                    "partnerBUsdCommissionId": str(c_usd.id),
                    "custInrUid": cust_inr_uid,
                    "custInrEmail": cust_inr_email,
                    "inrOrgId": str(inr_org.id),
                    "inrOrgName": inr_org.name,
                    "periodStartDate": period_start.strftime("%Y-%m-%d"),
                    "periodEndDate": period_end.strftime("%Y-%m-%d"),
                }
            )
        )


def rotate_invite_token(ts: str, app_ref: str) -> None:
    with Session(sync_engine) as db:
        app_row = db.execute(select(AgencyPartnerApplication).where(AgencyPartnerApplication.application_reference == app_ref)).scalar_one()
        inv = db.execute(
            select(AgencyPartnerInvitation)
            .where(AgencyPartnerInvitation.application_id == app_row.id, AgencyPartnerInvitation.status == "pending")
            .order_by(AgencyPartnerInvitation.created_at.desc())
        ).scalars().first()
        raw, hashed = generate_partner_invitation_token_pair()
        inv.token_hash = hashed
        db.commit()
        print(json.dumps({"sealedToken": seal_partner_invitation_token(raw), "rawToken": raw}))


def rotate_ref_token(ts: str, ref_ref: str) -> None:
    with Session(sync_engine) as db:
        ref = db.execute(select(AgencyPartnerReferral).where(AgencyPartnerReferral.referral_reference == ref_ref)).scalar_one()
        conf = db.execute(
            select(AgencyPartnerReferralConfirmation)
            .where(AgencyPartnerReferralConfirmation.referral_id == ref.id, AgencyPartnerReferralConfirmation.status == "pending")
            .order_by(AgencyPartnerReferralConfirmation.created_at.desc())
        ).scalars().first()
        raw, hashed = generate_referral_token_pair()
        conf.token_hash = hashed
        db.commit()
        print(json.dumps({"sealedToken": seal_referral_confirmation_token(raw), "rawToken": raw}))


def sim_payments(ts: str, inr_org_id: str) -> None:
    now = datetime.now(timezone.utc)
    last_month_mid = (now.replace(day=1) - timedelta(days=1)).replace(day=15, hour=12, minute=0, second=0, microsecond=0)
    oid = uuid.UUID(inr_org_id)

    with Session(sync_engine) as db:
        # Move attribution back slightly so simulated last_month_mid payments qualify non-retroactively
        attr = db.execute(select(AgencyPartnerAttribution).where(AgencyPartnerAttribution.organization_id == oid)).scalar_one()
        attr.attributed_at = last_month_mid - timedelta(days=2)
        sub = db.execute(select(Subscription).where(Subscription.organization_id == oid)).scalar_one()
        sub.provider = "razorpay"
        sub.provider_subscription_id = f"sub_inr_1h_{ts}"
        sub.plan = "pro"
        sub.currency = "inr"
        sub.billing_interval = "month"
        sub.amount_cents = 399900
        db.flush()

        # Scenario A: 1st INR payment -> 50% (199950)
        tx1 = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=oid,
            provider="razorpay",
            provider_payment_id=f"rzp_1h_1_{ts}",
            provider_subscription_id=sub.provider_subscription_id,
            amount=399900,
            gross_amount_minor=399900,
            tax_amount_minor=0,
            discount_amount_minor=0,
            net_amount_minor=399900,
            currency="inr",
            status="succeeded",
            plan="pro",
            billing_interval="month",
            payment_succeeded_at=last_month_mid,
        )
        # Scenario B: 2nd recurring INR payment -> 20% (79980) & 3rd recurring -> stays 'pending' for Scenario E
        tx2 = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=oid,
            provider="razorpay",
            provider_payment_id=f"rzp_1h_2_{ts}",
            provider_subscription_id=sub.provider_subscription_id,
            amount=399900,
            gross_amount_minor=399900,
            tax_amount_minor=0,
            discount_amount_minor=0,
            net_amount_minor=399900,
            currency="inr",
            status="succeeded",
            plan="pro",
            billing_interval="month",
            payment_succeeded_at=last_month_mid + timedelta(days=1),
        )
        tx3 = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=oid,
            provider="razorpay",
            provider_payment_id=f"rzp_1h_3_{ts}",
            provider_subscription_id=sub.provider_subscription_id,
            amount=399900,
            gross_amount_minor=399900,
            tax_amount_minor=0,
            discount_amount_minor=0,
            net_amount_minor=399900,
            currency="inr",
            status="succeeded",
            plan="pro",
            billing_interval="month",
            payment_succeeded_at=last_month_mid + timedelta(days=2),
        )
        db.add_all([tx1, tx2, tx3])
        db.flush()

        r1 = process_payment_transaction_for_commission(db, payment_tx_id=tx1.id)
        r1_dup = process_payment_transaction_for_commission(db, payment_tx_id=tx1.id)
        r2 = process_payment_transaction_for_commission(db, payment_tx_id=tx2.id)
        r3 = process_payment_transaction_for_commission(db, payment_tx_id=tx3.id)
        assert r1.created and r1.entry.entry_type == "first_payment" and r1.entry.commission_amount_minor == 199950
        assert not r1_dup.created
        assert r2.created and r2.entry.entry_type == "recurring_payment" and r2.entry.commission_amount_minor == 79980
        assert r3.created and r3.entry.entry_type == "recurring_payment" and r3.entry.status == "pending"

        # Scenario C: Partial refund (99900 of 399900 on tx2) + replay + dispute open/won check
        rev_partial = process_refund_for_commission(db, payment_tx_id=tx2.id, refund_id=f"rf_part_{ts}", incremental_refund_minor=99900)
        rev_dup = process_refund_for_commission(db, payment_tx_id=tx2.id, refund_id=f"rf_part_{ts}", incremental_refund_minor=99900)
        assert rev_partial.created and not rev_dup.created
        disp_open = process_dispute_for_commission(db, payment_tx_id=tx1.id, dispute_id=f"dp_1h_{ts}", dispute_status="open")
        assert disp_open.entry.status == "held"
        disp_won = process_dispute_for_commission(db, payment_tx_id=tx1.id, dispute_id=f"dp_1h_{ts}", dispute_status="won")
        assert disp_won.entry.status == "pending"

        # Scenario E prep: promote r1.entry to 'eligible' while r3.entry remains 'pending' (unresolved hold policy)
        r1.entry.status = "eligible"
        r1.entry.created_at = last_month_mid
        r2.entry.created_at = last_month_mid + timedelta(days=1)
        r3.entry.created_at = last_month_mid + timedelta(days=2)
        db.commit()

        print(
            json.dumps(
                {
                    "tx1Id": str(tx1.id),
                    "tx2Id": str(tx2.id),
                    "firstCommId": str(r1.entry.id),
                    "firstCommRef": r1.entry.entry_reference,
                    "recurringCommId": str(r2.entry.id),
                    "recurringCommRef": r2.entry.entry_reference,
                }
            )
        )


def sim_post_payout_refund(ts: str, tx1_id: str) -> None:
    with Session(sync_engine) as db:
        res = process_refund_for_commission(
            db,
            payment_tx_id=uuid.UUID(tx1_id),
            refund_id=f"rf_post_payout_{ts}",
            incremental_refund_minor=399900,
        )
        assert res.created and res.entry.requires_admin_review
        db.commit()
        print(json.dumps({"postPayoutRevRef": res.entry.entry_reference}))


def cleanup(ts: str) -> None:
    pats = [f"p1he2eadm{ts}%", f"p1he2eparta{ts}%", f"p1he2epartb{ts}%", f"p1he2ecustinr{ts}%", f"p1he2ecustusd{ts}%"]
    with sync_engine.begin() as conn:
        users = conn.execute(
            text(
                "SELECT id FROM users WHERE firebase_uid LIKE :p0 OR firebase_uid LIKE :p1 OR firebase_uid LIKE :p2 OR firebase_uid LIKE :p3 OR firebase_uid LIKE :p4"
            ),
            {f"p{i}": pats[i] for i in range(5)},
        ).fetchall()
        uids = [r[0] for r in users]
        orgs = conn.execute(text("SELECT id FROM organizations WHERE owner_id = ANY(:u)"), {"u": uids}).fetchall() if uids else []
        oids = [r[0] for r in orgs]
        apps = conn.execute(
            text("SELECT id FROM agency_partner_applications WHERE business_email LIKE :p1 OR business_email LIKE :p2"),
            {"p1": pats[1], "p2": pats[2]},
        ).fetchall()
        aids = [r[0] for r in apps]
        partners = conn.execute(text("SELECT id FROM agency_partners WHERE application_id = ANY(:a)"), {"a": aids}).fetchall() if aids else []
        pids = [r[0] for r in partners]

        if pids:
            payouts = conn.execute(text("SELECT id, batch_id FROM agency_partner_payouts WHERE partner_id = ANY(:p)"), {"p": pids}).fetchall()
            pay_ids = [r[0] for r in payouts]
            b_ids = list({r[1] for r in payouts if r[1]})
            if pay_ids:
                conn.execute(text("DELETE FROM audit_logs WHERE entity_id = ANY(:ids)"), {"ids": [str(x) for x in pay_ids]})
                conn.execute(text("DELETE FROM agency_partner_payout_items WHERE payout_id = ANY(:ids)"), {"ids": pay_ids})
                conn.execute(text("DELETE FROM agency_partner_payouts WHERE id = ANY(:ids)"), {"ids": pay_ids})
            if b_ids:
                conn.execute(text("DELETE FROM agency_partner_payout_batches WHERE id = ANY(:ids)"), {"ids": b_ids})
            profs = conn.execute(text("SELECT id FROM agency_partner_payout_profiles WHERE partner_id = ANY(:p)"), {"p": pids}).fetchall()
            if profs:
                conn.execute(text("DELETE FROM audit_logs WHERE entity_id = ANY(:ids)"), {"ids": [str(r[0]) for r in profs]})
            conn.execute(text("DELETE FROM agency_partner_payout_profiles WHERE partner_id = ANY(:p)"), {"p": pids})
            comms = conn.execute(text("SELECT id FROM agency_partner_commission_ledger WHERE partner_id = ANY(:p)"), {"p": pids}).fetchall()
            if comms:
                conn.execute(text("DELETE FROM audit_logs WHERE entity_id = ANY(:ids)"), {"ids": [str(r[0]) for r in comms]})
            conn.execute(text("DELETE FROM agency_partner_commission_ledger WHERE partner_id = ANY(:p)"), {"p": pids})
            refs = conn.execute(text("SELECT id, referral_reference FROM agency_partner_referrals WHERE partner_id = ANY(:p)"), {"p": pids}).fetchall()
            if refs:
                conn.execute(text("DELETE FROM audit_logs WHERE entity_id = ANY(:ids)"), {"ids": [r[1] for r in refs]})
                conn.execute(text("DELETE FROM agency_partner_referral_confirmations WHERE referral_id = ANY(:r)"), {"r": [r[0] for r in refs]})
            conn.execute(text("DELETE FROM agency_partner_attributions WHERE partner_id = ANY(:p)"), {"p": pids})
            conn.execute(text("DELETE FROM agency_partner_referrals WHERE partner_id = ANY(:p)"), {"p": pids})
            conn.execute(text("DELETE FROM agency_partners WHERE id = ANY(:p)"), {"p": pids})
        if aids:
            conn.execute(text("DELETE FROM agency_partner_invitations WHERE application_id = ANY(:a)"), {"a": aids})
            app_refs = conn.execute(text("SELECT application_reference FROM agency_partner_applications WHERE id = ANY(:a)"), {"a": aids}).fetchall()
            if app_refs:
                conn.execute(text("DELETE FROM audit_logs WHERE entity_id = ANY(:r)"), {"r": [r[0] for r in app_refs]})
            conn.execute(text("DELETE FROM agency_partner_applications WHERE id = ANY(:a)"), {"a": aids})
        if oids:
            conn.execute(text("DELETE FROM payment_transactions WHERE organization_id = ANY(:o)"), {"o": oids})
            conn.execute(text("DELETE FROM subscriptions WHERE organization_id = ANY(:o)"), {"o": oids})
            conn.execute(text("DELETE FROM organization_members WHERE organization_id = ANY(:o)"), {"o": oids})
            conn.execute(text("UPDATE users SET organization_id = NULL WHERE organization_id = ANY(:o)"), {"o": oids})
            conn.execute(text("DELETE FROM audit_logs WHERE organization_id = ANY(:o)"), {"o": oids})
            conn.execute(text("DELETE FROM organizations WHERE id = ANY(:o)"), {"o": oids})
        if uids:
            conn.execute(text("DELETE FROM audit_logs WHERE user_id = ANY(:u)"), {"u": uids})
            conn.execute(
                text("DELETE FROM email_deliveries WHERE recipient_email LIKE :p0 OR recipient_email LIKE :p1 OR recipient_email LIKE :p2 OR recipient_email LIKE :p3 OR recipient_email LIKE :p4"),
                {f"p{i}": pats[i] for i in range(5)},
            )
            conn.execute(text("DELETE FROM users WHERE id = ANY(:u)"), {"u": uids})

    try:
        r = redis.from_url(settings.REDIS_URL, decode_responses=True)
        for pat in ("ratelimit:partner_applications:*", "ratelimit:admin_payout_reconcile:*"):
            ks = r.keys(pat)
            if ks:
                r.delete(*ks)
    except Exception:
        pass
    print("PG_1H_CLEANUP_OK=True")


if __name__ == "__main__":
    cmd = sys.argv[1]
    ts = sys.argv[2]
    if cmd == "seed":
        seed(ts)
    elif cmd == "rotate_invite_token":
        rotate_invite_token(ts, sys.argv[3])
    elif cmd == "rotate_ref_token":
        rotate_ref_token(ts, sys.argv[3])
    elif cmd == "sim_payments":
        sim_payments(ts, sys.argv[3])
    elif cmd == "sim_post_payout_refund":
        sim_post_payout_refund(ts, sys.argv[3])
    elif cmd == "cleanup":
        cleanup(ts)
