export interface PlanPricingItem {
  id: "free" | "basic" | "pro" | "agency";
  name: string;
  badge?: string;
  description: string;
  audience: string;
  referencePrice: number;
  monthlyPrice: number;
  yearlyAnnualTotal: number;
  yearlyEquivalentMonthly: number;
  yearlySavings: number;
  savingsPercentage: number;
  websiteLimit: number;
  scansLimit: number;
  features: string[];
  differentiators?: string[];
  ctaMonthly: string;
  ctaYearly: string;
  supportingText: string;
  popular: boolean;
  // Backward compatibility fields
  price: string;
  interval: string;
  cta: string;
}

export const PRICING_PLANS: PlanPricingItem[] = [
  {
    id: "free",
    name: "Free",
    description:
      "Get started with essential website security checks. Perfect for individuals and small website owners who want to understand their website's security posture.",
    audience: "Individuals and beginners",
    referencePrice: 0,
    monthlyPrice: 0,
    yearlyAnnualTotal: 0,
    yearlyEquivalentMonthly: 0,
    yearlySavings: 0,
    savingsPercentage: 0,
    websiteLimit: 1,
    scansLimit: 10,
    features: [
      "1 Website",
      "10 Scans per month",
      "Deterministic Security Score",
      "SSL/TLS, DNS, Header & Cookie Checks",
      "Top 3 Findings Unlocked",
      "Actionable Plain-English Fixes",
      "7-Day Scan History",
      "Preview PDF Report",
    ],
    ctaMonthly: "Start Free",
    ctaYearly: "Start Free",
    cta: "Start Free",
    price: "$0",
    interval: "forever",
    popular: false,
    supportingText: "No credit card required.",
  },
  {
    id: "basic",
    name: "Basic",
    description:
      "Build a stronger security routine for your business website with automated monitoring, timely alerts, and useful reporting.",
    audience: "Small businesses and website owners",
    referencePrice: 19,
    monthlyPrice: 9,
    yearlyAnnualTotal: 90,
    yearlyEquivalentMonthly: 7.5,
    yearlySavings: 18,
    savingsPercentage: 16.7,
    websiteLimit: 2,
    scansLimit: 100,
    features: [
      "Up to 2 Websites",
      "100 Scans per month",
      "Weekly automated monitoring",
      "Email alerts for SSL expiry & score drops",
      "Full PDF report exports",
      "SiteSecura Verified Badge",
      "30-Day historical trends",
      "Full security findings & remediation",
      "Standard scan queue",
    ],
    differentiators: [
      "Weekly automated monitoring & alerts",
      "Full unredacted findings & PDF exports",
    ],
    ctaMonthly: "Get Basic",
    ctaYearly: "Choose Basic Yearly",
    cta: "Upgrade to Basic",
    price: "$9",
    interval: "/month",
    popular: false,
    supportingText: "Everything you need to monitor a small website portfolio.",
  },
  {
    id: "pro",
    name: "Pro",
    badge: "Recommended for growing teams",
    description:
      "Go beyond basic monitoring with deeper security insights, AI-assisted remediation, and tools for managing a growing portfolio.",
    audience: "Growing businesses and developers",
    referencePrice: 69,
    monthlyPrice: 49,
    yearlyAnnualTotal: 490,
    yearlyEquivalentMonthly: 40.83,
    yearlySavings: 98,
    savingsPercentage: 16.7,
    websiteLimit: 10,
    scansLimit: 500,
    features: [
      "Up to 10 Websites",
      "500 Scans per month",
      "Daily automated monitoring",
      "Up to 3 Team member seats",
      "CSV bulk website import",
      "Deep Scan F1–F8 assessment (up to 50 pages)",
      "AI Security Advisor & custom fix plans",
      "90-Day history retention",
      "Instant security change notifications",
      "Security Health Timeline & drift tracking",
      "Priority scan queue",
    ],
    differentiators: [
      "Daily monitoring & instant alerts",
      "Deep Scan F1–F8 + AI Security Advisor",
    ],
    ctaMonthly: "Get Pro",
    ctaYearly: "Choose Pro Yearly",
    cta: "Upgrade to Pro",
    price: "$49",
    interval: "/month",
    popular: true,
    supportingText: "For growing businesses that need more visibility and control.",
  },
  {
    id: "agency",
    name: "Agency",
    badge: "Built for agencies",
    description:
      "Manage multiple client websites from one place with scalable monitoring, branded reporting, and collaborative workflows.",
    audience: "Agencies and teams managing client websites",
    referencePrice: 129,
    monthlyPrice: 99,
    yearlyAnnualTotal: 990,
    yearlyEquivalentMonthly: 82.5,
    yearlySavings: 198,
    savingsPercentage: 16.7,
    websiteLimit: 100,
    scansLimit: 3000,
    features: [
      "Up to 100 Websites",
      "3,000 Scans per month",
      "Up to 15 Team member seats",
      "Custom white-label PDF reports (logo & colors)",
      "Client grouping & portfolio folders",
      "Bulk CSV import & export",
      "Deep Scan F1–F8 assessment (up to 100 pages)",
      "365-Day history retention",
      "Dedicated agency support",
      "Priority scan queue",
    ],
    differentiators: [
      "Custom white-label PDF branding",
      "100 websites & 15 team seats",
    ],
    ctaMonthly: "Get Agency",
    ctaYearly: "Choose Agency Yearly",
    cta: "Upgrade to Agency",
    price: "$99",
    interval: "/month",
    popular: false,
    supportingText: "Built to help agencies manage security reporting across client portfolios.",
  },
];

