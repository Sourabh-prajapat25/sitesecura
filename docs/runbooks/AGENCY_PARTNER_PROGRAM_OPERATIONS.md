# SiteSecura Agency Partner Program — Operations & Security Runbook (Phase 1H)

**Scope:** Admin, Finance, Security, and Engineering operations for Phases 1A–1G  
**Security Rule:** Never paste real customer PII, full bank account numbers, IBANs, routing numbers, UPI IDs, token hashes, or `PARTNER_PAYOUT_ENCRYPTION_KEY` values into tickets, logs, `admin_notes`, or runbook examples.

---

## 1. Partner Application & Account Operations

### 1.1 Reviewing Applications (`/admin/partner-applications`)
1. Open **Admin -> Partner Applications** (`GET /api/v1/admin/partner-applications`).
2. Filter by `pending` or `under_review`. Inspect business website, agency profile, target client base, and submission metadata.
3. Move valid applicants to `under_review` or `approved`, or `rejected` cleanly. Notes stored in **Internal Admin Notes** remain invisible to applicants.
4. Confirming `approved` sends `partner_application_approved` **only**; it does **not** create an active partner workspace yet.

### 1.2 Activating & Managing Partners
1. On an `approved` application detail page, click **Invite / Activate Partner** (`POST /api/v1/admin/partner-applications/{id}/invite`).
   - Sends a time-limited single-use sealed invitation link to `business_email`.
   - Use **Resend** to rotate/invalidate older tokens if expired, or **Revoke** before acceptance if onboarding is halted.
2. Partner access activates **only** when the invited user signs into SiteSecura with their verified matching email and accepts the invitation (`/partner/accept-invitation`).
3. If abuse, policy breach, or tax hold occurs, update partner status to `suspended` or `deactivated` directly in administration while preserving existing attribution & ledger records per legal review (`AuditLog` retains every transition).

### 1.3 Reviewing Referrals & Attribution (`/admin/partner-referrals`)
1. Partner submits referral (`awaiting_customer_confirmation`). Customer must sign in with their verified invited email and select an organization they own/administer (`customer_confirmed`).
2. Admin inspects **Verification Checks**:
   - Active partner status
   - Verified customer email & org ownership (`owner` or `admin`)
   - No prior attribution on selected org (`uq_partner_attr_active_org`)
   - No prior paid subscription on selected org (`_org_has_prior_paid_subscription`)
   - Domain consistency hint vs org's registered websites
3. Approve (`approved`) only when eligibility checks pass — attribution becomes active at `attributed_at` (`PARTNER_REFERRAL_ATTRIBUTION_APPROVED`). Only **subsequent** eligible paid subscription payments earn commissions.

---

## 2. Commission Monitoring & Reconciliation

### 2.1 Ledger Overview (`/admin/partner-commissions`)
- **First eligible payment:** 50% (`5000` bps) on eligible net collected subscription revenue (`gross - tax - discount`), excluding gateway MDR fees.
- **Subsequent recurring payments:** 20% (`2000` bps) forever while attribution & subscription stay eligible.
- Ledger entries are append-only (`AgencyPartnerCommissionLedger`); corrections use linked negative reversals or manual `adjustment` rows requiring mandatory admin reason.

### 2.2 Commission Reconciliation (`Reconcile Commissions`)
1. **Always run Dry Run first** (`dry_run: true`, default in UI & `POST /api/v1/admin/partner-commissions/reconcile`).
2. Review detected items:
   - `missing_commission`: Eligible paid `PaymentTransaction` after `attributed_at` missing ledger entry.
   - `missing_refund_reversal`: Refunded transaction lacking proportional negative `refund_reversal`.
   - `open_dispute_not_held` / `missing_chargeback_reversal`: Open dispute not held, or lost dispute lacking `chargeback_reversal`.
   - `currency_mismatch` / `invalid_reversal_sign`: Accounting anomaly requiring manual engineering/finance review.
3. Click **Apply Safe Repairs** (`dry_run: false`) only after reviewing dry-run output. Re-running repair is idempotent and logs `PARTNER_COMMISSION_RECONCILIATION_RUN` to `AuditLog`.

---

## 3. Payout Profile Verification & Monthly Settlement (`/admin/partner-payouts`)

### 3.1 Verifying Payout Profiles (`/admin/partner-payout-profiles`)
- Profiles store encrypted bank/UPI credentials (`Fernet` `v1:`) and render masked values only.
- Confirm:
  - Account holder / beneficiary name matches the approved partner studio or verified legal entity.
  - Country & currency match allowed corridors (`IN` -> `inr` Bank w/ IFSC or UPI; `US` -> `usd` ACH Routing or SWIFT; `GB/CA/AU/DE/FR/NL/IE/SG/AE` -> `usd` IBAN/SWIFT).
  - External tax/invoice onboarding requirements are complete.
- Choose **Verified**, **Request Update** (`needs_update` w/ minimum 5-char partner feedback), or **Rejected**.

### 3.2 Monthly Settlement Batch Workflow (Strict Two-Step Approval != Transfer)
1. **Promote Matured Commissions (while `PARTNER_COMMISSION_HOLD_DAYS` is unresolved or for manual release):**
   - Only `eligible` commissions enter settlement. Entries with `pending` status (`hold_policy_unresolved_or_pending`), `held`, `requires_admin_review=true`, future `hold_until`, `reversed`, `voided`, or `settled` status are safely excluded.
2. **Dry-Run Settlement Preview:**
   - Open **Partner Payouts -> Create Settlement Batch**.
   - Select **one currency per batch** (`INR` or `USD` — never mixed).
   - Set exact UTC `settlement_period_start` and `settlement_period_end` and click **Run Dry-Run Preview**.
   - Inspect both **Included Partners** and every **Excluded Commission** reason (`unverified_payout_profile`, `below_minimum_threshold`, `hold_policy_unresolved_or_pending`, `held_or_review_required`, `post_payout_reversal_requires_review`, etc.).
