import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { LegalCallout, LegalPageLayout, TocItem } from "@/components/legal/LegalPageLayout";
import { LEGAL_CONFIG } from "@/lib/legal-config";
import { buildSocialMetadata } from "@/lib/seo";

export const metadata: Metadata = buildSocialMetadata({
  title: "Agency Partner Program Terms & Conditions | SiteSecura",
  description:
    "Terms and conditions governing participation, referrals, verified attribution, commission calculations, and manual payouts in the SiteSecura Agency Partner Program.",
  path: "/partners/terms",
  preset: "trust",
  absoluteTitle: true,
  robots: {
    index: false,
    follow: true,
  },
});

const PARTNER_TERMS_VERSION = "1.0-draft";
const PARTNER_TERMS_EFFECTIVE_DATE = "Pending Final Legal & Commercial Approval (Local Draft: December 14, 2026)";

const TOC: TocItem[] = [
  { id: "introduction-acceptance", title: "1. Introduction and Acceptance" },
  { id: "definitions", title: "2. Definitions" },
  { id: "eligibility-approval", title: "3. Partner Eligibility and Approval" },
  { id: "partner-responsibilities", title: "4. Partner Responsibilities" },
  { id: "referral-submission-attribution", title: "5. Referral Submission and Attribution" },
  { id: "commission-structure", title: "6. Commission Structure" },
  { id: "commission-exclusions-adjustments", title: "7. Commission Exclusions and Adjustments" },
  { id: "commission-review-processing", title: "8. Commission Review and Processing" },
  { id: "payout-terms", title: "9. Payout Terms" },
  { id: "taxes-invoices", title: "10. Taxes and Invoices" },
  { id: "delays-payment-disputes", title: "11. Delays and Payment Disputes" },
  { id: "program-changes-discontinuation", title: "12. Program Changes and Discontinuation" },
  { id: "suspension-termination", title: "13. Suspension and Termination" },
  { id: "branding-ip", title: "14. Branding and Intellectual Property" },
  { id: "confidentiality-data-protection", title: "15. Confidentiality and Data Protection" },
  { id: "prohibited-conduct", title: "16. Prohibited Conduct" },
  { id: "relationship-parties", title: "17. Relationship Between the Parties" },
  { id: "limitations-disclaimers", title: "18. Limitation and Disclaimers" },
  { id: "changes-to-terms", title: "19. Changes to These Terms" },
  { id: "contact-support", title: "20. Contact and Support" },
  { id: "governing-law-disputes", title: "21. Governing Law and Disputes" },
];

