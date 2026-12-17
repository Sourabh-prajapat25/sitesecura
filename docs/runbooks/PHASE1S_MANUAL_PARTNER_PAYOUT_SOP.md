# SiteSecura — Phase 1S Manual Partner Payout Operational Runbook (SOP) & Coordinate Reveal Design (D9)

**Operational Status:** **DRAFT RUNBOOK — REQUIRES BUSINESS & SECURITY APPROVAL (`D9`)**  
**Important Security Notice:** Masked destination previews exist today, **and no unmasked bank/UPI coordinate reveal endpoint exists yet**. Do **not** query encrypted DB columns manually via ad-hoc SQL or bypass audit logging. Do **not** store plain coordinates in logs, tickets, spreadsheets, or browser storage.

---

## 1. End-to-End Monthly Settlement SOP (`Pending [BUSINESS APPROVAL]` Cutoff & SLA Dates)

1. **Monthly Settlement Preparation (`[BUSINESS APPROVAL REQUIRED: e.g., 1st Business Day UTC]`):**
   - Confirm Celery Beat `partner-commission-hold-promoter` (`*/15m` UTC) completed all hold expirations cleanly (`14`-day UTC hold elapsed).
   - Inspect flagged commissions (`requires_admin_review == True`), open payment disputes, and any `suspended`/`deactivated` partner accounts in `/admin/agency-partners`.
2. **Commission Eligibility Verification:**
   - Run `GET /api/v1/admin/partner-commissions` filtering `status="eligible"` & `requires_admin_review=false` per billing currency (`INR` and `USD` separately).
3. **Threshold & Payout Profile Verification:**
   - Verify minimum currency thresholds are active cleanly in `/admin/agency-partners/settings`: **INR = `₹1,000.00` (`100000` paise)**, **USD = `$25.00` (`2500` cents)**.
   - Confirm every target partner has an active, verified default payout profile (`AgencyPartnerPayoutProfile.verification_status == "verified"`) matching the settlement currency (`bank_transfer` or `upi`) in `/admin/partner-payout-profiles`.
4. **Strict Currency Separation Verification:**
   - Prepare **separate batches** for `INR` and `USD`. Never convert or combine INR and USD amounts.
5. **Dry-Run Settlement Preview (`/admin/partner-payouts` -> `Preview`):**
   - Confirm `policy_ready == True`, inspect `included_partners` & `excluded_items` (checking `future_hold_until`, `below_minimum_threshold`, `unverified_payout_profile`, `post_payout_reversal_requires_review`), and archive preview totals for finance sign-off before batch creation.
6. **Batch Creation & Admin Approval:**
   - Create batch (`POST /api/v1/admin/partner-payouts/batches`) in `pending_review` or `draft` (`total_payout_amount_minor` must match verified preview exactly).
   - Finance Approver reviews individual payouts (`GET /api/v1/admin/partner-payouts/{id}`), verifies no open dispute/refund occurred mid-cycle (`_assert_payout_items_clean_for_settlement`), and runs explicit approval (`approve` + `confirm_approval=True`).
7. **Beneficiary Identity & Coordinate Verification (Pending D9 Implementation):**
   - Verify `account_holder_name` matches approved business / authorized owner KYC record (`[CA/LEGAL REVIEW]` + Tax ID/PAN/TRC verified once D2/D3 live).
   - **Blocker Today:** Full unmasked account/routing/IBAN/UPI coordinates are encrypted (`Fernet`) and hidden from `/admin/partner-payout-profiles` & `/admin/partner-payouts/{id}`. Requires approved **D9 Secure Coordinate Reveal** OR automated payout rail integration (`RazorpayX` / `Wise API`) prior to external bank remittance!
8. **Transition to Processing & Execute External Transfer (`[BUSINESS APPROVAL REQUIRED: Target Remittance SLA]`):**
   - Transition approved payout to `"processing"` (`POST /api/v1/admin/partner-payouts/{id}/processing`) BEFORE initiating external NEFT/IMPS/UPI/ACH/WIRE payment (prevents duplicate manual initiation).
   - Execute exact `net_payout_amount_minor` via SiteSecura corporate bank / payment rail in the exact payout currency (`INR` from Indian bank / UPI, `USD` via authorized wire/Wise/bank rail).
9. **Record External Transfer Reference & Confirm `mark-paid`:**
   - Only **after** the bank confirms successful external execution, record `mark-paid` (`external_payment_reference` UTR/Wire Ref, `paid_at`, `external_payment_method`, `confirmed_paid_amount_minor` equal to `net_payout_amount_minor`, exact matching `currency`). This locks payout immutability and updates linked ledger entries to `settled`.