export const INR_PRICING_PLANS: PlanPricingItem[] = [
  {
    id: "free",
    name: "Free",
    description:
      "Get started with essential website security checks. Perfect for individuals and small website owners who want to understand their website's security posture.",
    audience: "Individuals and beginners",
    referencePrice: 0,
    monthlyPrice: 0,
    yearlyAnnualTotal: 0,
    yearlyEquivalentMonthly: 0,
    yearlySavings: 0,
    savingsPercentage: 0,
    websiteLimit: 1,
    scansLimit: 10,
    features: [
      "1 Website",
      "10 Scans per month",
      "Deterministic Security Score",
      "SSL/TLS, DNS, Header & Cookie Checks",
      "Top 3 Findings Unlocked",
      "Actionable Plain-English Fixes",
      "7-Day Scan History",
      "Preview PDF Report",
    ],
    ctaMonthly: "Start Free",
    ctaYearly: "Start Free",
    cta: "Start Free",
    price: "₹0",
    interval: "forever",
    popular: false,
    supportingText: "No credit card required.",
  },
  {
    id: "basic",
    name: "Basic",
    description:
      "Build a stronger security routine for your business website with automated monitoring, timely alerts, and useful reporting.",
    audience: "Small businesses and website owners",
    referencePrice: 1599,
    monthlyPrice: 799,
    yearlyAnnualTotal: 7990,
    yearlyEquivalentMonthly: 665.83,
    yearlySavings: 1598,
    savingsPercentage: 16.7,
    websiteLimit: 2,
    scansLimit: 100,
    features: [
      "Up to 2 Websites",
      "100 Scans per month",
      "Weekly automated monitoring",
      "Email alerts for SSL expiry & score drops",
      "Full PDF report exports",
      "SiteSecura Verified Badge",
      "30-Day historical trends",
      "Full security findings & remediation",
      "Standard scan queue",
    ],
    differentiators: [
      "Weekly automated monitoring & alerts",
      "Full unredacted findings & PDF exports",
    ],
    ctaMonthly: "Get Basic",
    ctaYearly: "Choose Basic Yearly",
    cta: "Upgrade to Basic",
    price: "₹799",
    interval: "/month",
    popular: false,
    supportingText: "Everything you need to monitor a small website portfolio.",
  },
  {
    id: "pro",
    name: "Pro",
    badge: "Recommended for growing teams",
    description:
      "Go beyond basic monitoring with deeper security insights, AI-assisted remediation, and tools for managing a growing portfolio.",
    audience: "Growing businesses and developers",
    referencePrice: 7999,
    monthlyPrice: 3999,
    yearlyAnnualTotal: 39990,
    yearlyEquivalentMonthly: 3332.5,
    yearlySavings: 7998,
    savingsPercentage: 16.7,
    websiteLimit: 10,
    scansLimit: 500,
    features: [
      "Up to 10 Websites",
      "500 Scans per month",
      "Daily automated monitoring",
      "Up to 3 Team member seats",
      "CSV bulk website import",
      "Deep Scan F1–F8 assessment (up to 50 pages)",
      "AI Security Advisor & custom fix plans",
      "90-Day history retention",
      "Instant security change notifications",
      "Security Health Timeline & drift tracking",
      "Priority scan queue",
    ],
    differentiators: [
      "Daily monitoring & instant alerts",
      "Deep Scan F1–F8 + AI Security Advisor",
    ],
    ctaMonthly: "Get Pro",
    ctaYearly: "Choose Pro Yearly",
    cta: "Upgrade to Pro",
    price: "₹3,999",
    interval: "/month",
    popular: true,
    supportingText: "For growing businesses that need more visibility and control.",
  },
  {
    id: "agency",
    name: "Agency",
    badge: "Built for agencies",
    description:
      "Manage multiple client websites from one place with scalable monitoring, branded reporting, and collaborative workflows.",
    audience: "Agencies and teams managing client websites",
    referencePrice: 15999,
    monthlyPrice: 7999,
    yearlyAnnualTotal: 79990,
    yearlyEquivalentMonthly: 6665.83,
    yearlySavings: 15998,
    savingsPercentage: 16.7,
    websiteLimit: 100,
    scansLimit: 3000,
    features: [
      "Up to 100 Websites",
      "3,000 Scans per month",
      "Up to 15 Team member seats",
      "Custom white-label PDF reports (logo & colors)",
      "Client grouping & portfolio folders",
      "Bulk CSV import & export",
      "Deep Scan F1–F8 assessment (up to 100 pages)",
      "365-Day history retention",
      "Dedicated agency support",
      "Priority scan queue",
    ],
    differentiators: [
      "Custom white-label PDF branding",
      "100 websites & 15 team seats",
    ],
    ctaMonthly: "Get Agency",
    ctaYearly: "Choose Agency Yearly",
    cta: "Upgrade to Agency",
    price: "₹7,999",
    interval: "/month",
    popular: false,
    supportingText: "Built to help agencies manage security reporting across client portfolios.",
  },
];