export default function PartnerTermsPage() {
  return (
    <LegalPageLayout
      title="Agency Partner Program Terms & Conditions"
      description="Dedicated legal and commercial terms governing web agencies, freelancers, and consultants participating in the SiteSecura Agency Partner Program."
      effectiveDate={PARTNER_TERMS_EFFECTIVE_DATE}
      toc={TOC}
    >
      <div>
        <Link
          href="/partners"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-700 hover:text-sky-900"
        >
          <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
          <span>Back to Agency Partner Program</span>
        </Link>
      </div>

      <LegalCallout variant="warning" title="Pre-Publication Review Notice">
        <strong>Version {PARTNER_TERMS_VERSION}:</strong> This document reflects the implemented
        SiteSecura Agency Partner Program workflow alongside commercial and legal clauses flagged for
        owner, chartered accountant (CA), and legal counsel sign-off prior to general public launch.
        Use of SiteSecura&apos;s security scanning SaaS remains separately governed by our{" "}
        <Link href="/terms" className="text-amber-900 underline font-semibold">
          General Terms of Service
        </Link>{" "}
        and{" "}
        <Link href="/privacy" className="text-amber-900 underline font-semibold">
          Privacy Policy
        </Link>
        .
      </LegalCallout>

      {/* SECTION 1 */}
      <section id="introduction-acceptance" className="space-y-3 pt-4 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          1. Introduction and Acceptance
        </h2>
        <p>
          These Agency Partner Program Terms &amp; Conditions (&quot;Partner Terms&quot;) govern your
          application to, and participation in, the SiteSecura Agency Partner Program (&quot;Program&quot;)
          operated by {LEGAL_CONFIG.ENTITY_DBA} (&quot;SiteSecura&quot;, &quot;Company&quot;,
          &quot;we&quot;, &quot;us&quot;, or &quot;our&quot;).
        </p>
        <p>
          The Program enables approved web development agencies, freelance developers, website
          maintenance providers, digital consultancies, and similar service businesses (&quot;Agency
          Partners&quot;) to introduce eligible prospective business customers to SiteSecura and earn
          commissions on qualifying paid subscriptions.
        </p>
        <p>
          Submitting a partner application does not guarantee approval or participation. By
          submitting an application, accepting a partner invitation, or using the Agency Partner
          Workspace, you confirm that you have read, understood, and agree to be bound by these
          Partner Terms on behalf of yourself or the business entity you represent.
        </p>
      </section>

      {/* SECTION 2 */}
      <section id="definitions" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">2. Definitions</h2>
        <ul className="list-disc pl-6 space-y-1.5 text-slate-600">
          <li>
            <strong>SiteSecura / Company:</strong> {LEGAL_CONFIG.ENTITY_DBA}, operator of the
            SiteSecura platform and the Agency Partner Program.
          </li>
          <li>
            <strong>Agency Partner:</strong> An applicant whose partner application has been manually
            approved and whose dedicated partner workspace has been activated through a verified
            invitation acceptance. This is distinct from a paid customer subscribing to
            SiteSecura&apos;s Agency SaaS subscription plan.
          </li>
          <li>
            <strong>Referred Customer:</strong> A prospective business organization introduced by an
            active Agency Partner that is not already an attributed customer or prior paying
            subscriber of SiteSecura.
          </li>
          <li>
            <strong>Referral:</strong> A manual client introduction submitted by an active Agency
            Partner through the Partner Workspace containing accurate business and contact details.
          </li>
          <li>
            <strong>Customer Confirmation:</strong> Verification by the Referred Customer contact via
            their single-use confirmation link confirming recognition of the introduction and linking
            an eligible organization they own or administer.
          </li>
          <li>
            <strong>Attribution:</strong> Administrative approval associating an eligible Referred
            Customer organization with an active Agency Partner for commission tracking.
          </li>
          <li>
            <strong>Eligible Subscription Payment:</strong> A settled, non-refunded, non-disputed
            subscription payment received by SiteSecura from an attributed organization, measured net
            of taxes, refunds, chargebacks, and excluded amounts under the commission engine.
          </li>
          <li>
            <strong>Commission:</strong> A ledger-recorded percentage share of an Eligible
            Subscription Payment calculated under these Partner Terms.
          </li>
          <li>
            <strong>Payout:</strong> Manual settlement of eligible Commission balances to an Agency
            Partner&apos;s verified payout profile after administrative review and approval.
          </li>
          <li>
            <strong>Program:</strong> The SiteSecura Agency Partner Program governed by these Terms.
          </li>
        </ul>
      </section>

      {/* SECTION 3 */}
      <section id="eligibility-approval" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          3. Partner Eligibility and Approval
        </h2>
        <p>
          Participation in the Program is open to legitimate agencies, freelancers, and web service
          professionals who provide website design, development, hosting, maintenance, or digital
          consulting services. Every application undergoes manual administrative review.
        </p>
        <p>
          SiteSecura reserves sole discretion to approve or decline any application, request
          clarification or supporting business details, and verify identity prior to issuing a
          partner invitation. Even after application approval, activation occurs only when the
          applicant accepts a time-limited single-use invitation using a verified account matching
          the approved email address. Partner status may be suspended or deactivated under Section 13.
        </p>
      </section>

      {/* SECTION 4 */}
      <section id="partner-responsibilities" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          4. Partner Responsibilities
        </h2>
        <p>As an Agency Partner, you agree to:</p>
        <ul className="list-disc pl-6 space-y-1.5 text-slate-600">
          <li>Provide truthful, current, and complete information in all applications, referrals, and payout profiles;</li>
          <li>Obtain clear permission from a customer contact before submitting their business email and domain for referral verification;</li>
          <li>Present SiteSecura accurately without misleading marketing, false urgency, or exaggerated security guarantees;</li>
          <li>Never impersonate SiteSecura staff or claim to represent SiteSecura as an employee or official legal representative;</li>
          <li>Never promise unsupported product features, unapproved discounts, guaranteed scan scores, or guaranteed earnings;</li>
          <li>Use SiteSecura branding and descriptions solely as permitted under Section 14;</li>
          <li>Never submit fabricated, speculative, duplicate, or unauthorized client referrals; and</li>
          <li>Comply with all applicable privacy, anti-spam, marketing, and business laws in your jurisdiction and your clients&apos; jurisdictions.</li>
        </ul>
      </section>

      {/* SECTION 5 */}
      <section id="referral-submission-attribution" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          5. Referral Submission and Attribution
        </h2>
        <p>
          Client referrals are submitted manually inside the Partner Workspace rather than via open
          affiliate tracking links. Each referral requires verified Customer Confirmation and
          subsequent SiteSecura administrative review before Attribution is approved.
        </p>
        <p>
          Submitting a referral does not guarantee Attribution or future Commission. Organizations
          that already hold an active or historical paid subscription, organizations already
          attributed to another partner, duplicate or incomplete submissions, and unconfirmed or
          declined introductions are ineligible for Attribution. Submitting a referral alone does not
          create any earned Commission.
        </p>
      </section>

      {/* SECTION 6 */}
      <section id="commission-structure" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">6. Commission Structure</h2>
        <p>Subject to approved Attribution and all eligibility conditions in these Partner Terms:</p>
        <ul className="list-disc pl-6 space-y-1.5 text-slate-600">
          <li>
            <strong>First Eligible Subscription Payment:</strong> Fifty percent (<strong>50%</strong>)
            of the first Eligible Subscription Payment completed by an approved Referred Customer
            organization.
          </li>
          <li>
            <strong>Subsequent Eligible Recurring Payments:</strong> Twenty percent (<strong>20%</strong>)
            of each subsequent Eligible Subscription Payment completed for that attributed subscription
            while it remains eligible and active under these Partner Terms.
          </li>
        </ul>
        <p>
          Commissions are computed on the net eligible collected subscription amount in the
          customer&apos;s billing currency (such as INR or USD), excluding taxes, statutory
          surcharges, refunds, chargebacks, and other excluded items as implemented by SiteSecura&apos;s
          commission ledger. SiteSecura makes no guarantee of referral conversion or commission volume.
        </p>
      </section>

      {/* SECTION 7 */}
      <section id="commission-exclusions-adjustments" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          7. Commission Exclusions and Adjustments
        </h2>
        <p>Commissions are not earned and will not accrue on:</p>
        <ul className="list-disc pl-6 space-y-1.5 text-slate-600">
          <li>Failed, pending, reversed, or cancelled transactions;</li>
          <li>Refunded payments, partial refunds, chargebacks, or payment disputes;</li>
          <li>Fraudulent, abusive, or unauthorized transactions;</li>
          <li>Ineligible customers, self-referrals, or duplicate claims;</li>
          <li>Subscriptions without approved Attribution prior to eligible payment settlement;</li>
          <li>Non-subscription fees, taxes, duties, or amounts excluded under the commission calculation rules.</li>
        </ul>
        <p>
          SiteSecura maintains an append-only financial commission ledger. Where a customer payment
          is refunded, disputed, or subject to a chargeback, SiteSecura records corresponding reversal
          or adjustment entries, which reduce available commission balances or future settlements.
        </p>
      </section>

      {/* SECTION 8 */}
      <section id="commission-review-processing" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          8. Commission Review and Processing
        </h2>
        <p>
          Commission entries are generated from verified payment settlement events and remain subject
          to eligibility verification, reconciliation checks, and administrative review. Entries may
          remain in a pending or held state while transaction settlement, refund risk, dispute
          checks, or reconciliation differences are evaluated.
        </p>
        <p className="text-xs sm:text-sm text-amber-900 bg-amber-50/80 border border-amber-200 rounded-xl p-3.5">
          <strong>Policy Note (Owner Decision Pending):</strong> Specific fixed commission hold
          periods (<code>PARTNER_COMMISSION_HOLD_DAYS</code>) are not yet enforced automatically by
          configuration and remain subject to formal commercial policy approval prior to public launch.
        </p>
      </section>

      {/* SECTION 9 */}
      <section id="payout-terms" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">9. Payout Terms</h2>
        <p>
          Eligible Commissions are settled separately by currency through manual administrative batching
          and approval rather than instant automated disbursements. To receive Payouts, an Agency
          Partner must maintain an active account and submit valid Bank Transfer or UPI payout details
          that have passed SiteSecura verification review.
        </p>
        <p>
          Inaccurate, incomplete, or unverified banking/UPI details will delay or prevent Payout
          processing. Failed external transfers may require payout profile updates and re-verification.
          Because operational thresholds and cutoff schedules remain pending final commercial approval,
          SiteSecura does not guarantee a fixed settlement date, fixed payout cutoff day, or fixed
          minimum threshold unless expressly published in an updated effective schedule.
        </p>
        <p className="text-xs sm:text-sm text-amber-900 bg-amber-50/80 border border-amber-200 rounded-xl p-3.5">
          <strong>Policy Note (Owner Decision Pending):</strong> Minimum payout thresholds
          (<code>PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE</code>,{" "}
          <code>PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS</code>) and formal monthly cutoff schedules
          are pending final business approval and remain unset.
        </p>
      </section>

      {/* SECTION 10 */}
      <section id="taxes-invoices" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">10. Taxes and Invoices</h2>
        <p>
          Each Agency Partner is solely responsible for understanding, reporting, and paying all
          applicable income taxes, GST, VAT, sales taxes, or other governmental levies arising from
          Commissions received under this Program. Partners should consult a qualified tax advisor or
          chartered accountant regarding their obligations.
        </p>
        <p>
          Where required by applicable law, SiteSecura may request tax identification details,
          invoices, or compliance documentation and may deduct or withhold legally mandated taxes
          prior to remitting a Payout.
        </p>
        <p className="text-xs sm:text-sm text-amber-900 bg-amber-50/80 border border-amber-200 rounded-xl p-3.5">
          <strong>Compliance Note (CA / Legal Review Required):</strong> Applicable Indian TDS, GST
          invoicing, and cross-border withholding procedures must be finalized by a qualified
          Chartered Accountant and legal counsel before commercial payout launch.
        </p>
      </section>

      {/* SECTION 11 */}
      <section id="delays-payment-disputes" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          11. Delays and Payment Disputes
        </h2>
        <p>Payouts or Commission determinations may be delayed or placed on hold due to:</p>
        <ul className="list-disc pl-6 space-y-1 text-slate-600">
          <li>Payment gateway or banking network clearing delays;</li>
          <li>Incorrect, outdated, or unverified beneficiary payout profile details;</li>
          <li>Ongoing identity, tax, compliance, or fraud-prevention reviews;</li>
          <li>Customer refunds, payment disputes, or chargebacks affecting underlying subscriptions;</li>
          <li>Technical issues or ledger reconciliation discrepancies; or</li>
          <li>Events outside SiteSecura&apos;s reasonable operational control.</li>
        </ul>
        <p>
          If you believe a Payout is delayed or a Commission calculation contains an error, please
          contact{" "}
          <a href="mailto:support@sitesecura.com" className="text-sky-700 underline font-semibold">
            support@sitesecura.com
          </a>{" "}
          with your Partner Reference and Commission or Payout Reference so our team can review the
          record. Nothing in these Terms waives statutory rights that cannot lawfully be excluded.
        </p>
      </section>

      {/* SECTION 12 */}
      <section id="program-changes-discontinuation" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          12. Program Changes and Discontinuation
        </h2>
        <p>
          SiteSecura reserves the right to modify Program features, revise commission rates, update
          eligibility requirements, revise payout procedures, pause new partner intake or referral
          submissions, or suspend or discontinue the Program.
        </p>
        <p>Any modification or discontinuation distinguishes transparently among:</p>
        <ol className="list-decimal pl-6 space-y-1.5 text-slate-600">
          <li>
            <strong>Future Referrals &amp; Future Eligibility:</strong> Changes to rates or rules
            apply prospectively to future referrals and future subscription cycles unless otherwise
            required by law.
          </li>
          <li>
            <strong>Existing Approved Attributions:</strong> Communicated changes will explain how
            active attributions are treated going forward.
          </li>
          <li>
            <strong>Earned &amp; Recorded Commissions:</strong> Validly earned and settled ledger
            balances are not arbitrarily forfeited solely because Program terms are updated prospectively.
          </li>
          <li>
            <strong>Pending or Disputed Commissions:</strong> Remain subject to verification,
            refund/chargeback checks, and reconciliation rules.
          </li>
          <li>
            <strong>Amounts Already Paid:</strong> Completed settled Payouts remain subject only to
            post-payout reversal recovery where fraud, error, or customer refund adjustments apply
            under final policy.
          </li>
        </ol>
      </section>

      {/* SECTION 13 */}
      <section id="suspension-termination" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          13. Suspension and Termination
        </h2>
        <p>
          Either party may end participation in the Program upon written notice. SiteSecura may
          immediately suspend or deactivate partner workspace access in cases involving fraud,
          fabricated referrals, unauthorized customer contact sharing, misleading representations,
          brand impersonation, security abuse, material breach of these Terms, or legal/compliance
          obligations.
        </p>
        <p>
          Upon suspension or termination, access to submit new referrals ends, and pending reviews
          may be paused pending investigation. Financial ledger records and audit trails are
          retained for accounting and compliance integrity. Existing referred customer subscriptions
          continue independently under those customers&apos; direct agreements with SiteSecura.
        </p>
      </section>

      {/* SECTION 14 */}
      <section id="branding-ip" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          14. Branding and Intellectual Property
        </h2>
        <p>
          SiteSecura retains all ownership and intellectual property rights in the SiteSecura name,
          platform, software, reports, and documentation. While active in the Program, you may
          accurately state that your agency participates in the SiteSecura Agency Partner Program,
          provided you do not alter SiteSecura trademarks, imply formal endorsement, bid on confusing
          brand terms, or represent yourself as SiteSecura.
        </p>
      </section>

      {/* SECTION 15 */}
      <section id="confidentiality-data-protection" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          15. Confidentiality and Data Protection
        </h2>
        <p>
          Customer contact details submitted in referrals must be collected lawfully, used strictly
          for legitimate customer introductions, protected from unauthorized disclosure, and never
          sold or misused. Personal and operational data processed by SiteSecura in connection with
          the Program is governed by our{" "}
          <Link href="/privacy" className="text-sky-700 underline font-semibold">
            Privacy Policy
          </Link>
          .
        </p>
      </section>

      {/* SECTION 16 */}
      <section id="prohibited-conduct" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">16. Prohibited Conduct</h2>
        <p>The following conduct is strictly prohibited:</p>
        <ul className="list-disc pl-6 space-y-1 text-slate-600">
          <li>Sending unsolicited bulk email (spam) or deceptive messages referencing SiteSecura;</li>
          <li>Submitting fake leads, synthetic domains, or fabricated customer confirmations;</li>
          <li>Submitting self-referrals intended to claim commissions on your own organization&apos;s subscription;</li>
          <li>Attempting to bypass duplicate referral controls, email verification, or attribution review;</li>
          <li>Attempting unauthorized access to customer workspaces or SiteSecura infrastructure; or</li>
          <li>Engaging in fraudulent transactions or payment manipulation.</li>
        </ul>
      </section>

      {/* SECTION 17 */}
      <section id="relationship-parties" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          17. Relationship Between the Parties
        </h2>
        <p>
          You participate strictly as an independent business or individual contractor. Nothing in
          these Partner Terms creates an employment relationship, partnership in law, joint venture,
          franchise, fiduciary relationship, or agency authority to bind SiteSecura contractually.
          Fees your agency charges customers directly for website maintenance or consulting are
          independent of SiteSecura.
        </p>
      </section>

      {/* SECTION 18 */}
      <section id="limitations-disclaimers" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          18. Limitation and Disclaimers
        </h2>
        <p>
          The Program and Partner Workspace are provided on an &quot;as available&quot; basis.
          SiteSecura does not warrant uninterrupted workspace availability, specific conversion rates,
          or any level of partner earnings. To the extent permitted by applicable law, SiteSecura is
          not liable for indirect, consequential, or speculative lost-profit claims arising out of
          Program participation. Nothing in these Terms excludes liability where exclusion is
          prohibited by applicable law. (Enforceability subject to legal counsel review.)
        </p>
      </section>

      {/* SECTION 19 */}
      <section id="changes-to-terms" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">19. Changes to These Terms</h2>
        <p>
          SiteSecura may publish updated versions of these Partner Terms with an updated version
          identifier and effective date. Material updates will be communicated through the Partner
          Workspace or partner contact email. Where required, continued participation after updated
          terms take effect may require explicit acceptance of the new version.
        </p>
      </section>

      {/* SECTION 20 */}
      <section id="contact-support" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">20. Contact and Support</h2>
        <p>
          Questions regarding applications, customer confirmations, commission ledgers, payouts, or
          these Partner Terms may be sent to{" "}
          <a href="mailto:support@sitesecura.com" className="text-sky-700 underline font-semibold">
            support@sitesecura.com
          </a>{" "}
          or submitted through our{" "}
          <Link href="/contact" className="text-sky-700 underline font-semibold">
            Contact Page
          </Link>
          .
        </p>
      </section>

      {/* SECTION 21 */}
      <section id="governing-law-disputes" className="space-y-3 pt-6 border-t border-slate-100">
        <h2 className="text-xl sm:text-2xl font-bold text-slate-900">
          21. Governing Law and Disputes
        </h2>
        <p className="text-xs sm:text-sm text-amber-900 bg-amber-50/80 border border-amber-200 rounded-xl p-3.5">
          <strong>Pending Legal Review:</strong> Final legal entity registration details,
          governing law, and exclusive dispute-resolution venue for the SiteSecura Agency Partner
          Program remain pending formal owner and legal counsel confirmation and are intentionally
          not fabricated in this draft ({LEGAL_CONFIG.BUSINESS_ADDRESS} —{" "}
          <code>{LEGAL_CONFIG.JURISDICTION}</code>).
        </p>
      </section>
    </LegalPageLayout>
  );
}
