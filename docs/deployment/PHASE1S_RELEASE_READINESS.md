# SiteSecura — Phase 1S Release Readiness Assessment

**Final Phase 1S Classification (Part 17):** **`B. PARTIALLY COMPLETE — FOUNDER DECISIONS PENDING`**  
*(Equivalently, CA & Legal Counsel review (`Gate C`) on `D1`–`D4` and Security/Founder sign-off on `D5`–`D9` remain strictly **Pending**; Gate A audits, decision packages, Terms draft, SOP, and non-policy security hygiene are complete.)*

---

## 1. Phase 1S Verification Summary (Observed Directly After Final Edits)

- **Non-PG Backend Regression & Gate A Audit Suites (`task-7313`):** **`13/13` non-PG suites passed (`131` total passing tests):**
  - `test_phase1s_security_and_policy_audit.py`: `3 passed`
  - `test_phase1i_staging_config.py`: `14 passed`
  - `test_partner_applications.py`: `27 passed`
  - `test_partner_admin_management.py`: `10 passed`
  - `test_partner_referrals.py`: `11 passed`
  - `test_partner_commissions.py`: `9 passed`
  - `test_partner_payouts.py`: `10 passed`
  - `test_partner_phase1h_hardening.py -k "not real_postgresql"`: `2 passed, 1 deselected`
  - `test_phase1m_partner_onboarding_admin.py`: `6 passed`
  - `test_phase1n_partner_delivery_and_onboarding.py`: `3 passed`
  - `test_dodo_provider.py`: `13 passed`
  - `test_dodo_webhook_lifecycle.py`: `8 passed`
  - `test_razorpay_billing.py`: `13 passed`
  - Plus `1` pure test passed in `test_partner_account_activation.py` and `1` in `test_phase1o_referral_email_branding_and_form.py`.
- **Docker/PostgreSQL-Dependent Local Suites (`127.0.0.1:5432` Offline After Host Restart):**
  - `com.docker.service` was `Stopped` after host reboot (`port 5432` closed). As a result, `with TestClient(app)` ASGI lifespan calls (`apps/api/main.py:62`) failed with `ConnectionRefusedError` in `test_partner_account_activation.py` (`10 failed, 1 passed`), `test_phase1o_referral_email_branding_and_form.py` (`3 failed, 1 passed`), and `test_phase1p_complete_e2e_and_audit_fixes.py` (`3 failed`), and PostgreSQL 16 concurrency suites (`test_phase1q_postgresql_concurrency.py`, `test_phase1r_hold_and_payout_policy.py`) were not re-run in Phase 1S. *(All 5 had passed in full before the Phase 1S Gate A edits.)*
- **Frontend (`apps/web`):** No `.ts`/`.tsx` edits were made during Phase 1S (`npx tsc --noEmit`, `npm run lint`, and `npm run build` `130/130` passed cleanly after Phase 1R edits).
- **Schema:** Alembic remains cleanly at `028_nullable_referral_relationship_description (head)` (no unapproved schema migrations introduced).

---

## 2. Outstanding Approvals & Blockers Before Staging/Production Launch

1. **Gate B — Founder Decisions Required (`PHASE1S_FOUNDER_DECISION_REGISTER.md`):**
   - `D5`: Multi-organization attribution rule (Per-Org vs Per-User vs Hybrid Option C).
   - `D6`: Suspended partner commission accrual & reactivation hold-review release behavior.
   - `D7`: Deactivated partner voluntary exit vs termination-for-cause cutoff & settlement rules.
   - `D8`: Post-payout refund & chargeback deficit offset vs manual recovery / hybrid SOP.
   - `D9`: Manual payout coordinate reveal (step-up audited reveal w/ finance RBAC + `auth_time` vs RazorpayX/Wise automated payout rails) + monthly cutoff/SLA calendar.
   - Final production sign-off of Phase 1R defaults (`14` days, `₹1,000` INR, `$25` USD) and pricing UI cleanup (`Stripe` copy, promo code `SITESECURA20`, refund policy alignment).
2. **Gate C — Qualified CA & Legal Approvals Required:**
   - `D1`: India GST registration/pricing model (inclusive vs exclusive `tax_amount_minor` in `billing_service.py`) + invoice/credit-note fields + Razorpay discount math fix (`razorpay_provider.py:323`).
   - `D2`: India TDS section applicability (`194H`/`194O`/exempt), rate, PAN mandate, and Form 16A workflow.
   - `D3`: International partner tax forms (India-entity `TRC`/`No-PE` vs US `W-8BEN`/`W-9`) & isolated private encrypted vault (if documents required).
   - `D4`: Contracting entity name/jurisdiction unification (`legal-config.ts`), Partner Terms v1.0 legal sign-off (`PHASE1S_PARTNER_TERMS_REVIEW_DRAFT.md`), `noindex` removal timing, and Alembic `029` versioned terms acceptance migration.
3. **Gate D & Phase 1T — Approved Engineering + Isolated Staging Validation:**
   - Implement approved `D1`–`D9` items, run clean PostgreSQL `16` full regressions, provision isolated remote staging (`ENABLE_STRIPE=false`, live Dodo `test_mode` webhook, live Razorpay sandbox webhook, live Resend test domain + webhooks, active Celery worker + Beat executing `promote_due_held_partner_commissions_task`).