export function getPricingPlans(currency: "inr" | "usd" = "inr"): PlanPricingItem[] {
  return currency === "inr" ? INR_PRICING_PLANS : PRICING_PLANS;
}


export const FAQ_ITEMS = [
  {
    q: "What does SiteSecura check?",
    a: "SiteSecura evaluates core defensive web postures: SSL/TLS certificate validity & expiration, HTTPS enforcement & redirection, email spoofing protections (SPF, DMARC, DNSSEC), HTTP security headers (HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy), cookie security flags (Secure, HttpOnly, SameSite), and server software disclosures.",
  },
  {
    q: "How does SiteSecura calculate the security score?",
    a: "SiteSecura uses a deterministic scoring engine starting at a base of 100 points. Verified issues apply exact deductions across 5 weighted categories: HTTPS/SSL (30 pts), Security Headers (25 pts), DNS & Email (20 pts), Server Hygiene (15 pts), and Cookie Security (10 pts). Final scores map strictly to risk levels: Excellent (90-100), Good (75-89), Medium Risk (60-74), High Risk (40-59), and Critical Risk (0-39).",
  },
  {
    q: "Is the website scan free?",
    a: "Yes. Any visitor can perform an instant website security scan for free without entering payment information or signing up for a trial.",
  },
  {
    q: "Do I need an account to scan?",
    a: "No. You can enter any public domain on our homepage and immediately receive a verified security score, overview checklist, and top findings without creating an account.",
  },
  {
    q: "Does SiteSecura modify my website?",
    a: "Never. SiteSecura performs strictly non-intrusive, read-only passive inspections. We query public DNS records, inspect SSL certificates, and analyze HTTP response headers. We do not inject malicious payloads, perform denial-of-service tests, or alter your server configuration in any way.",
  },
  {
    q: "How long does a scan take?",
    a: "Most scans complete in 5 to 15 seconds. Scan duration depends on DNS resolution and your web server's response time.",
  },
  {
    q: "What does a security score mean?",
    a: "The score reflects your website's defensive posture against common configuration oversights. A higher score demonstrates strong encryption enforcement, effective clickjacking and XSS mitigations, and authenticated email domain settings that safeguard your visitors and brand reputation.",
  },
  {
    q: "What is website security monitoring?",
    a: "Security monitoring is an automated background service that scans your domains on a regular cadence (weekly on Basic, daily on Pro). It tracks posture over time and detects drift—such as SSL certificates approaching expiration, missing security headers after a deployment, or altered DNS records.",
  },
  {
    q: "Can SiteSecura monitor my website?",
    a: "Yes. Subscribed accounts can add websites to their dashboard for continuous monitoring. SiteSecura will run automated background scans and dispatch immediate email notifications when critical issues or score decreases are detected.",
  },
  {
    q: "Can I download a PDF security report?",
    a: "Yes. Subscribed users on Basic, Pro, and Agency tiers can generate and download executive PDF audit reports containing detailed scorecards, itemized checks, and remediation instructions to share with stakeholders, clients, or compliance auditors.",
  },
  {
    q: "What is the difference between a Normal Scan and Deep Scan?",
    a: "A Normal Scan performs an immediate 60-second perimeter audit of public DNS, SSL/TLS certificates, security headers, and cookie flags with a deterministic score. Deep Scan (available on Pro and Agency plans) executes an in-depth F1–F8 assessment covering attack surface discovery, asset enumeration, frontend dependency disclosures, and correlated risk intelligence.",
  },
  {
    q: "Is SiteSecura suitable for agencies?",
    a: "Yes. SiteSecura offers a dedicated Agency plan supporting up to 100 client websites, 15 team member accounts, bulk CSV imports, and custom white-label PDF reports customized with your agency logo, brand colors, and footer.",
  },
  {
    q: "Does SiteSecura perform penetration testing?",
    a: "No. SiteSecura is strictly designed for passive, defensive security assessments and posture evaluation. It analyzes publicly observable configuration signals, DNS records, and HTTP headers without sending intrusive exploit payloads, attempting authentication bypasses, or disrupting web server stability.",
  },
];