3. **Create Batch (`pending_review` or `draft`):**
   - Click **Create Payout Batch**. This atomically locks eligible commissions into active `AgencyPartnerPayoutItem` rows and snapshots `masked_destination_snapshot`.
4. **Review & Approve:**
   - Open the payout detail page (`/admin/partner-payouts/{id}`), inspect included entries & destination, and click **Approve Payout** (check confirmation checkbox).
   - **Important:** `approved` means authorized to transfer; **no funds have moved yet** and commissions are NOT yet `settled`.
5. **Execute Manual External Transfer:**
   - Click **Mark Processing**.
   - Log into corporate banking / UPI portal outside SiteSecura, verify masked last-4 / VPA matches partner record, and execute exact amount transfer.
6. **Record External Payment Evidence (`Mark Paid`):**
   - Click **Record External Payment (Mark Paid)**.
   - Enter exact bank UTR / IMPS / Wire / ACH trace reference (`>= 4` chars), payment timestamp, transfer method, and exact minor-unit amount matching `net_payout_amount_minor` + currency.
   - Pre-flight check confirms no reserved commission became disputed/reversed after batch creation (`PAYOUT_COMMISSION_STATE_CHANGED`). Submitting sets payout to `paid`, marks linked commissions `settled`, and notifies the partner with masked receipt details.
7. **Handling Rejections, Holds, and Failures:**
   - **Reject:** Use when withholding/cancelling before transfer; safely sets `is_released=True` on payout items so commissions return to the eligible pool.
   - **Place On Hold / Release Hold:** Temporarily freezes transfer (`on_hold`) without releasing item locks.
   - **Mark Failed:** Use if bank/UPI transfer bounced (`processing -> failed`). Items remain reserved under admin review so ops can retry (`Mark Processing`) or `Reject` to release commissions cleanly.

### 3.3 Payout Reconciliation (`Reconcile Payouts`)
- Run regularly in `dry_run: true` first: flags `payout_total_mismatch`, `paid_payout_missing_external_reference`, and `post_payout_commission_reversal`.
- Applying repairs flags `post_payout_discrepancy=True` cleanly without modifying historical `paid` payout amounts or `settled` timestamps.

---

## 4. Encryption Key Management (`PARTNER_PAYOUT_ENCRYPTION_KEY`)

### 4.1 Generating & Storing Keys
- `PARTNER_PAYOUT_ENCRYPTION_KEY` **must** be a dedicated URL-safe base64 32-byte Fernet key (`python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`).
- Store solely in environment secret manager (never commit to `.env.example`, Git, docs, or CI logs). Must be distinct from `SECRET_KEY`.
- If missing, placeholder, or invalid: settings production validator refuses boot, and runtime payout profile encryption fails closed with `HTTP 503 PAYOUT_ENCRYPTION_NOT_CONFIGURED`.

### 4.2 Backups, Loss & Rotation
- **Backup:** Maintain encrypted offline backup of active & prior `PARTNER_PAYOUT_ENCRYPTION_KEY` in restricted founder/security vault.
- **If Key Is Lost:** Encrypted `*_encrypted` columns in `agency_partner_payout_profiles` cannot be decrypted (`decrypt_payout_secret` raises `InvalidToken`). Affected partners must re-submit payout details cleanly into new profiles while masked snapshots remain auditable.
- **Key Rotation Procedure:** Future key rotation requires an isolated maintenance job re-encrypting `account_number_encrypted`, `routing_number_encrypted`, `iban_encrypted`, and `upi_id_encrypted` using `MultiFernet([new_key, old_key])` while preserving `v1:` tagging or bumping version prefix cleanly.
- **Suspected Key/Data Exposure:** Immediately revoke exposed credentials, suspend affected payouts via **Place On Hold**, notify affected partners to rotate bank/UPI credentials if needed, audit `AuditLog` & server access logs, and rotate `PARTNER_PAYOUT_ENCRYPTION_KEY` with an authorized maintenance script.

---

## 5. Incident Response Playbooks

| Incident | Immediate Action | Verification & Recovery |
|---|---|---|
| **Duplicate Webhook / Retry** | Verify `uq_apcl_first_payment_per_attr` / `uq_apcl_reversal_ref` blocked duplicate creation. | Run commission dry-run reconcile to confirm single entry per transaction/refund. |
| **Missing Commission** | Inspect `PaymentTransaction.status`, `attributed_at`, and `Subscription`. | Run `Reconcile Commissions` (`dry_run: true` -> apply safe repair). |
| **Post-Payout Refund / Chargeback** | Do **not** edit historical `paid` payout. Confirm negative reversal row (`requires_admin_review=True`). | Run `Reconcile Payouts` (`dry_run: false`) to flag `post_payout_discrepancy=True` and pursue contractual recovery/offset per Policy #8. |
| **Failed External Transfer** | Mark payout `failed` (`Mark Failed`) with bank error summary. | Contact partner (`verification_notes` or update request), mark profile `needs_update` if destination invalid, or retry via `Mark Processing`. |
| **Encryption Configuration Error (`503`)** | Confirm `PARTNER_PAYOUT_ENCRYPTION_KEY` presence in container environment and restart API cleanly. | Test `GET /api/v1/partner/payout-profile` -> `encryption_configured: true`. |
| **Email Dispatch Failure** | Check `EmailDelivery` status and Resend dashboard; note financial writes stay committed and non-blocked. | Inspect idempotency key; re-trigger via safe resend workflow where supported. |
