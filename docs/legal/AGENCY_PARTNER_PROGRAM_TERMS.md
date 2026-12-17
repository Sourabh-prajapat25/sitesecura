# SiteSecura Agency Partner Program Terms & Conditions (Local Draft v1.0-draft)

**Status:** Local Draft (`1.0-draft`) — Flagged for Owner, Chartered Accountant (CA), and Legal Counsel Sign-Off Prior to Public Publication  
**Public Frontend Route:** `/partners/terms` (`apps/web/src/app/partners/terms/page.tsx`)  
**Indexability Guard:** `robots: { index: false, follow: true }` and excluded from `sitemap-static.xml` until final sign-off  

---

## Pre-Publication Open Commercial & Legal Sign-Off Items

Before removing `noindex` and switching status to published effective terms, the following items (detailed in [PHASE1O_PARTNER_TERMS_POLICY_REVIEW.md](file:///d:/Sitesecura/scanly/docs/audits/PHASE1O_PARTNER_TERMS_POLICY_REVIEW.md)) must be finalized:

1. **Commission Hold Window (`PARTNER_COMMISSION_HOLD_DAYS`):** Currently unset (`None` -> defaults to `0` days hold in code/env until policy sign-off; draft explicitly notes hold/verification period prior to payout eligibility).
2. **Minimum Payout Thresholds (`PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE`, `PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS`):** Currently unset (`None`); thresholds per currency must be confirmed by finance/CA.
3. **Attribution & Referral Validity Windows:** Currently configured defaults: partner invitation expiry `168` hours (7 days), referral confirmation expiry `168` hours (7 days) — confirm final commercial wording.
4. **Tax, GST/TDS & Cross-Border Payout Compliance:** Require CA & legal review (GST invoicing rules, TDS applicability for Indian partners, international W-8BEN/wire compliance for USD partners).
5. **Corporate Entity / Jurisdiction Details:** Reads from `LEGAL_CONFIG` (`apps/web/src/lib/legal-config.ts`).

---

## Implemented 21-Section Structure (`/partners/terms`)

The canonical React implementation in [apps/web/src/app/partners/terms/page.tsx](file:///d:/Sitesecura/scanly/apps/web/src/app/partners/terms/page.tsx) contains the full 21-section agreement rendered using `LegalPageLayout` with sticky desktop Table of Contents and responsive mobile TOC accordion:

1. Introduction and Acceptance (`#introduction-acceptance`)
2. Definitions (`#definitions`)
3. Partner Eligibility and Approval (`#eligibility-approval`)
4. Partner Responsibilities (`#partner-responsibilities`)
5. Referral Submission and Attribution (`#referral-submission-attribution`)
6. Commission Structure (`#commission-structure`) — 50% first eligible payment; 20% recurring eligible payments for active attributed subscription lifetime; strictly separate from paid Agency SaaS tier (`User.role="agency"`).
7. Commission Exclusions and Adjustments (`#commission-exclusions-adjustments`)
8. Commission Review and Processing (`#commission-review-processing`)
9. Payout Terms (`#payout-terms`) — currency-isolated INR/USD manual monthly admin settlement batches, zero automatic payouts without admin approval.
10. Taxes and Invoices (`#taxes-invoices`)
11. Delays and Payment Disputes (`#delays-payment-disputes`)
12. Program Changes and Discontinuation (`#program-changes-discontinuation`)
13. Suspension and Termination (`#suspension-termination`)
14. Branding and Intellectual Property (`#branding-ip`)
15. Confidentiality and Data Protection (`#confidentiality-data-protection`)
16. Prohibited Conduct (`#prohibited-conduct`)
17. Relationship Between the Parties (`#relationship-parties`)
18. Limitation and Disclaimers (`#limitations-disclaimers`)
19. Changes to These Terms (`#changes-to-terms`)
20. Contact and Support (`#contact-support`) — `support@sitesecura.com`
21. Governing Law and Disputes (`#governing-law-disputes`)
