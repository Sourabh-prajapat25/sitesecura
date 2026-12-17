export interface PartnerStep {
  number: string;
  title: string;
  description: string;
}

export const PARTNER_STEPS: PartnerStep[] = [
  {
    number: "01",
    title: "Become a Partner",
    description:
      "Submit your partner application and provide the required business or professional information.",
  },
  {
    number: "02",
    title: "Get Approved",
    description:
      "Our team reviews your application. Approved partners receive an invitation to activate their partner account.",
  },
  {
    number: "03",
    title: "Refer Your Clients",
    description:
      "Submit a referral for your client. The client verifies the referral, and SiteSecura reviews and approves the attribution.",
  },
  {
    number: "04",
    title: "Earn Commission",
    description:
      "Receive eligible commission when your referred customer makes qualifying subscription payments.",
  },
];

export interface PartnerProgramBenefit {
  id: string;
  title: string;
  description: string;
  iconKey: "layers" | "refresh" | "handshake" | "dashboard" | "shield" | "chart";
}

export const PARTNER_PROGRAM_BENEFITS: PartnerProgramBenefit[] = [
  {
    id: "expand-service",
    title: "Expand Your Service Offering",
    description:
      "Add website security checking and continuous monitoring to your existing client services.",
    iconKey: "layers",
  },
  {
    id: "recurring-revenue",
    title: "Recurring Revenue Opportunity",
    description:
      "Earn commission on eligible subscription renewals while referred subscriptions remain active.",
    iconKey: "refresh",
  },
  {
    id: "client-relationships",
    title: "Client Relationship Growth",
    description:
      "Offer an additional layer of practical security value to strengthen long-term client retention.",
    iconKey: "handshake",
  },
  {
    id: "centralized-workspace",
    title: "Centralized Partner Workspace",
    description:
      "Manage referrals, commission records, and payout information from the dedicated partner dashboard.",
    iconKey: "dashboard",
  },
  {
    id: "security-insights",
    title: "Website Security Insights",
    description:
      "Help clients understand website security posture through SiteSecura’s available checks and monitoring features.",
    iconKey: "shield",
  },
  {
    id: "transparent-tracking",
    title: "Transparent Partner Tracking",
    description:
      "Review referral, attribution verification, and commission statuses through the existing partner workspace.",
    iconKey: "chart",
  },
];

export interface ClientBenefitFeature {
  id: string;
  title: string;
  description: string;
  href: string;
  iconKey: "lock" | "shield" | "cookie" | "mail" | "gauge" | "activity";
}

export const CLIENT_BENEFIT_FEATURES: ClientBenefitFeature[] = [
  {
    id: "ssl-https",
    title: "SSL & HTTPS Checks",
    description:
      "Verify certificate validity, expiration dates, issuer trust, and HTTPS redirection cleanly.",
    href: "/tools/ssl-checker",
    iconKey: "lock",
  },
  {
    id: "security-headers",
    title: "Security Headers",
    description:
      "Evaluate key HTTP response headers including HSTS, CSP, X-Frame-Options, and Referrer-Policy.",
    href: "/tools/security-headers-checker",
    iconKey: "shield",
  },
  {
    id: "cookie-security",
    title: "Cookie Security",
    description:
      "Check Set-Cookie attributes for HttpOnly, Secure, and SameSite session flags.",
    href: "/tools/website-security-checker",
    iconKey: "cookie",
  },
  {
    id: "spf-dmarc",
    title: "SPF & DMARC Checks",
    description:
      "Inspect DNS email authentication records to help spot missing domain spoofing safeguards.",
    href: "/tools/email-security-checker",
    iconKey: "mail",
  },
  {
    id: "posture-score",
    title: "Security Posture Score",
    description:
      "Turn technical findings into an understandable 0–100 score with prioritized next steps.",
    href: "/security",
    iconKey: "gauge",
  },
  {
    id: "monitoring-reports",
    title: "Website Monitoring & Reports",
    description:
      "Schedule ongoing checks, receive alert emails when configurations change, and export PDF summaries.",
    href: "/features/automated-monitoring",
    iconKey: "activity",
  },
];

export interface PartnerEligibleProfile {
  title: string;
  description: string;
  iconKey: "building" | "laptop" | "wrench";
}

export const PARTNER_ELIGIBLE_PROFILES: PartnerEligibleProfile[] = [
  {
    title: "Web Development Agencies",
    description:
      "Digital studios and engineering agencies building custom sites, web applications, and commerce storefronts that need ongoing security visibility.",
    iconKey: "building",
  },
  {
    title: "Freelance Web Developers",
    description:
      "Independent developers and technical consultants advising business owners on SSL, headers, DNS posture, and ongoing site care.",
    iconKey: "laptop",
  },
  {
    title: "Website Maintenance & Digital Service Providers",
    description:
      "WordPress agencies, retainer teams, SEO consultants, and hosting providers looking to add security monitoring to client care plans.",
    iconKey: "wrench",
  },
];

export interface PartnerFaqItem {
  id: string;
  question: string;
  answer: string;
}

/**
 * Focused 8-question FAQ list shared verbatim between the visible UI accordion and FAQPage JSON-LD.
 */
export const PARTNER_FAQS: PartnerFaqItem[] = [
  {
    id: "who-can-join",
    question: "Who can join the SiteSecura Agency Partner Program?",
    answer:
      "Web development agencies, freelance developers, WordPress specialists, website maintenance providers, digital marketing agencies, and hosting consultants can apply. Applications are reviewed manually, and partner approval is required before participating.",
  },
  {
    id: "how-much-commission",
    question: "How much commission can I earn?",
    answer:
      "Approved partners earn 50% on a referred customer’s first eligible subscription payment and 20% on subsequent eligible recurring payments. Commissions apply only to eligible subscription revenue, excluding applicable taxes and other excluded amounts.",
  },
  {
    id: "recurring-duration",
    question: "Is the 20% recurring commission lifetime?",
    answer:
      "Yes, recurring commissions apply for the lifetime of the referred customer’s eligible subscription while it remains active and in good standing under the partner program terms.",
  },
  {
    id: "how-to-refer",
    question: "How do I refer a client?",
    answer:
      "Once your agency application is reviewed and approved, you submit client referrals manually through your partner workflow rather than relying on public affiliate links. Referral attribution requires verification under the partner program terms.",
  },
  {
    id: "when-commissions-paid",
    question: "When will my commissions be paid?",
    answer:
      "Eligible commissions follow a monthly schedule with admin review and payout approval after settled client payments are verified. Specific payout operational terms and payment methods are governed by the final partner agreement.",
  },
  {
    id: "charge-separately",
    question: "Can I charge my clients separately for my services?",
    answer:
      "Yes. Your agency can independently set and collect fees for website security monitoring, maintenance retainers, posture reviews, and remediation work. SiteSecura does not collect or take a share of your agency’s own service fees.",
  },
  {
    id: "existing-customers",
    question: "Can existing SiteSecura customers be referred?",
    answer:
      "Partner referrals are intended for introducing eligible new client subscriptions rather than retroactively claiming existing accounts. Specific eligibility and edge cases are verified during admin review and governed by the final partner agreement.",
  },
  {
    id: "refunds-cancellations",
    question: "What happens if a customer’s subscription is refunded or cancelled?",
    answer:
      "Refunds, chargebacks, failed payments, taxes, and other excluded amounts are not commissionable. If a referred subscription cancels, future recurring commissions stop once the active paid subscription ends.",
  },
];