export interface ComparisonFeature {
  name: string;
  tooltip?: string;
  free: string | boolean;
  basic: string | boolean;
  pro: string | boolean;
  agency: string | boolean;
}

export interface ComparisonCategory {
  title: string;
  features: ComparisonFeature[];
}

export const PRICING_COMPARISON_CATEGORIES: ComparisonCategory[] = [
  {
    title: "Core Usage & Limits",
    features: [
      {
        name: "Monthly price",
        tooltip: "Current actual monthly billing price per organization.",
        free: "$0",
        basic: "$9/mo",
        pro: "$49/mo",
        agency: "$99/mo",
      },
      {
        name: "Annual payment",
        tooltip: "Annual upfront payment with 2 months free (save 16.7%).",
        free: "Free",
        basic: "$90/yr ($7.50/mo)",
        pro: "$490/yr ($40.83/mo)",
        agency: "$990/yr ($82.50/mo)",
      },
      {
        name: "Monitored websites",
        tooltip: "Number of unique domains you can store and continuously evaluate in your dashboard.",
        free: "1",
        basic: "2",
        pro: "10",
        agency: "100",
      },
      {
        name: "Monthly scans (shared quota)",
        tooltip: "Total monthly scans allowed across Normal Scans and Deep Scans.",
        free: "10",
        basic: "100",
        pro: "500",
        agency: "3,000",
      },
      {
        name: "Team member seats",
        tooltip: "Number of teammate logins with role-based access to your organization.",
        free: "1 seat (Owner)",
        basic: "1 seat (Owner)",
        pro: "Up to 3 seats",
        agency: "Up to 15 seats",
      },
      {
        name: "Historical scan retention",
        tooltip: "Duration past scan results and score progression remain queryable.",
        free: "7 days",
        basic: "30 days",
        pro: "90 days",
        agency: "365 days",
      },
    ],
  },
  {
    title: "Defensive Security Scanning",
    features: [
      {
        name: "Deterministic security score",
        tooltip: "100-point transparent mathematical score with exact issue deductions.",
        free: true,
        basic: true,
        pro: true,
        agency: true,
      },
      {
        name: "SSL/TLS & cipher checks",
        tooltip: "Certificate validity, expiration warning, cipher strength, and hostname matching.",
        free: true,
        basic: true,
        pro: true,
        agency: true,
      },
      {
        name: "DNS & email hygiene (SPF, DMARC)",
        tooltip: "Spoofing protections, SPF syntax, DMARC policies, and DNSSEC validation.",
        free: true,
        basic: true,
        pro: true,
        agency: true,
      },
      {
        name: "Security headers audit",
        tooltip: "HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy.",
        free: true,
        basic: true,
        pro: true,
        agency: true,
      },
      {
        name: "Cookie security flags",
        tooltip: "Secure, HttpOnly, and SameSite attribute verification for every Set-Cookie header.",
        free: true,
        basic: true,
        pro: true,
        agency: true,
      },
      {
        name: "Security findings visibility",
        tooltip: "Level of detail and technical evidence unlocked on reports.",
        free: "Top 3 unredacted",
        basic: "Full unredacted",
        pro: "Full unredacted",
        agency: "Full unredacted",
      },
      {
        name: "Plain-English remediation guidance",
        tooltip: "Actionable instructions written for both business owners and developers.",
        free: true,
        basic: true,
        pro: true,
        agency: true,
      },
      {
        name: "Deep Scan F1–F8 assessment",
        tooltip: "Deep asset discovery, subdomains, frontend dependencies, and correlated risks.",
        free: false,
        basic: false,
        pro: "Up to 50 pages (depth 2)",
        agency: "Up to 100 pages (depth 2)",
      },
      {
        name: "Priority scan queue",
        tooltip: "Fast-track execution in Celery background queues ahead of free scans.",
        free: "Standard",
        basic: "Standard",
        pro: "Priority fast-track",
        agency: "Priority fast-track",
      },
    ],
  },
  {
    title: "Automated Monitoring & Alerts",
    features: [
      {
        name: "Automated background monitoring",
        tooltip: "Scheduled background execution that detects configuration drift and regressions.",
        free: false,
        basic: "Weekly",
        pro: "Daily",
        agency: "Daily",
      },
      {
        name: "Email alerts",
        tooltip: "Notifications when certificates expire or score drops exceed thresholds.",
        free: false,
        basic: "Standard",
        pro: "Advanced",
        agency: "Advanced",
      },
      {
        name: "Instant change notifications",
        tooltip: "Immediate alert dispatch upon finding newly introduced critical risks.",
        free: false,
        basic: "Standard",
        pro: "Instant",
        agency: "Instant",
      },
      {
        name: "Security Health Timeline",
        tooltip: "Visual progression tracking showing score and finding history over time.",
        free: false,
        basic: "Basic trends",
        pro: "Advanced timeline",
        agency: "Advanced timeline",
      },
      {
        name: "Compare previous scans",
        tooltip: "Side-by-side posture diff highlighting resolved and introduced findings.",
        free: false,
        basic: false,
        pro: true,
        agency: true,
      },
    ],
  },
  {
    title: "Reporting & White-Labeling",
    features: [
      {
        name: "Executive PDF security reports",
        tooltip: "Print-ready executive summary and technical breakdown document.",
        free: "Preview (Watermarked)",
        basic: "Full branded",
        pro: "Full branded",
        agency: "Custom white-label",
      },
      {
        name: "SiteSecura Verified Badge",
        tooltip: "Embeddable website trust badge dynamically validating your security score.",
        free: false,
        basic: true,
        pro: true,
        agency: true,
      },
      {
        name: "White-label custom branding",
        tooltip: "Replace SiteSecura logo, brand colors, and company footer on all PDF reports.",
        free: false,
        basic: false,
        pro: false,
        agency: "Full (Logo, Colors, Name)",
      },
      {
        name: "AI Security Advisor",
        tooltip: "LLM-assisted remediation plans, natural-language fixes, and executive advice.",
        free: false,
        basic: false,
        pro: "Included (100 req/mo)",
        agency: "Included (500 req/mo)",
      },
      {
        name: "Monthly security digest",
        tooltip: "Automated monthly summary email summarizing all portfolio audit scores.",
        free: false,
        basic: false,
        pro: true,
        agency: true,
      },
    ],
  },
  {
    title: "Agency & Collaboration",
    features: [
      {
        name: "CSV bulk website import",
        tooltip: "Import dozens of customer domains simultaneously via simple CSV upload.",
        free: false,
        basic: false,
        pro: true,
        agency: true,
      },
      {
        name: "Bulk CSV export",
        tooltip: "Export audit results, findings, and score archives to CSV spreadsheet format.",
        free: false,
        basic: false,
        pro: false,
        agency: true,
      },
      {
        name: "Client grouping & portfolio folders",
        tooltip: "Organize client websites into distinct accounts and project categories.",
        free: false,
        basic: false,
        pro: false,
        agency: true,
      },
      {
        name: "Dedicated agency support",
        tooltip: "Direct email support and technical assistance for client deployments.",
        free: "Community",
        basic: "Standard email",
        pro: "Priority email",
        agency: "Dedicated email support",
      },
    ],
  },
];

