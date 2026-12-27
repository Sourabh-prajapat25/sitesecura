# SiteSecura — Phase 1S Engineering, Security & Documentation Change Log

**Baseline Commit:** `main` @ `f6900960804b25caf56efe87f9450d7df8713d9a` | **Alembic Head:** `028_nullable_referral_relationship_description` (Unchanged)  
**Scope Executed:** **Gate A ONLY** (Complete Legal, Tax, Business Policy & Ops Audits + Non-Policy Security Hygiene Fixes). Zero unresolved commercial, tax, attribution, suspension, recovery, or reveal policies were altered.

---

## 1. Non-Policy Engineering Changes Implemented (Gate A)

1. **`apps/api/app/core/payout_crypto.py` (`_get_fernet_or_503`, `decrypt_payout_secret`):**
   - Extracted `_get_fernet_or_503()` and updated `decrypt_payout_secret()` so missing/invalid `PARTNER_PAYOUT_ENCRYPTION_KEY` fails closed with HTTP `503 PAYOUT_ENCRYPTION_NOT_CONFIGURED` instead of propagating an uncaught `PayoutEncryptionConfigError` (`500`).
   - Verified by `test_phase1s_decrypt_payout_secret_fails_closed_503_when_key_missing` (`tests/test_phase1s_security_and_policy_audit.py`).
2. **`apps/api/app/services/audit_service.py` (`SENSITIVE_KEYS`, `sanitize_metadata`):**
   - Expanded `SENSITIVE_KEYS` with payout and tax identifiers (`account_number`, `routing_number`, `iban`, `upi_id`, `ifsc`, `tax_id`, `pan`, `gstin`, `tin`, `ssn`, `ein`) so `sanitize_metadata()` redacts banking/tax keys automatically across all `AuditLog` entries.
   - Verified by `test_phase1s_audit_metadata_redacts_banking_and_tax_identifiers`.
3. **`apps/api/app/services/partner_account_service.py` (`_ALLOWED_PARTNER_ACCOUNT_TRANSITIONS`, `update_partner_status_admin`):**
   - Removed verbatim duplicate definition of `_ALLOWED_PARTNER_ACCOUNT_TRANSITIONS` and `update_partner_status_admin`, retaining one canonical implementation.
   - Preserved 100% of existing status transition behavior (`active <-> suspended <-> deactivated`).

## 2. Test Suite Added (Gate A)

- `tests/test_phase1s_security_and_policy_audit.py` (`3 passed`): Verifies fail-closed `503` on missing decryption key, PII/tax redaction in audit metadata, and exact verified subscription pricing catalog (`pricing.py`).

## 3. Documentation Deliverables Created (13 Documents)

- **Audit Documents (`docs/audits/`):**
  1. `PHASE1S_INITIAL_POLICY_AND_LEGAL_REAUDIT.md`
  2. `PHASE1S_PARTNER_TERMS_IMPLEMENTATION_CONSISTENCY.md`
  3. `PHASE1S_MULTI_ORGANIZATION_ATTRIBUTION_DECISION.md`
  4. `PHASE1S_PARTNER_SUSPENSION_AND_DEACTIVATION_POLICY.md`
  5. `PHASE1S_POST_PAYOUT_REFUND_AND_CHARGEBACK_POLICY.md`
  6. `PHASE1S_FOUNDER_DECISION_REGISTER.md`
- **Legal & Tax Documents (`docs/legal/`):**
  7. `PHASE1S_GST_AND_RAZORPAY_TAX_REVIEW.md`
  8. `PHASE1S_TDS_AND_WITHHOLDING_REVIEW.md`
  9. `PHASE1S_INTERNATIONAL_PARTNER_TAX_REVIEW.md`
  10. `PHASE1S_PARTNER_TERMS_REVIEW_DRAFT.md`
- **Operational Runbook (`docs/runbooks/`):**
  11. `PHASE1S_MANUAL_PARTNER_PAYOUT_SOP.md`
- **Deployment & Readiness (`docs/deployment/`):**
  12. `PHASE1S_CHANGE_LOG.md`
  13. `PHASE1S_RELEASE_READINESS.md`