10. **Monthly Post-Settlement Reconciliation:**
    - Run `POST /api/v1/admin/partner-payouts/reconcile` (`dry_run=True` first, then `dry_run=False` if needed, using `scan_all=True` for full historical verification) confirming `discrepancies_found == 0`, `payout_total_mismatch == 0`, and missing-ref count `== 0`.
11. **Failed Transfer Handling:**
    - If bank/wire returns failed/bounced, call `mark-failed` with failure reason; partner profile may be toggled to `needs_update` so partner updates details; retry via `processing` or `reject` payout (`is_released=True`) to return commissions cleanly to `eligible`.
12. **Rejected Payout Handling:**
    - Rejecting (`reject`) sets payout terminal status `rejected` and releases `AgencyPartnerPayoutItem` claims (`is_released=True`) so eligible commissions return cleanly for future correction/re-batching.
13. **Post-Payout Refund / Chargeback Discrepancies:**
    - Monitor `post_payout_discrepancy_count` in Admin Payout stats after every reconciliation sweep; escalate per approved **D8** recovery policy.
14. **Audit & Retention (`[CA APPROVAL REQUIRED: e.g., 8 Years]`):**
    - Retain immutable `AgencyPartnerPayoutBatch`, `AgencyPartnerPayout`, `AuditLog`, bank UTR confirmations, and tax certificates cleanly per statutory retention rules.

---

## 2. Security Evaluation: Proposed Coordinate Reveal Endpoint (`D9`)

Evaluating: `POST /api/v1/admin/partner-payout-profiles/{id}/reveal`

### Current Capability Gaps Identified in Codebase Audit
1. **No Finance Sub-Roles or Dual-Control:** Only one `User.role == "admin"` exists (`permissions.py:18-23`, `authorization.py:34-35`); any admin can currently approve, process, and mark paid (`admin.py:1730-1955`) with zero maker-checker enforcement.
2. **No Step-Up Re-Authentication:** `get_current_auth_context` (`authorization.py:82-88`) discards `auth_time` and `firebase_claims`; `firebase_admin.py:197` passes `check_revoked=False`; `apps/web/src/lib/auth.ts` has no `reauthenticateWithCredential` / `reauthenticateWithPopup` step-up flow.
3. **No Crypto Key Rotation (`MultiFernet`):** `payout_crypto.py` supports single-key `Fernet` only, and `validate_production_configuration` (`config.py:824-833`) only warns (does not fail-fast) if `PARTNER_PAYOUT_ENCRYPTION_KEY` is missing or equals `SECRET_KEY`. *(Gate A fixed `decrypt_payout_secret` to fail closed with `503` and expanded `audit_service.SENSITIVE_KEYS`.)*
4. **No Fail-Closed Audit & Rate Limits on Admin Payout Endpoints:** `record_audit_event` swallows errors inside `begin_nested()` and returns `None`; payout mutation routes in `admin.py` lack `check_rate_limit`.

### Recommendation & Mandatory Controls If Approved
- **Security Gap Finding:** Because live **step-up recent `auth_time` verification (`<= 5 min`), `check_revoked=True`, and finance/maker-checker role separation are NOT currently implemented**, **do NOT add an un-gated or passwordless reveal endpoint now**.
- **Two Clean Paths for Founder & Security Sign-Off:**
  - **Path D9-A (Audited Step-Up Reveal Endpoint):** Implement ONLY after adding: (1) fine-grained `finance_operator` / `super_admin` permission check + maker-checker check, (2) enforced Firebase step-up token re-auth (`auth_time` <= 300s UTC with `check_revoked=True`), (3) non-empty explicit `reason` (`10–500` chars), (4) `fail_closed=True` Redis rate limit (e.g. `10` reveals/hour/admin), (5) **blocking fail-closed** `AuditLog` insertion (HTTP 500/rollback & abort decryption if audit insert fails) capturing actor ID, target profile/payout reference, IP address, user-agent, timestamp, reason (NEVER logging plaintext secrets), and (6) ephemeral UI modal with `Cache-Control: no-store`, auto-clear after `60s`, no localStorage/sessionStorage caching.
  - **Path D9-B (Automated Payout Rails Integration):** Integrate RazorpayX / Wise Business payout APIs directly so human admins never need to view raw beneficiary bank account numbers at all (long-term best security posture).