export function getPricingComparisonCategories(
  currency: "inr" | "usd" = "usd"
): ComparisonCategory[] {
  const isInr = currency === "inr";
  return PRICING_COMPARISON_CATEGORIES.map((cat, idx) => {
    if (idx !== 0 || !isInr) return cat;
    return {
      ...cat,
      features: cat.features.map((feat) => {
        if (feat.name === "Monthly price") {
          return {
            ...feat,
            free: "₹0",
            basic: "₹799/mo",
            pro: "₹3,999/mo",
            agency: "₹7,999/mo",
          };
        }
        if (feat.name === "Annual payment") {
          return {
            ...feat,
            free: "Free",
            basic: "₹7,990/yr (₹666/mo)",
            pro: "₹39,990/yr (₹3,333/mo)",
            agency: "₹79,990/yr (₹6,666/mo)",
          };
        }
        return feat;
      }),
    };
  });
}

export const PLAN_DIFFERENCES = [
  {
    plan: "Free",
    title: "Explore your website security",
    tagline: "1 website • 10 scans/month",
    description:
      "Built for individual site owners evaluating SiteSecura with deterministic scoring, HTTPS/SSL, DNS, header, and cookie checks, plus top 3 findings unlocked.",
    highlight: "10 free scans/mo • No card required",
  },
  {
    plan: "Basic",
    title: "Automate weekly monitoring",
    tagline: "2 websites • 100 scans/month",
    description:
      "For small businesses that want automated weekly scans, email alerts for SSL expiry and score drops, full unredacted findings, Verified Badge, and PDF exports.",
    highlight: "Weekly monitoring & full PDF reports",
  },
  {
    plan: "Pro",
    title: "Daily monitoring, Deep Scan & AI",
    tagline: "10 websites • 500 scans/month",
    description:
      "For growing teams and developers who need daily monitoring, instant change alerts, Deep Scan F1–F8 (up to 50 pages), AI Security Advisor, and 3 team seats.",
    highlight: "Daily monitoring, Deep Scan & AI Advisor",
  },
  {
    plan: "Agency",
    title: "White-label client portfolios",
    tagline: "100 websites • 3,000 scans/month",
    description:
      "For web agencies managing client sites at scale with 15 team seats, client portfolio folders, custom white-label PDF reports, CSV exports, and 365-day history.",
    highlight: "100 sites, 15 seats & custom branding",
  },
];

export const SECURITY_TRANSPARENCY_ITEMS = [
  {
    title: "Read-only posture checks",
    description:
      "SiteSecura inspects DNS records, SSL/TLS certificates, headers, and cookies passively without modifying your server or sending exploit payloads.",
  },
  {
    title: "Clear annual vs. monthly billing",
    description:
      "Monthly plans renew month to month. Annual plans charge once upfront and include 2 full months free (16.7% savings) shown before checkout.",
  },
  {
    title: "Regional payment security",
    description:
      "INR transactions are processed via Razorpay (UPI, Netbanking, RuPay, domestic cards) and USD transactions via Dodo Payments. Raw card details are never stored.",
  },
  {
    title: "Predictable plan quotas",
    description:
      "Your active tier transparently sets your website slots, monthly scan allowance, monitoring frequency, and scan history retention window.",
  },
  {
    title: "Self-serve cancellation",
    description:
      "Cancel anytime from Dashboard -> Settings -> Billing or the payment portal. Paid access continues until the end of your billed period.",
  },
];

export const PRICING_PAGE_FAQS = [
  {
    q: "Can I use SiteSecura for free?",
    a: "Yes. The Free plan lets you evaluate 1 website with up to 10 scans per month—no credit card required. It includes deterministic security scoring, SSL/TLS, DNS, header, and cookie checks, the top 3 findings unlocked, 7-day history, and a preview PDF report.",
  },
  {
    q: "What is the difference between monthly and yearly billing?",
    a: "Monthly billing charges your subscription once per month with no long-term commitment. Yearly billing charges once upfront for 12 months and gives you 2 months free (16.7% savings compared to 12 monthly payments). Both the annual total and the equivalent monthly rate are shown clearly before checkout.",
  },
  {
    q: "Can I change my plan later?",
    a: "Yes, where supported by your current subscription, currency, and payment provider configuration. Paid upgrades unlock higher website limits, scan quotas, and monitoring capabilities for your organization.",
  },
  {
    q: "What happens when I reach my monthly scan limit?",
    a: "Your SiteSecura dashboard shows your current monthly scan usage alongside your plan allowance. When the monthly limit is reached, new scans pause until the next billing reset unless you upgrade to a plan with a higher scan quota.",
  },
  {
    q: "Does SiteSecura automatically fix security vulnerabilities?",
    a: "No. SiteSecura performs read-only passive inspections and never modifies your server or website code automatically. Every finding includes plain-English remediation steps, and Pro and Agency plans add AI Security Advisor fix guidance.",
  },
  {
    q: "What does automated monitoring include?",
    a: "Automated background monitoring is included on Basic (weekly) and Pro and Agency (daily). SiteSecura runs scheduled checks to detect score drops, expiring SSL certificates, and header or DNS changes, sending email alerts configured for your tier.",
  },
  {
    q: "Can I manage multiple websites?",
    a: "Yes. Free supports 1 website, Basic supports up to 2 websites, Pro supports up to 10 websites (with CSV bulk import), and Agency supports up to 100 websites with client portfolio folders and bulk CSV import/export.",
  },
  {
    q: "Does the Agency plan support white-label reports?",
    a: "Yes. The Agency plan supports custom white-label PDF security reports customized with your agency logo, brand colors, and company branding, along with up to 15 team member seats and 365-day scan history.",
  },
  {
    q: "How do cancellations work?",
    a: "You can cancel your paid subscription at any time from Dashboard -> Settings -> Billing or the payment customer portal. Cancellation halts future recurring renewals while keeping paid features active through the end of your current paid billing period, after which your account reverts to the Free tier.",
  },
  {
    q: "Are refunds available?",
    a: "Because SiteSecura provisions on-demand scanning resources upon activation, billed subscription periods and prepaid annual terms are generally non-refundable without mid-cycle prorated refunds, except where required by law or in verified duplicate or technical billing-error cases. Please review the full policy before purchasing.",
    linkText: "View Refund & Cancellation Policy",
    linkHref: "/refunds",
  },
  {
    q: "Are payments secure?",
    a: "Yes. Domestic INR (₹) transactions are processed via Razorpay and international USD ($) transactions via Dodo Payments. Your selected currency determines the active gateway, and SiteSecura never stores raw payment card numbers.",
  },
  {
    q: "What happens to my data if I downgrade?",
    a: "When moving to a lower plan or reverting to Free, access to higher-tier features, historical scan retention windows (365, 90, 30, or 7 days), and website/monitoring quotas adjust to match the active plan, pausing excess monitored websites above the new tier limit.",
  },
];
