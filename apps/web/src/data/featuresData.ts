import {
  Shield,
  Activity,
  Bell,
  Clock,
  GitCompare,
  FileText,
  BadgeCheck,
  Palette,
  Sparkles,
  MailCheck,
  UploadCloud,
  DownloadCloud,
  FolderKanban,
  Headphones,
  CheckCircle2,
  AlertTriangle,
  Lock,
  Zap,
} from "lucide-react";

export interface FeatureStep {
  stepNumber: number;
  title: string;
  description: string;
}

export interface FeatureBenefit {
  title: string;
  description: string;
  iconName: string;
}

export interface FeatureFaq {
  question: string;
  answer: string;
}

export interface FeaturePlanEntitlement {
  free: string | boolean;
  basic: string | boolean;
  pro: string | boolean;
  agency: string | boolean;
  recommendedPlan: "free" | "basic" | "pro" | "agency";
  notes: string;
}

export interface FeatureItem {
  id: string;
  slug: string;
  route: string;
  name: string;
  category: "Automated Monitoring & Alerts" | "Reporting & White-Labeling" | "Agency & Collaboration";
  categorySlug: "monitoring" | "reporting" | "agency";
  iconName: string;
  seoTitle: string;
  seoDescription: string;
  eyebrow: string;
  headline: string;
  tagline: string;
  summary: string;
  problem: {
    title: string;
    description: string;
    points: { title: string; text: string }[];
  };
  solution: {
    title: string;
    description: string;
    points: { title: string; text: string }[];
  };
  howItWorks: FeatureStep[];
  benefits: FeatureBenefit[];
  planAvailability: FeaturePlanEntitlement;
  technicalSpecs: { label: string; value: string }[];
  faqs: FeatureFaq[];
  relatedFeatureSlugs: string[];
  relatedToolRoute?: string;
  relatedToolName?: string;
}

export const FEATURES_DATA: Record<string, FeatureItem> = {
  "automated-monitoring": {
    id: "automated-monitoring",
    slug: "automated-monitoring",
    route: "/features/automated-monitoring",
    name: "Automated Background Monitoring",
    category: "Automated Monitoring & Alerts",
    categorySlug: "monitoring",
    iconName: "Activity",
    seoTitle: "Automated Security Monitoring & Drift Detection | SiteSecura",
    seoDescription: "Automate website security audits with scheduled weekly or daily background checks. Detect SSL expiry, missing headers, and security drift automatically.",
    eyebrow: "Continuous Defensive Surveillance",
    headline: "Automated Background Monitoring for Websites & Web Apps",
    tagline: "Never let a silent deployment regression or expiring certificate compromise your website security.",
    summary:
      "SiteSecura Automated Background Monitoring continuously audits your domains on a scheduled cadence (Weekly on Basic, Daily on Pro and Agency tiers). Our distributed background workers passively inspect SSL certificates, HTTP security headers, DNS records, and cookie configurations without any impact on web server performance, alerting you immediately if your security score drops.",
    problem: {
      title: "The Danger of One-Time Manual Security Audits",
      description:
        "Website security is not static. Routine deployments, DNS provider updates, CMS plugin upgrades, and server reboots frequently strip critical defensive protections without developer awareness.",
      points: [
        {
          title: "Silent Configuration Drift",
          text: "A web server restart or reverse-proxy update can wipe out HSTS or Content Security Policy headers without throwing any visible HTTP errors.",
        },
        {
          title: "Surprise SSL Expirations",
          text: "Automated ACME/Let's Encrypt certificate renewal cron jobs fail silently when rate limits or DNS verification tokens fail, causing browser warning screens.",
        },
        {
          title: "Audit Fatigue & Human Error",
          text: "Teams remember to scan websites upon launch, but rarely perform weekly manual verification across tens or hundreds of active client domains.",
        },
      ],
    },
    solution: {
      title: "Scheduled, Non-Intrusive Background Surveillance",
      description:
        "SiteSecura replaces unreliable manual checklists with dependable background monitoring that executes automatically without requiring complex server agent installations.",
      points: [
        {
          title: "Automated Scan Cadence",
          text: "Configured automatically to run weekly (Basic) or daily (Pro & Agency) through Celery background workers with zero manual intervention required.",
        },
        {
          title: "Deterministic Regression Detection",
          text: "Compares current scan scores and findings against previous runs, instantly identifying newly introduced vulnerabilities or missing defensive headers.",
        },
        {
          title: "Passive, Safe Execution",
          text: "100% read-only HTTP/DNS inspection that never creates synthetic server load, injects disruptive payloads, or triggers rate limits.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Add Domain to Dashboard",
        description: "Enter your domain name in the SiteSecura dashboard. No agent, code snippet, or server software installation is needed.",
      },
      {
        stepNumber: 2,
        title: "Baseline Audit Generated",
        description: "Our scanning engine completes an immediate 60-second perimeter scan establishing your historical baseline score and finding checklist.",
      },
      {
        stepNumber: 3,
        title: "Scheduled Background Audits",
        description: "Our Celery scheduler triggers automated audits according to your plan frequency (weekly or daily) in our priority execution queue.",
      },
      {
        stepNumber: 4,
        title: "Immediate Regression Alerts",
        description: "If an SSL certificate is approaching expiration or a security score drops, SiteSecura dispatches immediate email notifications.",
      },
    ],
    benefits: [
      {
        title: "Catch Expiring SSL Certificates Early",
        description: "Receive proactive warnings 30, 14, and 7 days before SSL certificates expire, avoiding browser trust warnings and customer bounce.",
        iconName: "Lock",
      },
      {
        title: "Detect Post-Deployment Regressions",
        description: "Know within hours if a code push accidentally removed CSP, HSTS, or X-Frame-Options headers from your production environment.",
        iconName: "Zap",
      },
      {
        title: "Hands-Off Portfolio Maintenance",
        description: "Monitor up to 100 client websites simultaneously without setting up complex custom server scripts or third-party monitoring daemons.",
        iconName: "CheckCircle2",
      },
      {
        title: "Defensible Compliance Record",
        description: "Maintain a timestamped audit trail proving continuous security monitoring for SOC 2, ISO 27001, and insurance underwriters.",
        iconName: "Shield",
      },
    ],
    planAvailability: {
      free: false,
      basic: "Weekly",
      pro: "Daily",
      agency: "Daily",
      recommendedPlan: "pro",
      notes: "Monitoring is available on paid plans: Basic includes weekly monitoring for up to 2 domains; Pro includes daily monitoring for up to 10 domains; Agency supports daily monitoring for up to 100 domains.",
    },
    technicalSpecs: [
      { label: "Execution Engine", value: "Asynchronous Celery Workers + Redis Queue" },
      { label: "Scan Frequencies", value: "Weekly (Basic), Daily (Pro & Agency)" },
      { label: "Scan Type", value: "Passive HTTP/DNS/TLS Perimeter Audit" },
      { label: "Agent Required", value: "None (100% External Read-Only Verification)" },
      { label: "Alert Trigger", value: "Score drops >= 10 pts, critical finding changes, SSL <= 30 days" },
    ],
    faqs: [
      {
        question: "Does automated monitoring put load on my web server?",
        answer: "No. SiteSecura performs lightweight, passive perimeter audits consisting of DNS record lookups, a single SSL TLS handshake, and standard HTTP head/GET requests. It uses negligible server bandwidth and will never slow down your site.",
      },
      {
        question: "How often will SiteSecura scan my monitored websites?",
        answer: "On the Basic plan, monitored domains are scanned automatically once per week. On Pro and Agency plans, monitored domains are scanned once every 24 hours.",
      },
      {
        question: "What happens if a monitored website goes offline during a scan?",
        answer: "If our scanner encounters an HTTP 5xx server error, connection timeout, or DNS resolution failure, it retries after a brief backoff window before flagging an unreachable status notification.",
      },
      {
        question: "Can I customize the time of day when monitoring scans run?",
        answer: "Background scans are queued across balanced time windows to ensure minimal latency. Enterprise and Agency users can also initiate manual re-scans anytime from their dashboard.",
      },
    ],
    relatedFeatureSlugs: ["email-alerts", "change-notifications", "security-health-timeline"],
    relatedToolRoute: "/tools/website-security-checker",
    relatedToolName: "Website Security Checker",
  },

  "email-alerts": {
    id: "email-alerts",
    slug: "email-alerts",
    route: "/features/email-alerts",
    name: "Automated Email Alerts",
    category: "Automated Monitoring & Alerts",
    categorySlug: "monitoring",
    iconName: "Bell",
    seoTitle: "Instant Website Security Email Alerts | SiteSecura",
    seoDescription: "Get instant email notifications when SSL certificates expire, security headers drop, or your website score decreases. Fast, reliable security alerts.",
    eyebrow: "Proactive Risk Notifications",
    headline: "Instant Email Alerts Before Security Vulnerabilities Cause Outages",
    tagline: "Get notified the moment your website security posture changes or an SSL certificate nears expiration.",
    summary:
      "SiteSecura Email Alerts deliver actionable notifications directly to your team's inbox when security posture regressions occur. Whether an SSL certificate is 14 days from expiration, a DNS SPF record is removed, or a deployment strips your Content Security Policy, you receive clear diagnostic context and plain-English remediation instructions immediately.",
    problem: {
      title: "The Cost of Finding Out Too Late",
      description:
        "Most website owners discover security configuration failures only after clients complain about red browser warnings, email deliverability tanks due to spoofing, or compliance audits fail.",
      points: [
        {
          title: "Browser Interstitial Outages",
          text: "When an SSL certificate expires, browsers block visitors with scary 'Your connection is not private' screens, causing instant bounce and lost revenue.",
        },
        {
          title: "Silent Email Deliverability Failure",
          text: "If an engineer inadvertently misconfigures a DNS SPF or DMARC record, marketing and transactional emails silently route to client spam folders.",
        },
        {
          title: "Alert Blindness From Noisy Scanners",
          text: "Traditional security tools flood inboxes with false alarms, training teams to ignore security notifications entirely until real incidents strike.",
        },
      ],
    },
    solution: {
      title: "Threshold-Based, Actionable Alerts",
      description:
        "SiteSecura filters out false positives by utilizing a deterministic scoring model. You only receive alerts when real configuration changes or threshold breaches occur.",
      points: [
        {
          title: "Proactive SSL Expiration Warnings",
          text: "Automatic alerts dispatched at 30 days, 14 days, and 7 days prior to SSL certificate expiration to allow timely renewal.",
        },
        {
          title: "Score Drop Notifications",
          text: "Triggered whenever an automated scan detects an overall security score decline exceeding your configured threshold.",
        },
        {
          title: "Remediation Context in Every Email",
          text: "Every alert includes the exact failing check, observed values, and a direct link to the diagnostic findings in your dashboard.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Automated Scan Identifies Delta",
        description: "During a scheduled background audit, our scanner calculates the difference between current and baseline findings.",
      },
      {
        stepNumber: 2,
        title: "Threshold Evaluation",
        description: "Our notification pipeline verifies whether the issue qualifies for alert dispatch (score drop, SSL expiry, or critical finding change).",
      },
      {
        stepNumber: 3,
        title: "Instant Email Dispatch",
        description: "An HTML email formatted with clear severity badges and diagnostic details is routed to your account email address.",
      },
      {
        stepNumber: 4,
        title: "One-Click Remediation Access",
        description: "Clicking through the email brings you directly to the affected check with plain-English remediation steps and server snippets.",
      },
    ],
    benefits: [
      {
        title: "Zero False-Alarm Noise",
        description: "Alerts only trigger on verified technical changes, preventing notification fatigue and keeping engineering focus sharp.",
        iconName: "CheckCircle2",
      },
      {
        title: "Prevent Disastrous SSL Downtime",
        description: "Never suffer an unexpected SSL expiration that ruins search rankings and destroys customer trust.",
        iconName: "Lock",
      },
      {
        title: "Protect Email Sender Reputation",
        description: "Get alerted immediately if an accidental DNS edit breaks SPF syntax or removes your DMARC reject policy.",
        iconName: "MailCheck",
      },
      {
        title: "Team-Wide Visibility",
        description: "Keep developers, DevOps, and project managers aligned on website health without requiring daily dashboard logins.",
        iconName: "Shield",
      },
    ],
    planAvailability: {
      free: false,
      basic: "Standard",
      pro: "Advanced",
      agency: "Advanced",
      recommendedPlan: "basic",
      notes: "Basic includes standard email alerts for SSL expiration and major score drops. Pro and Agency tiers include advanced alerts with granular notification settings.",
    },
    technicalSpecs: [
      { label: "Notification Channels", value: "Direct Email (SMTP via transactional relay)" },
      { label: "SSL Expiry Alert Windows", value: "30 days, 14 days, 7 days, 1 day" },
      { label: "Score Drop Sensitivity", value: "Automated alert on >= 5 point score decrease" },
      { label: "Email Format", value: "Responsive HTML + Plain Text with direct dashboard deep links" },
    ],
    faqs: [
      {
        question: "Can I choose which types of alerts I receive?",
        answer: "Yes. In your dashboard account settings, you can toggle alerts for SSL certificate expiration, security header drops, DNS record alterations, and overall score decreases.",
      },
      {
        question: "Will I get spammed if a score fluctuates repeatedly?",
        answer: "No. SiteSecura employs alert de-duplication and cooldown intervals to prevent duplicate emails for the same persistent finding until state changes.",
      },
      {
        question: "Can email alerts be sent to multiple team members?",
        answer: "On Pro (up to 3 seats) and Agency plans (up to 15 seats), team members added to your organization can receive notification alerts.",
      },
      {
        question: "Do email alerts include links to public scan results?",
        answer: "Email alerts include secure authenticated deep links directly into your SiteSecura dashboard report where complete remediation details are displayed.",
      },
    ],
    relatedFeatureSlugs: ["automated-monitoring", "change-notifications", "security-health-timeline"],
    relatedToolRoute: "/tools/ssl-checker",
    relatedToolName: "SSL Certificate Checker",
  },

  "change-notifications": {
    id: "change-notifications",
    slug: "change-notifications",
    route: "/features/change-notifications",
    name: "Instant Change Notifications",
    category: "Automated Monitoring & Alerts",
    categorySlug: "monitoring",
    iconName: "Zap",
    seoTitle: "Website Security Change Notifications | SiteSecura",
    seoDescription: "Track website configuration changes between scheduled scans. Get emailed when security headers, DNS records, or SSL status change across audits.",
    eyebrow: "Scheduled Posture Drift Tracking",
    headline: "Detect Security Changes Between Consecutive Scans",
    tagline: "Pinpoint exact header deletions, DNS modifications, and cipher adjustments between consecutive scans.",
    summary:
      "SiteSecura Instant Change Notifications track and highlight configuration deltas between consecutive scans. Rather than sifting through pages of technical output, your engineering team receives precise alerts showing what was added, modified, or removed across your headers, DNS records, and SSL/TLS configuration.",
    problem: {
      title: "Why Website Security Drift Goes Unnoticed",
      description:
        "Modern CI/CD pipelines and infrastructure updates happen constantly. A change made by a third-party CDN, DNS provider, or developer can silently alter defensive controls without raising application alerts.",
      points: [
        {
          title: "Accidental Header Removal",
          text: "Updating an Nginx or Apache configuration to fix an unrelated issue often accidentally overrides previously established security header directives.",
        },
        {
          title: "Unrecorded DNS Adjustments",
          text: "A colleague updates MX records or adds a verification TXT record and accidentally truncates the SPF record string beyond 255 characters.",
        },
        {
          title: "CDN Default Resets",
          text: "Switching CDN settings or caching layers can reset HSTS max-age, strip Content-Security-Policy headers, or disable TLS 1.3.",
        },
      ],
    },
    solution: {
      title: "Automated Drift Detection & Alert Dispatch",
      description:
        "Our comparison engine evaluates consecutive completed scans to present a clear summary of what changed.",
      points: [
        {
          title: "Security Header & Finding Diffs",
          text: "Highlights specific header pass/fail regressions—such as a missing HSTS or Content-Security-Policy header—after a deploy.",
        },
        {
          title: "Immediate Post-Scan Alert Dispatch",
          text: "Dispatches email alerts right after daily (Pro/Agency) or weekly (Basic) scheduled scans complete and detect drift.",
        },
        {
          title: "Clear Attribution to Risk",
          text: "Translates detected changes directly into their impact on your 100-point deterministic security score.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Scan Completed & Parsed",
        description: "The scanner collects all HTTP response headers, SSL certificate attributes, and DNS zone records.",
      },
      {
        stepNumber: 2,
        title: "Delta Engine Comparison",
        description: "Our backend diffing engine compares the new scan tree with the most recent previous scan record for that domain.",
      },
      {
        stepNumber: 3,
        title: "Change Classification",
        description: "Changes are tagged as Positive (remediations), Neutral (informational updates), or Negative (newly introduced risks).",
      },
      {
        stepNumber: 4,
        title: "Immediate Notification",
        description: "Pro and Agency accounts receive an instant change dispatch outlining the exact delta and risk adjustment.",
      },
    ],
    benefits: [
      {
        title: "Verify Deployments Automatically",
        description: "Confirm that your latest production deploy included required security headers without running manual curl checks.",
        iconName: "CheckCircle2",
      },
      {
        title: "Identify Shadow Infrastructure Edits",
        description: "Catch changes made by junior team members or third-party contractors before they introduce security vulnerabilities.",
        iconName: "AlertTriangle",
      },
      {
        title: "Zero In on Specific Regressions",
        description: "Save hours of debugging by knowing the exact header or DNS record that caused a score decrease.",
        iconName: "Zap",
      },
      {
        title: "Historical Changelog",
        description: "Maintain a complete audit log of every defensive configuration shift across your website's lifecycle.",
        iconName: "Clock",
      },
    ],
    planAvailability: {
      free: false,
      basic: "Standard",
      pro: "Instant",
      agency: "Instant",
      recommendedPlan: "pro",
      notes: "Standard notification processing runs after weekly scans on Basic; daily post-scan change alerts are enabled on Pro and Agency tiers.",
    },
    technicalSpecs: [
      { label: "Diff Engine", value: "Structural JSON Delta Tree Comparison" },
      { label: "Inspected Vectors", value: "HTTP Headers, TLS Protocols, DNS RRsets, Cookies" },
      { label: "Dispatch Cadence", value: "Instantaneous post-scan completion (Pro & Agency)" },
      { label: "Classification", value: "Resolved Findings, Introduced Risks, Neutral Drift" },
    ],
    faqs: [
      {
        question: "How is this different from standard email alerts?",
        answer: "Standard email alerts notify you when overall scores drop or SSL certificates expire. Change notifications provide a granular, directive-by-directive diff showing exactly which header, DNS record, or cookie attribute changed.",
      },
      {
        question: "Will I get notified if I fix a security issue?",
        answer: "Yes! Change notifications celebrate positive improvements, highlighting resolved findings and the resulting score increase.",
      },
      {
        question: "Can I trigger a change detection check immediately after a release?",
        answer: "Yes. Pro and Agency subscribers can click 'Run Scan' immediately following a deployment to trigger an instant audit and delta evaluation.",
      },
      {
        question: "Does it alert on normal web server changes like Date headers?",
        answer: "No. Our comparison engine intelligently filters out dynamic, non-security headers such as Date, Age, X-Cache, and set-cookie timestamp tokens.",
      },
    ],
    relatedFeatureSlugs: ["automated-monitoring", "email-alerts", "scan-comparison"],
    relatedToolRoute: "/tools/security-headers-checker",
    relatedToolName: "Security Headers Checker",
  },

  "security-health-timeline": {
    id: "security-health-timeline",
    slug: "security-health-timeline",
    route: "/features/security-health-timeline",
    name: "Security Health Timeline",
    category: "Automated Monitoring & Alerts",
    categorySlug: "monitoring",
    iconName: "Clock",
    seoTitle: "Website Security Health Timeline & Trend Analytics | SiteSecura",
    seoDescription: "Track your website security score progression, historical scans, and remediation milestones over time. Visual security posture analytics.",
    eyebrow: "Historical Posture Analytics",
    headline: "Visual Security Health Timeline & Posture Analytics",
    tagline: "Track your website security score progression, remediation milestones, and long-term defensive posture.",
    summary:
      "The SiteSecura Security Health Timeline provides a visual, chronological record of your website's defensive posture. Track score increases as fixes are deployed, identify cyclical regressions, and demonstrate continuous security improvements to stakeholders and clients with up to 365 days of historical data retention.",
    problem: {
      title: "The Inability to Prove Security Improvement Over Time",
      description:
        "Point-in-time security scans provide a snapshot of today, but they fail to show how your website's posture has evolved, whether past issues remain fixed, or if security is trending in the right direction.",
      points: [
        {
          title: "No Record of Hard Work",
          text: "Developers spend days fixing CSP headers, TLS configurations, and DNS records, but have no historical chart to demonstrate progress to management.",
        },
        {
          title: "Recurring Vulnerabilities Go Unseen",
          text: "Without historical trendlines, teams fail to notice issues that repeatedly resurface after recurring software updates or deployments.",
        },
        {
          title: "Compliance Gaps",
          text: "Compliance auditors (SOC 2, ISO 27001, HIPAA) demand evidence that website security is continuously monitored and maintained over multi-month windows.",
        },
      ],
    },
    solution: {
      title: "Interactive, Longitudinal Security Scorecards",
      description:
        "SiteSecura graphs every scan event along a responsive, interactive timeline, mapping score progression, resolved vulnerabilities, and newly introduced risks.",
      points: [
        {
          title: "Clear Historical Trajectory",
          text: "View 30-day (Basic), 90-day (Pro), or 365-day (Agency) historical progression charts with exact score points and event markers.",
        },
        {
          title: "Clickable Scan Snapshots",
          text: "Click any date point on the timeline to inspect the complete audit scorecard and findings list captured at that exact moment.",
        },
        {
          title: "Audit-Ready Proof of Diligence",
          text: "Provide compliance teams, board members, or clients with verifiable graphical evidence of ongoing cybersecurity hygiene.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Data Point Recorded",
        description: "Every automated or manual scan records the overall score, category ratings, and specific findings into your historical archive.",
      },
      {
        stepNumber: 2,
        title: "Trend Graph Generated",
        description: "Our dashboard plots score fluctuations chronologically with visual milestones for critical remediations and score improvements.",
      },
      {
        stepNumber: 3,
        title: "Interactive Inspection",
        description: "Hover over any historical scan point to view top findings, date/time stamps, and comparative changes against previous runs.",
      },
      {
        stepNumber: 4,
        title: "Export & Report",
        description: "Incorporate timeline data and historical trend summaries into executive PDF reports for clients and leadership.",
      },
    ],
    benefits: [
      {
        title: "Demonstrate ROI to Leadership",
        description: "Visually showcase how your team raised the security score from 45 to 95 through deliberate, documented engineering fixes.",
        iconName: "CheckCircle2",
      },
      {
        title: "Simplify Compliance Auditing",
        description: "Export timestamped proof of continuous security monitoring to satisfy SOC 2 and cyber liability insurance requirements.",
        iconName: "Shield",
      },
      {
        title: "Spot Cyclical Regressions",
        description: "Identify configuration issues that happen predictably after monthly deployments or server patch cycles.",
        iconName: "Activity",
      },
      {
        title: "Retention Tailored to Your Tier",
        description: "Access 30 days on Basic, 90 days on Pro, and a full 365 days of immutable historical scan records on the Agency plan.",
        iconName: "Clock",
      },
    ],
    planAvailability: {
      free: "7 days (basic history)",
      basic: "30 days (basic trends)",
      pro: "90 days (advanced timeline)",
      agency: "365 days (advanced timeline)",
      recommendedPlan: "pro",
      notes: "Free accounts retain 7 days of recent scans. Basic provides 30 days of trends. Pro and Agency tiers unlock advanced interactive timelines with 90-day and 365-day retention.",
    },
    technicalSpecs: [
      { label: "Data Retention", value: "Free: 7d | Basic: 30d | Pro: 90d | Agency: 365d" },
      { label: "Data Granularity", value: "Per-scan timestamp, score, 5 category scores, finding count" },
      { label: "Visualization", value: "Interactive SVG timeline with milestone badges" },
      { label: "PDF Export", value: "Included in executive and white-label PDF audit reports" },
    ],
    faqs: [
      {
        question: "Can I retrieve scan details from 6 months ago on the Agency plan?",
        answer: "Yes. The Agency plan retains a full 365 days of historical scan data, allowing you to review and diff any scan conducted within the past calendar year.",
      },
      {
        question: "What happens to my historical data if I upgrade my plan?",
        answer: "When you upgrade from Basic to Pro or Agency, your history retention window expands immediately, allowing you to accumulate and view longer-term historical trends.",
      },
      {
        question: "Are deleted websites kept in the historical timeline?",
        answer: "If you remove a domain from your active monitoring dashboard, its historical scan data is permanently purged to ensure data hygiene and privacy.",
      },
      {
        question: "Can I export timeline data into a spreadsheet?",
        answer: "Yes. Agency subscribers can use the Bulk CSV Export feature to download historical score and finding data across their entire domain portfolio.",
      },
    ],
    relatedFeatureSlugs: ["automated-monitoring", "scan-comparison", "monthly-security-digest"],
    relatedToolRoute: "/tools/website-security-checker",
    relatedToolName: "Website Security Checker",
  },

  "scan-comparison": {
    id: "scan-comparison",
    slug: "scan-comparison",
    route: "/features/scan-comparison",
    name: "Compare Previous Scans",
    category: "Automated Monitoring & Alerts",
    categorySlug: "monitoring",
    iconName: "GitCompare",
    seoTitle: "Side-by-Side Website Scan Comparison & Diff | SiteSecura",
    seoDescription: "Compare any two website security scans side-by-side. Highlight resolved vulnerabilities, newly introduced risks, and configuration drift easily.",
    eyebrow: "Side-by-Side Diffing Engine",
    headline: "Compare Previous Scans & Validate Security Fixes Side-by-Side",
    tagline: "Easily contrast any two historical scans to verify that your security fixes worked without creating new issues.",
    summary:
      "SiteSecura Scan Comparison enables developers, agencies, and DevOps engineers to compare any two historical scans side-by-side. The diff engine highlights resolved issues in green, newly introduced risks in red, and unchanged items in neutral slate, giving you unambiguous proof that remediation efforts were successful.",
    problem: {
      title: "The Frustration of Manual Security Diffing",
      description:
        "When an engineer deploys a security patch or updates server configuration, verifying that the fix worked without introducing side effects requires tedious manual cross-referencing.",
      points: [
        {
          title: "Two Browser Tabs and Guesswork",
          text: "Developers open two separate reports in split windows, manually cross-checking dozens of headers, cookies, and ciphers to see what changed.",
        },
        {
          title: "Unintended Side Effects",
          text: "Tightening a Content Security Policy might fix an XSS issue but inadvertently break sub-resource integrity or restrict a necessary API endpoint.",
        },
        {
          title: "No Clear Sign-Off Record",
          text: "QA and security auditors lack an authoritative side-by-side verification artifact to sign off on security ticket completion.",
        },
      ],
    },
    solution: {
      title: "One-Click Side-by-Side Diagnostic Diff",
      description:
        "Select any two historical scans for a domain and generate an instantaneous structural diff showing score movement and finding status.",
      points: [
        {
          title: "Visual Color-Coded Diff",
          text: "Resolved findings appear with green checkmarks, newly introduced findings with red warning badges, and stable items in clean neutral rows.",
        },
        {
          title: "Score Delta Calculator",
          text: "Displays net score movement (e.g., +22 points from 68 to 90) alongside category-specific gains across SSL, headers, and DNS.",
        },
        {
          title: "Arbitrary Date Selection",
          text: "Compare today's scan against yesterday's deploy, or compare this quarter's audit against a baseline captured 6 months ago.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Select Domain & Scans",
        description: "In your dashboard, pick any website and choose two scan timestamps from the historical archive dropdown.",
      },
      {
        stepNumber: 2,
        title: "Execute Comparison",
        description: "Our diffing algorithm compares finding IDs, header directives, SSL cipher suites, and DNS records between both scans.",
      },
      {
        stepNumber: 3,
        title: "Review Classified Results",
        description: "Examine the three categorized panels: Resolved Issues (Fixed), New Issues (Regressions), and Unchanged Posture.",
      },
      {
        stepNumber: 4,
        title: "Export or Share",
        description: "Copy diff links or export the comparison summary to include in Jira tickets, pull requests, or client reports.",
      },
    ],
    benefits: [
      {
        title: "Instant Pull Request Validation",
        description: "Confirm that a staging or production deployment solved the targeted security tickets without introducing regressions.",
        iconName: "CheckCircle2",
      },
      {
        title: "Accelerate Security QA",
        description: "Eliminate manual cross-referencing and speed up QA sign-offs with an objective, automated diff scorecard.",
        iconName: "Zap",
      },
      {
        title: "Document Tangible Progress",
        description: "Show stakeholders and clients a clear visual comparison proving that their website security is measurably better.",
        iconName: "Shield",
      },
      {
        title: "Catch Unintended Regressions Early",
        description: "Quickly spot when a well-intentioned server patch inadvertently removed an essential security header.",
        iconName: "AlertTriangle",
      },
    ],
    planAvailability: {
      free: false,
      basic: false,
      pro: true,
      agency: true,
      recommendedPlan: "pro",
      notes: "Scan comparison is an advanced feature included on Pro and Agency plans, allowing cross-comparison across all retained historical scans.",
    },
    technicalSpecs: [
      { label: "Comparison Scope", value: "Full structural diff: Score, Category Ratings, Findings, Raw Headers" },
      { label: "Classification", value: "Fixed (+), Regressed (-), Persisting (=)" },
      { label: "Execution Time", value: "< 200ms instantaneous client/API generation" },
      { label: "Supported Tiers", value: "Pro (90-day archive) and Agency (365-day archive)" },
    ],
    faqs: [
      {
        question: "Can I compare scans taken weeks or months apart?",
        answer: "Yes! As long as both scans fall within your plan's historical retention window (90 days on Pro, 365 days on Agency), you can compare any two scans.",
      },
      {
        question: "Can I compare scans across two different domains?",
        answer: "No. Scan comparison is designed to measure configuration drift and remediation progress on the same website over time.",
      },
      {
        question: "Does the diff show raw header changes?",
        answer: "In addition to score deltas, Scan Comparison highlights which individual checks (SSL/TLS, HSTS, CSP, XFO, XCTO, Referrer-Policy, SPF/DMARC, and cookies) moved from pass to fail or resolved between the two selected scans.",
      },
      {
        question: "Is this feature available on the Free or Basic plan?",
        answer: "Scan comparison is unlocked on Pro and Agency plans. Basic users can upgrade to access scan diffing and extended 90-day retention.",
      },
    ],
    relatedFeatureSlugs: ["change-notifications", "security-health-timeline", "automated-monitoring"],
    relatedToolRoute: "/tools/website-security-checker",
    relatedToolName: "Website Security Checker",
  },

  "pdf-security-reports": {
    id: "pdf-security-reports",
    slug: "pdf-security-reports",
    route: "/features/pdf-security-reports",
    name: "Executive PDF Security Reports",
    category: "Reporting & White-Labeling",
    categorySlug: "reporting",
    iconName: "FileText",
    seoTitle: "Executive PDF Security Audit Reports | SiteSecura",
    seoDescription: "Generate professional, print-ready PDF website security audit reports. Complete with executive summaries, categorized scores, and remediation guides.",
    eyebrow: "Professional Reporting",
    headline: "Generate Executive-Grade PDF Security Audit Reports in Seconds",
    tagline: "Deliver comprehensive, beautifully formatted PDF audit reports for clients, stakeholders, and compliance auditors.",
    summary:
      "SiteSecura Executive PDF Security Reports transform complex technical inspection findings into polished, presentation-ready documents. Each report includes an executive summary, 100-point security scorecard, category breakdowns, technical evidence, and plain-English remediation guidance that both technical and non-technical stakeholders can easily understand.",
    problem: {
      title: "Raw Terminal Logs Don't Impress Executives or Clients",
      description:
        "Security engineers and agencies struggle to communicate website security risks because command-line output, raw JSON, and complex dashboards overwhelm clients and decision-makers.",
      points: [
        {
          title: "Technical Jargon Creates Confusion",
          text: "Clients don't understand raw TLS cipher names or CSP directives without clear context explaining the business risk.",
        },
        {
          title: "Hours Wasted Manually Formatting Reports",
          text: "Agency consultants spend 2 to 4 hours taking screenshots and copy-pasting tables into Word or PowerPoint to prepare client deliverables.",
        },
        {
          title: "Lack of Clear Remediation Action Items",
          text: "Many audit tools highlight security flaws without providing clear, plain-English steps on how to fix them.",
        },
      ],
    },
    solution: {
      title: "One-Click, Publication-Ready Security Audits",
      description:
        "Click 'Download PDF' and instantly receive a multi-page, publication-quality security document formatted with crisp vector typography, visual charts, and actionable guidance.",
      points: [
        {
          title: "Executive Summary & Letter Grade",
          text: "Prominently displays overall score, risk category, and key security highlights tailored for business decision-makers.",
        },
        {
          title: "Categorized 5-Pillar Scorecards",
          text: "Detailed technical breakdowns covering HTTPS/SSL, Security Headers, DNS/Email, Server Hygiene, and Cookie Security.",
        },
        {
          title: "Plain-English Remediation Roadmap",
          text: "Itemizes every identified issue with exact severity ratings, business impact explanations, and practical fix instructions.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Run or Select a Scan",
        description: "Perform an instant scan or select any historical scan record from your SiteSecura dashboard.",
      },
      {
        stepNumber: 2,
        title: "Click Generate PDF",
        description: "Our backend PDF rendering engine compiles the scorecard, evidence logs, and remediation instructions into a structured document.",
      },
      {
        stepNumber: 3,
        title: "Review & Distribute",
        description: "Download the PDF immediately to share via email, attach to compliance binders, or present during client review meetings.",
      },
      {
        stepNumber: 4,
        title: "White-Label Option",
        description: "Agency plan users can automatically replace SiteSecura branding with their own custom agency logo, colors, and footer.",
      },
    ],
    benefits: [
      {
        title: "Win More Client Retainers",
        description: "Present prospective clients with a professional security audit during discovery calls to demonstrate technical authority.",
        iconName: "CheckCircle2",
      },
      {
        title: "Save Hours of Manual Preparation",
        description: "Eliminate manual screenshotting and formatting—generate comprehensive, publication-ready reports in under 5 seconds.",
        iconName: "Zap",
      },
      {
        title: "Provide Clear Fix Instructions",
        description: "Equip your development team or client IT staff with plain-English remediation guidance and server code snippets.",
        iconName: "Shield",
      },
      {
        title: "Audit & Insurance Compliance",
        description: "Provide documented proof of security diligence for cyber insurance underwriting and annual compliance reviews.",
        iconName: "Lock",
      },
    ],
    planAvailability: {
      free: "Preview (Watermarked)",
      basic: "Full branded",
      pro: "Full branded",
      agency: "Custom white-label",
      recommendedPlan: "basic",
      notes: "Free accounts can download a watermarked preview report with top 3 findings. Basic and Pro plans include full branded SiteSecura PDF reports. Agency plans unlock complete white-label customization.",
    },
    technicalSpecs: [
      { label: "Document Format", value: "Vector PDF (Searchable text, crisp print-ready layouts)" },
      { label: "Page Length", value: "Typically 3 to 6 pages depending on domain finding volume" },
      { label: "Report Sections", value: "Executive Summary, 5-Pillar Breakdown, Technical Findings, Remediation Guide" },
      { label: "Generation Latency", value: "< 3 seconds via server-side asynchronous PDF generator" },
    ],
    faqs: [
      {
        question: "Can I add my agency logo to the PDF report?",
        answer: "Yes! On the Agency plan, you can enable custom white-label branding to replace SiteSecura logos and colors with your own company branding.",
      },
      {
        question: "What is included in the Free tier PDF report?",
        answer: "The Free plan provides a preview PDF report containing an executive summary, overall score, and the top 3 unredacted findings with a watermark.",
      },
      {
        question: "Can I download PDF reports for past scans?",
        answer: "Yes. You can generate and download a PDF report for any historical scan saved in your dashboard within your plan's retention period.",
      },
      {
        question: "Are the remediation steps in the PDF customized to my server?",
        answer: "Yes. Reports include practical configuration instructions and code snippets for common web servers like Nginx, Apache, and Cloudflare.",
      },
    ],
    relatedFeatureSlugs: ["white-label-branding", "monthly-security-digest", "verified-badge"],
    relatedToolRoute: "/tools/website-security-checker",
    relatedToolName: "Website Security Checker",
  },

  "verified-badge": {
    id: "verified-badge",
    slug: "verified-badge",
    route: "/features/verified-badge",
    name: "SiteSecura Verified Badge",
    category: "Reporting & White-Labeling",
    categorySlug: "reporting",
    iconName: "BadgeCheck",
    seoTitle: "SiteSecura Verified Security Trust Badge | SiteSecura",
    seoDescription: "Display a live, verified website security badge backed by your latest passing scan. Embeddable SVG trust badge verifying HTTPS posture and a 70+ score.",
    eyebrow: "Public Trust & Social Proof",
    headline: "Display the SiteSecura Verified Security Badge to Build Immediate Customer Trust",
    tagline: "Turn strong website security into a visible asset that shows visitors your latest verified score status.",
    summary:
      "The SiteSecura Verified Badge is an embeddable, live SVG trust seal for your website footer, checkout flow, or signup page. Backed by your latest completed audit, the badge shows customers and enterprise prospects that your website meets HTTPS encryption and a 70+ security score threshold.",
    problem: {
      title: "Visitor Hesitation & Distrust Cause Cart Abandonment",
      description:
        "With data breaches and phishing attacks dominating headlines, modern consumers and B2B buyers are increasingly cautious about entering payment details or sensitive data into unfamiliar websites.",
      points: [
        {
          title: "Checkout Hesitation",
          text: "Shoppers abandon carts when they question whether an online store is secure and legitimate.",
        },
        {
          title: "B2B Vendor Skepticism",
          text: "Enterprise procurement teams hesitate to engage with SaaS startups that cannot immediately demonstrate defensive security posture.",
        },
        {
          title: "Generic, Outdated Trust Seals",
          text: "Static, non-verifiable JPEG badges from defunct certificate authorities fail to inspire confidence among tech-savvy buyers.",
        },
      ],
    },
    solution: {
      title: "Dynamic, Token-Verified Security Status Seal",
      description:
        "The SiteSecura Verified Badge is a lightweight SVG badge driven by a unique server-issued token that reflects your latest completed passing scan.",
      points: [
        {
          title: "Live Posture Verification",
          text: "Dynamically connects to your latest passing scan status, ensuring that only actively secure domains can display the badge.",
        },
        {
          title: "Lightweight SVG Implementation",
          text: "Zero JavaScript dependencies and sub-2KB file weight ensures your site's Core Web Vitals and load times remain pristine.",
        },
        {
          title: "Clickable Verification Modal",
          text: "Visitors can click the badge to view a secure verification page validating your encryption strength and clean security record.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Achieve Passing Score",
        description: "Run an audit on your website and ensure it attains a passing security score (70+ or higher) with valid SSL.",
      },
      {
        stepNumber: 2,
        title: "Copy Embed Snippet",
        description: "From your dashboard, copy a single line of HTML or markdown code containing your unique domain verification token.",
      },
      {
        stepNumber: 3,
        title: "Paste into Website Footer",
        description: "Paste the snippet into your website footer, checkout sidebar, or contact page. Works with WordPress, Shopify, Next.js, and all HTML builders.",
      },
      {
        stepNumber: 4,
        title: "Automated Maintenance",
        description: "As your scheduled monitoring scans run, your badge status updates automatically without requiring code adjustments.",
      },
    ],
    benefits: [
      {
        title: "Boost E-Commerce Conversions",
        description: "Reduce checkout friction and cart abandonment by reassuring shoppers that transactions are encrypted and secure.",
        iconName: "CheckCircle2",
      },
      {
        title: "Accelerate B2B Sales Cycles",
        description: "Give prospective clients immediate confidence in your SaaS or agency's defensive security standards.",
        iconName: "Shield",
      },
      {
        title: "Zero Impact on Page Speed",
        description: "Ultra-fast SVG rendering with no external JavaScript libraries keeps your Google Lighthouse performance scores at 100%.",
        iconName: "Zap",
      },
      {
        title: "Turn Security into a Differentiator",
        description: "Transform your back-end security investments into a front-facing marketing advantage over competitors.",
        iconName: "BadgeCheck",
      },
    ],
    planAvailability: {
      free: false,
      basic: true,
      pro: true,
      agency: true,
      recommendedPlan: "basic",
      notes: "The Verified Badge is included on all paid plans (Basic, Pro, and Agency) for monitored domains that maintain a verified passing security score.",
    },
    technicalSpecs: [
      { label: "Badge Format", value: "Vector SVG with crisp dark and light mode themes" },
      { label: "Asset Size", value: "< 2.5 KB (Zero external JavaScript required)" },
      { label: "Eligibility Requirement", value: "Active paid plan + Verified security score >= 75 points" },
      { label: "Integration", value: "Standard HTML <a> and <img> embed or React component" },
    ],
    faqs: [
      {
        question: "What happens to the badge if my security score drops?",
        answer: "If a monitored domain experiences a score drop below 75 points or an expired SSL certificate, the badge displays a neutral verified status and prompts the site administrator to remediate the issue.",
      },
      {
        question: "Can someone steal my badge code and put it on their site?",
        answer: "No. The badge verification endpoint cryptographically validates HTTP referrers and domain matching, ensuring badges only render valid status on authorized domains.",
      },
      {
        question: "Does the badge slow down website load times?",
        answer: "Not at all. The badge is a pure SVG image served via high-speed global CDN edge caching. It contains zero client-side JavaScript tracking scripts.",
      },
      {
        question: "Is the badge available in both dark and light versions?",
        answer: "Yes. You can choose between dark charcoal, crisp white, and transparent background themes to match your website design.",
      },
    ],
    relatedFeatureSlugs: ["pdf-security-reports", "automated-monitoring", "white-label-branding"],
    relatedToolRoute: "/tools/website-security-checker",
    relatedToolName: "Website Security Checker",
  },

  "white-label-branding": {
    id: "white-label-branding",
    slug: "white-label-branding",
    route: "/features/white-label-branding",
    name: "White-Label Custom Branding",
    category: "Reporting & White-Labeling",
    categorySlug: "reporting",
    iconName: "Palette",
    seoTitle: "White-Label Security Reports & Agency Branding | SiteSecura",
    seoDescription: "Custom white-label security reports for agencies. Replace SiteSecura with your logo, brand colors, company name, and custom footer disclaimer.",
    eyebrow: "Agency Brand Ownership",
    headline: "Deliver Security Audits Under Your Own Agency Brand",
    tagline: "Replace all SiteSecura branding with your agency logo, primary color scheme, and custom company footer.",
    summary:
      "SiteSecura White-Label Custom Branding allows digital agencies, MSPs, and security consultants to deliver executive security reports fully branded as their own work. Upload your agency logo, select your primary brand hex color, and specify custom footer notices on all generated PDF audits to reinforce your agency's authority and prestige.",
    problem: {
      title: "Third-Party Branding Dilutes Agency Value",
      description:
        "When agencies present client audit deliverables bearing a third-party vendor's logo, clients often wonder why they are paying premium agency retainers for off-the-shelf software tools.",
      points: [
        {
          title: "Loss of Brand Equity",
          text: "Handing clients reports branded with another company's name trains clients to search for the tool themselves and cut out the agency.",
        },
        {
          title: "Inconsistent Deliverables",
          text: "A mismatched report design that clashes with your agency's design system creates an amateurish impression during client presentations.",
        },
        {
          title: "Expensive Enterprise Alternatives",
          text: "Traditional cybersecurity platforms charge thousands of dollars per month just to enable basic white-label report exports.",
        },
      ],
    },
    solution: {
      title: "Seamless, Complete Brand Integration",
      description:
        "With SiteSecura Agency, your brand takes center stage. Our PDF rendering engine dynamically injects your agency assets across every page.",
      points: [
        {
          title: "Custom Agency Logo",
          text: "Upload your high-resolution PNG or SVG logo to replace the SiteSecura emblem on report covers, headers, and scorecards.",
        },
        {
          title: "Custom Brand Hex Colors",
          text: "Set your primary and secondary brand colors; charts, accents, section dividers, and score rings render in your brand palette.",
        },
        {
          title: "Custom Company Footer & Disclaimer",
          text: "Include your agency name, support email, website URL, and custom legal disclaimers on every report footer.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Access Agency Settings",
        description: "Navigate to Organization Settings > White-Label in your SiteSecura Agency dashboard.",
      },
      {
        stepNumber: 2,
        title: "Upload Brand Assets",
        description: "Upload your agency logo (PNG, JPG, or SVG) and input your primary hex color code (e.g., #2563EB).",
      },
      {
        stepNumber: 3,
        title: "Configure Footer Notice",
        description: "Enter your agency name, contact details, and custom copyright or advisory disclaimer.",
      },
      {
        stepNumber: 4,
        title: "Generate Branded Reports",
        description: "Every subsequent PDF report export automatically compiles with your complete brand identity applied.",
      },
    ],
    benefits: [
      {
        title: "Reinforce Agency Authority",
        description: "Position your agency as a high-end web development and security powerhouse with bespoke client deliverables.",
        iconName: "Shield",
      },
      {
        title: "Justify Premium Retainer Fees",
        description: "Deliver monthly white-label security audits that prove ongoing value and prevent client churn on website care plans.",
        iconName: "CheckCircle2",
      },
      {
        title: "Zero Attribution to SiteSecura",
        description: "Every visible reference to SiteSecura is stripped from the document, protecting your agency relationship.",
        iconName: "Palette",
      },
      {
        title: "Instant Turnaround",
        description: "Configure your branding once, and generate fully customized client reports in seconds for up to 100 client websites.",
        iconName: "Zap",
      },
    ],
    planAvailability: {
      free: false,
      basic: false,
      pro: false,
      agency: "Full (Logo, Colors, Name, Footer)",
      recommendedPlan: "agency",
      notes: "White-label custom branding is exclusively available on the SiteSecura Agency plan, supporting up to 100 client domains and 15 team members.",
    },
    technicalSpecs: [
      { label: "Supported Logo Formats", value: "PNG, JPG, SVG (Transparent background recommended)" },
      { label: "Color Customization", value: "Primary brand hex code applied across charts, borders & accents" },
      { label: "Footer Disclaimer", value: "Customizable company name, contact URL, and legal copy" },
      { label: "Plan Requirement", value: "Agency Plan ($99/mo or ₹7,999/mo)" },
    ],
    faqs: [
      {
        question: "Can I set different logos for different client accounts?",
        answer: "The Agency plan provides global agency branding across all exported reports. If you need multi-tenant co-branding for sub-brands, our support team can assist with enterprise setups.",
      },
      {
        question: "Are SiteSecura copyright notices completely removed from white-label PDFs?",
        answer: "Yes. When white-label branding is active, all SiteSecura logos, URLs, and trademarks are replaced with your configured agency identity and footer notice.",
      },
      {
        question: "Is there an extra fee for white-label reports?",
        answer: "No. Full white-label customization is included at no additional cost as part of the standard Agency plan subscription.",
      },
      {
        question: "Can my team members generate white-label reports?",
        answer: "Yes. All 15 team seats included on the Agency plan can generate and export branded white-label PDF reports for any client website in your portfolio.",
      },
    ],
    relatedFeatureSlugs: ["pdf-security-reports", "client-portfolio-management", "bulk-csv-export"],
    relatedToolRoute: "/features/pdf-security-reports",
    relatedToolName: "Executive PDF Reports",
  },

  "ai-security-advisor": {
    id: "ai-security-advisor",
    slug: "ai-security-advisor",
    route: "/features/ai-security-advisor",
    name: "AI Security Advisor",
    category: "Reporting & White-Labeling",
    categorySlug: "reporting",
    iconName: "Sparkles",
    seoTitle: "AI Security Remediation Advisor | SiteSecura",
    seoDescription: "Get AI-powered website security remediation guidance. Tailored server snippets for Nginx, Apache, and Cloudflare to fix security findings fast.",
    eyebrow: "Intelligent Remediation Engine",
    headline: "AI-Powered Security Remediation & Tailored Server Guidance",
    tagline: "Transform security findings into exact, copy-paste server configuration snippets and developer action plans.",
    summary:
      "The SiteSecura AI Security Advisor helps website owners and engineering teams interpret scan findings safely. Backed by multi-provider AI orchestration (Groq and Google Gemini), the Advisor analyzes your domain's completed scan findings, detected tech stack, and sanitized header evidence to generate role-scoped explanations and configuration guidance for human review.",
    problem: {
      title: "Knowing What's Broken Isn't the Same as Knowing How to Fix It",
      description:
        "Standard security scanners dump dozens of confusing error codes on developers without providing actionable code snippets tailored to their specific web server or reverse proxy setup.",
      points: [
        {
          title: "Complex Directive Syntaxes",
          text: "Configuring a strict Content Security Policy (CSP) or DNSSEC record manually requires hours of reading RFC specifications and testing syntax.",
        },
        {
          title: "Server Stack Variations",
          text: "An HSTS snippet written for Nginx does not work on Apache or Cloudflare Workers; developers waste hours searching StackOverflow for compatible examples.",
        },
        {
          title: "Risk of Breaking Site Functionality",
          text: "Inexperienced developers fear tightening security headers because incorrect directives can block necessary fonts, images, or third-party analytics.",
        },
      ],
    },
    solution: {
      title: "Context-Aware Remediation Guidance",
      description:
        "The AI Security Advisor evaluates your scan findings in context, suggesting environment-appropriate configuration examples for team review or clearly noting when server confirmation is required.",
      points: [
        {
          title: "Stack-Aware Configuration Guidance",
          text: "Tailor guidance to detected or selected platforms—Nginx, Apache, Cloudflare, or generic stacks—grounded strictly in scan evidence.",
        },
        {
          title: "Plain-English Explanations",
          text: "Provides clear rationale explaining why each directive is necessary and how it prevents specific attack vectors like clickjacking or XSS.",
        },
        {
          title: "Safe Rollout Strategies",
          text: "Suggests staged deployment techniques (such as Content-Security-Policy-Report-Only) to test headers safely before strict enforcement.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Scan Identifies Finding",
        description: "Your domain audit highlights a missing or weak security control (e.g., missing Permissions-Policy or weak DMARC).",
      },
      {
        stepNumber: 2,
        title: "Click Ask AI Advisor",
        description: "Click the 'AI Fix Guide' button next to any finding on your dashboard report.",
      },
      {
        stepNumber: 3,
        title: "Select Web Server",
        description: "Choose your target web server or hosting platform from the quick-select menu (Nginx, Apache, Cloudflare, etc.).",
      },
      {
        stepNumber: 4,
        title: "Copy & Deploy Snippet",
        description: "Copy the tailored server block into your configuration file, reload your server, and click 'Re-Scan' to verify resolution.",
      },
    ],
    benefits: [
      {
        title: "Cut Remediation Time by 80%",
        description: "Stop searching developer forums for header syntax; get accurate, production-ready server blocks in seconds.",
        iconName: "Zap",
      },
      {
        title: "Prevent Accidental Site Breakage",
        description: "Follow AI-guided staging recommendations that let you test complex policies in report-only mode before full enforcement.",
        iconName: "Shield",
      },
      {
        title: "Level Up Junior Developers",
        description: "Empower non-security engineers to safely configure advanced defensive controls like HSTS preload and DNSSEC.",
        iconName: "CheckCircle2",
      },
      {
        title: "Generous Monthly Request Quotas",
        description: "Includes 100 AI remediation requests per month on Pro and 500 requests per month on the Agency tier.",
        iconName: "Sparkles",
      },
    ],
    planAvailability: {
      free: false,
      basic: false,
      pro: "Included (100 req/mo)",
      agency: "Included (500 req/mo)",
      recommendedPlan: "pro",
      notes: "The AI Security Advisor is included on Pro (100 requests/month) and Agency plans (500 requests/month). Not available on Free or Basic tiers.",
    },
    technicalSpecs: [
      { label: "AI Model Backbone", value: "Multi-provider orchestration (Groq & Google Gemini) with grounded prompts" },
      { label: "Supported Platforms", value: "Nginx, Apache, Cloudflare, Caddy, AWS CloudFront, IIS, Vercel, and stack-neutral guidance" },
      { label: "Monthly Quotas", value: "Pro: 100 requests/mo | Agency: 500 requests/mo" },
      { label: "Execution Mode", value: "Validated buffered generation with multi-provider failover" },
    ],
    faqs: [
      {
        question: "Does the AI Security Advisor execute code on my server?",
        answer: "Never. The AI Advisor generates text-based configuration snippets and instructions for you to review and paste into your own server configuration.",
      },
      {
        question: "What servers and cloud platforms are supported?",
        answer: "The Advisor generates configuration syntax for Nginx, Apache HTTP Server, Cloudflare Rules/Workers, Caddy, AWS CloudFront/S3, Microsoft IIS, and Vercel/Netlify headers.",
      },
      {
        question: "What happens if I exhaust my monthly AI requests?",
        answer: "You can continue viewing all standard manual remediation guides in your dashboard. Monthly AI request counters reset automatically at the beginning of each billing cycle.",
      },
      {
        question: "Is my website code or private data sent to the AI model?",
        answer: "No. The AI Advisor receives only public perimeter audit findings (such as missing HTTP headers and DNS records) along with your selected server platform. No private source code is ever shared.",
      },
    ],
    relatedFeatureSlugs: ["pdf-security-reports", "scan-comparison", "change-notifications"],
    relatedToolRoute: "/tools/security-headers-checker",
    relatedToolName: "Security Headers Checker",
  },

  "monthly-security-digest": {
    id: "monthly-security-digest",
    slug: "monthly-security-digest",
    route: "/features/monthly-security-digest",
    name: "Monthly Security Digest",
    category: "Reporting & White-Labeling",
    categorySlug: "reporting",
    iconName: "MailCheck",
    seoTitle: "Monthly Website Security Digest & Portfolio Summary | SiteSecura",
    seoDescription: "Automated monthly security summary emails for website owners and agencies. Portfolio averages, resolved issues, and upcoming SSL expirations.",
    eyebrow: "Automated Executive Summaries",
    headline: "Automated Monthly Security Digest for Your Domain Portfolio",
    tagline: "A concise monthly executive email summarizing security health, resolved risks, and upcoming SSL renewals.",
    summary:
      "The SiteSecura Security Digest delivers automated portfolio executive summaries directly to your inbox via scheduled recurring dispatches (weekly on Monday UTC in our current worker schedule). It aggregates portfolio-wide security scores, highlights newly resolved issues, and flags SSL certificates nearing expiration.",
    problem: {
      title: "Busy Stakeholders Don't Log In to Dashboards Every Day",
      description:
        "Executives, product managers, and agency founders have hundreds of tasks competing for their attention. Requiring daily or weekly dashboard logins ensures that security reporting falls through the cracks.",
      points: [
        {
          title: "Out of Sight, Out of Mind",
          text: "Without regular summaries, security issues fester unnoticed until an external customer or auditor complains.",
        },
        {
          title: "No Bird's-Eye View of Multiple Domains",
          text: "Managing 10 to 50 domains without a consolidated summary forces managers to click into each domain individually.",
        },
        {
          title: "Lack of Monthly Reporting for Retainer Clients",
          text: "Agencies struggle to compile monthly security status updates to demonstrate maintenance value to their retainer clients.",
        },
      ],
    },
    solution: {
      title: "Consolidated, Inbox-Ready Portfolio Intelligence",
      description:
        "Our scheduled background worker compiles your portfolio's latest completed scans into a clean, readable email digest (dispatched automatically on a recurring Monday schedule).",
      points: [
        {
          title: "Portfolio Health Score",
          text: "Displays your aggregate security score average across all active domains alongside month-over-month trajectory.",
        },
        {
          title: "Upcoming SSL Expirations",
          text: "Highlights all certificates expiring within the next 60 days to prevent domain downtime and last-minute panic.",
        },
        {
          title: "Remediation Leaderboard",
          text: "Shows how many vulnerabilities your engineering team resolved during the past calendar month.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Continuous Telemetry Collection",
        description: "Throughout the month, scheduled scans record score movements and finding resolutions across all monitored websites.",
      },
      {
        stepNumber: 2,
        title: "Scheduled Portfolio Aggregation",
        description: "On each scheduled digest window (currently Monday 08:00 UTC), our Celery beat worker compiles aggregate posture statistics for your organization.",
      },
      {
        stepNumber: 3,
        title: "Automated Email Generation",
        description: "A responsive, executive HTML email digest is generated and dispatched to your account email address.",
      },
      {
        stepNumber: 4,
        title: "One-Click Drilldown",
        description: "Deep links allow you to jump straight into any domain that requires attention or certificate renewal.",
      },
    ],
    benefits: [
      {
        title: "Executive Peace of Mind",
        description: "Gain complete confidence in your website portfolio's health with a quick 2-minute monthly read.",
        iconName: "Shield",
      },
      {
        title: "Prevent SSL Expiration Disasters",
        description: "Never miss an expiring certificate; your monthly digest flags upcoming renewals well in advance.",
        iconName: "Lock",
      },
      {
        title: "Demonstrate Care Plan Value",
        description: "Agencies can forward or share digest metrics with retainer clients to validate ongoing maintenance retainers.",
        iconName: "CheckCircle2",
      },
      {
        title: "Zero Effort Required",
        description: "Fully automated dispatch that runs reliably in the background without requiring manual compilation.",
        iconName: "Zap",
      },
    ],
    planAvailability: {
      free: false,
      basic: false,
      pro: true,
      agency: true,
      recommendedPlan: "pro",
      notes: "The Monthly Security Digest is automatically delivered to all subscribers on Pro (up to 10 domains) and Agency plans (up to 100 domains).",
    },
    technicalSpecs: [
      { label: "Dispatch Cadence", value: "1st day of every calendar month (00:00 UTC)" },
      { label: "Delivery Channel", value: "Transactional HTML Email (Direct to account owner & team)" },
      { label: "Aggregated Metrics", value: "Portfolio Avg Score, Net Score Delta, SSL Expirations, Fixed Findings" },
      { label: "Eligible Plans", value: "Pro and Agency accounts" },
    ],
    faqs: [
      {
        question: "Can I receive the monthly digest on multiple email addresses?",
        answer: "Yes. On Pro and Agency plans, all registered team members in your organization can receive the monthly security digest.",
      },
      {
        question: "Can I unsubscribe from the monthly digest?",
        answer: "Yes. You can manage notification preferences in your dashboard settings, choosing which email alerts and digests you receive.",
      },
      {
        question: "Does the digest include inactive or unmonitored domains?",
        answer: "No. The digest summarizes active monitored domains that have undergone regular scheduled background scans during the billing month.",
      },
      {
        question: "Can agencies white-label the monthly digest email?",
        answer: "Currently, white-label branding applies to generated PDF audit reports. Branded email dispatch is planned for a future release.",
      },
    ],
    relatedFeatureSlugs: ["automated-monitoring", "security-health-timeline", "pdf-security-reports"],
    relatedToolRoute: "/tools/ssl-checker",
    relatedToolName: "SSL Certificate Checker",
  },

  "bulk-website-import": {
    id: "bulk-website-import",
    slug: "bulk-website-import",
    route: "/features/bulk-website-import",
    name: "CSV Bulk Website Import",
    category: "Agency & Collaboration",
    categorySlug: "agency",
    iconName: "UploadCloud",
    seoTitle: "Bulk Website CSV Import for Agencies | SiteSecura",
    seoDescription: "Import dozens of client domains simultaneously via CSV spreadsheet. Provision automated security monitoring schedules and baseline scans in seconds.",
    eyebrow: "High-Volume Provisioning",
    headline: "Import Dozens of Websites in Seconds with CSV Bulk Onboarding",
    tagline: "Rapidly onboard client rosters and domain portfolios without tedious manual data entry.",
    summary:
      "SiteSecura CSV Bulk Website Import eliminates repetitive manual domain setup for agencies, MSPs, and enterprises managing multi-site portfolios. Upload a standard CSV spreadsheet to instantly provision monitoring schedules, baseline scans, and tagging across up to 100 domains simultaneously.",
    problem: {
      title: "Manual Domain Entry Slows Down Agency Onboarding",
      description:
        "When an agency signs a new retainer agreement or onboards an enterprise client with 20 to 100 subdomains, typing each URL into a dashboard one-by-one is an error-prone waste of valuable engineering time.",
      points: [
        {
          title: "Tedious Data Entry",
          text: "Adding 50 client websites manually takes over an hour of repetitive copying, pasting, and clicking.",
        },
        {
          title: "Typo and Formatting Errors",
          text: "Manual entry leads to mistyped hostnames, missing subdomains, and invalid protocols that skew audit accuracy.",
        },
        {
          title: "Delayed Time to Value",
          text: "Agencies delay client security audits because setting up initial monitoring takes too much administrative overhead.",
        },
      ],
    },
    solution: {
      title: "Instant One-Click Spreadsheet Ingestion",
      description:
        "Upload a simple CSV containing domain names and client tags. Our ingestion engine parses, validates, and provisions each site in seconds.",
      points: [
        {
          title: "Flexible Column Mapping",
          text: "Supports standard CSV formats with domain, client name, and optional tag columns for seamless organization.",
        },
        {
          title: "Automatic FQDN Validation",
          text: "Sanitizes URLs, strips http/https prefixes, cleans trailing slashes, and verifies valid DNS syntax automatically.",
        },
        {
          title: "Parallel Baseline Scans",
          text: "Queues initial scans across distributed workers so your entire portfolio is audited and scored within minutes.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Download Sample CSV",
        description: "Grab our simple 2-column CSV template (Domain, Client Name) from your dashboard import drawer.",
      },
      {
        stepNumber: 2,
        title: "Upload Domain List",
        description: "Drag and drop your spreadsheet into the importer. The engine validates domain formats in real time.",
      },
      {
        stepNumber: 3,
        title: "Review & Confirm",
        description: "Preview imported domains, confirm quota availability against your plan limits, and click 'Confirm Import'.",
      },
      {
        stepNumber: 4,
        title: "Instant Portfolio Activation",
        description: "All imported domains are provisioned with automated monitoring schedules and queued for immediate baseline scans.",
      },
    ],
    benefits: [
      {
        title: "Onboard 50 Sites in 30 Seconds",
        description: "Dramatically accelerate client onboarding and deliver initial security audits on day one of a new engagement.",
        iconName: "Zap",
      },
      {
        title: "Eliminate Human Error",
        description: "Automated domain sanitation prevents broken links and ensures consistent domain normalization across your dashboard.",
        iconName: "CheckCircle2",
      },
      {
        title: "Scale Agency Retainers",
        description: "Confidently take on enterprise clients with large web portfolios knowing setup overhead is virtually zero.",
        iconName: "UploadCloud",
      },
      {
        title: "Immediate Portfolio Scorecards",
        description: "Generate instant baseline security scores across your entire client base with parallel Celery worker execution.",
        iconName: "Shield",
      },
    ],
    planAvailability: {
      free: false,
      basic: false,
      pro: true,
      agency: true,
      recommendedPlan: "agency",
      notes: "Bulk CSV import is supported on Pro (up to 10 monitored sites) and Agency tiers (up to 100 monitored sites). Not available on Free or Basic.",
    },
    technicalSpecs: [
      { label: "Supported File Format", value: ".csv (Comma-Separated Values, UTF-8)" },
      { label: "Max Import Batch", value: "Up to 10 sites on Pro, up to 100 sites on Agency" },
      { label: "Validation Engine", value: "RFC 1035 Domain Syntax + DNS A/AAAA Resolution Pre-Check" },
      { label: "Parallel Queueing", value: "Batched via Celery worker pools with rate-limit dampening" },
    ],
    faqs: [
      {
        question: "What columns are required in the import CSV?",
        answer: "Only the 'domain' column is mandatory. You can optionally include 'client_name' or 'folder' columns to automatically organize sites into folders.",
      },
      {
        question: "Does the importer support full URLs like https://example.com/blog?",
        answer: "Yes! Our parser automatically cleans incoming URLs, extracting the canonical fully qualified domain name (example.com).",
      },
      {
        question: "What happens if I try to import more domains than my plan allows?",
        answer: "The importer alerts you if your upload exceeds your remaining quota (e.g., 10 for Pro, 100 for Agency) and lets you choose which domains to activate.",
      },
      {
        question: "Can I run bulk imports multiple times?",
        answer: "Yes. You can upload new CSV batches anytime as you acquire new clients, up to your total plan domain limit.",
      },
    ],
    relatedFeatureSlugs: ["bulk-csv-export", "client-portfolio-management", "agency-support"],
    relatedToolRoute: "/solutions/agencies",
    relatedToolName: "Solutions for Agencies",
  },

  "bulk-csv-export": {
    id: "bulk-csv-export",
    slug: "bulk-csv-export",
    route: "/features/bulk-csv-export",
    name: "Bulk CSV Export",
    category: "Agency & Collaboration",
    categorySlug: "agency",
    iconName: "DownloadCloud",
    seoTitle: "Bulk Website Security CSV Export for Agencies | SiteSecura",
    seoDescription: "Export security scores, finding tallies, and SSL expiration dates across all client domains to CSV spreadsheet format for client reporting and invoicing.",
    eyebrow: "Data Portability & Analytics",
    headline: "Export Comprehensive Portfolio Security Data to CSV",
    tagline: "Download complete security telemetry across all client domains for custom spreadsheets, billing, and reporting.",
    summary:
      "SiteSecura Bulk CSV Export empowers agencies and security teams to export raw audit data across their entire domain portfolio with a single click. Download spreadsheet-ready CSV files containing domain names, overall scores, grade tiers, individual category ratings, SSL expiration dates, and finding counts to feed custom BI dashboards or client billing systems.",
    problem: {
      title: "Data Silos Hinder Custom Client Reporting and Invoicing",
      description:
        "Many security platforms lock your audit data inside proprietary dashboards, making it impossible to perform custom cross-domain analysis, merge metrics with billing systems, or feed internal data warehouses.",
      points: [
        {
          title: "Manual Copy-Pasting into Spreadsheets",
          text: "Agency account managers spend days manually transferring scores from individual dashboards into client summary spreadsheets.",
        },
        {
          title: "Inability to Perform Portfolio-Wide Analysis",
          text: "Identifying which clients have expiring SSL certificates or which servers are missing CSP requires opening every site one-by-one.",
        },
        {
          title: "Vendor Lock-In",
          text: "Platforms that restrict data export prevent agencies from integrating security metrics into existing client portals and ticketing systems.",
        },
      ],
    },
    solution: {
      title: "One-Click, Clean Spreadsheet Export",
      description:
        "Download complete portfolio audit data formatted in standard, UTF-8 CSV ready for immediate analysis in Excel, Google Sheets, or PowerBI.",
      points: [
        {
          title: "Comprehensive Column Schema",
          text: "Includes domain, client tag, overall score, grade, category scores (SSL, Headers, DNS, Hygiene, Cookies), SSL expiry date, and finding counts.",
        },
        {
          title: "Always Up-to-Date",
          text: "Reflects the latest completed scan data across every active domain in your dashboard.",
        },
        {
          title: "Zero API Complexity Required",
          text: "Instantly export clean tabular data without needing to write custom API scripts or maintain webhook integrations.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Open Portfolio Dashboard",
        description: "Navigate to your main websites dashboard where all monitored client domains are listed.",
      },
      {
        stepNumber: 2,
        title: "Click Export CSV",
        description: "Click the 'Export to CSV' button located in the dashboard utility toolbar.",
      },
      {
        stepNumber: 3,
        title: "Filter by Folder or Date (Optional)",
        description: "Choose to export your entire portfolio or filter by a specific client folder or date range.",
      },
      {
        stepNumber: 4,
        title: "Instant Download",
        description: "Receive a lightweight, clean CSV spreadsheet ready to open in Microsoft Excel, Google Sheets, or Apple Numbers.",
      },
    ],
    benefits: [
      {
        title: "Streamline Monthly Client Invoicing",
        description: "Attach clear, tabular proof of security maintenance to monthly client care plan invoices.",
        iconName: "CheckCircle2",
      },
      {
        title: "Feed Custom Internal BI Dashboards",
        description: "Easily ingest SiteSecura security scores into your agency's Google Looker Studio, Tableau, or PowerBI reports.",
        iconName: "DownloadCloud",
      },
      {
        title: "Identify At-Risk Domains at a Glance",
        description: "Sort by score or SSL expiration in Excel to instantly identify which client websites need immediate attention.",
        iconName: "AlertTriangle",
      },
      {
        title: "Complete Data Ownership",
        description: "Maintain your own independent historical archives of client security postures for long-term record-keeping.",
        iconName: "Shield",
      },
    ],
    planAvailability: {
      free: false,
      basic: false,
      pro: false,
      agency: true,
      recommendedPlan: "agency",
      notes: "Bulk multi-domain CSV export is exclusively available on the Agency plan. Single scan JSON export is available to paid subscribers.",
    },
    technicalSpecs: [
      { label: "File Format", value: "RFC 4180 Standard CSV (Comma-Separated, UTF-8 encoded)" },
      { label: "Included Fields", value: "Domain, Score, Grade, SSL Expiry, Headers Score, DNS Score, Total Findings" },
      { label: "Max Export Rows", value: "All active domains in your portfolio (up to 100 on Agency)" },
      { label: "Compatibility", value: "Microsoft Excel, Google Sheets, Notion, Airtable, PowerBI, Tableau" },
    ],
    faqs: [
      {
        question: "Can I export only a specific client's websites?",
        answer: "Yes. If you organize websites into client folders, you can filter your dashboard by that client folder before clicking export.",
      },
      {
        question: "Does the CSV export contain raw HTTP header values?",
        answer: "The portfolio CSV export focuses on executive metrics, scores, and finding tallies. Detailed raw header dumps are accessible via individual scan JSON exports.",
      },
      {
        question: "Can I automate this export via an API?",
        answer: "Yes. Enterprise and Agency users can query our REST API endpoints to retrieve JSON and CSV telemetry programmatically.",
      },
      {
        question: "Is there a limit on how many times I can export data?",
        answer: "No. Agency plan subscribers can export portfolio CSV files as frequently as needed with no rate limit penalties.",
      },
    ],
    relatedFeatureSlugs: ["bulk-website-import", "client-portfolio-management", "white-label-branding"],
    relatedToolRoute: "/solutions/agencies",
    relatedToolName: "Solutions for Agencies",
  },

  "client-portfolio-management": {
    id: "client-portfolio-management",
    slug: "client-portfolio-management",
    route: "/features/client-portfolio-management",
    name: "Client Grouping & Portfolio Folders",
    category: "Agency & Collaboration",
    categorySlug: "agency",
    iconName: "FolderKanban",
    seoTitle: "Client Portfolio Management & Website Grouping | SiteSecura",
    seoDescription: "Organize client websites into custom folders and color-coded tags. Manage up to 100 client domains with multi-user agency team collaboration.",
    eyebrow: "Multi-Tenant Organization",
    headline: "Organize Client Websites with Folders, Tags & Custom Groups",
    tagline: "Group up to 100 client domains into tidy folders, client accounts, and care plan tiers for effortless management.",
    summary:
      "SiteSecura Client Grouping & Portfolio Folders provide digital agencies and IT departments with a structured, multi-tenant workspace. Organize up to 100 client websites into dedicated client folders, assign tags (such as 'E-Commerce', 'Retainer Tier 1', or 'Staging'), and manage permissions across 15 team members without cross-client clutter.",
    problem: {
      title: "Managing Dozens of Client Sites in a Flat List is Chaotic",
      description:
        "As an agency grows past 10 websites, managing client properties in an unorganized flat list leads to confusion, missed renewals, and accidental report mix-ups.",
      points: [
        {
          title: "Cluttered Flat Dashboards",
          text: "Scrolling through 50 uncategorized domains to find one specific client website is frustrating and time-consuming.",
        },
        {
          title: "Accidental Client Report Mix-Ups",
          text: "Without clear client groupings, team members risk generating or emailing audits to the wrong client stakeholders.",
        },
        {
          title: "Difficulty Tracking Care Plan Tiers",
          text: "Agencies struggle to distinguish premium maintenance clients from basic hosting clients without visual segmentation.",
        },
      ],
    },
    solution: {
      title: "Structured, Hierarchical Portfolio Architecture",
      description:
        "Group websites by client company, project stage, or service level with intuitive folder navigation and color-coded tags.",
      points: [
        {
          title: "Dedicated Client Folders",
          text: "Create a distinct folder for each client account containing their production domain, subdomains, and staging environments.",
        },
        {
          title: "Flexible Color-Coded Tags",
          text: "Tag domains by retainer tier, technology stack (WordPress, Shopify, Next.js), or hosting provider for fast filtering.",
        },
        {
          title: "Client-Specific Aggregate Scores",
          text: "View an average security score for each client folder to quickly assess overall account risk.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Create Client Folder",
        description: "From your dashboard, click 'New Folder' and enter your client's business name (e.g., 'Acme Corp').",
      },
      {
        stepNumber: 2,
        title: "Assign Domains",
        description: "Add new websites directly to the folder or drag existing monitored domains into the new client workspace.",
      },
      {
        stepNumber: 3,
        title: "Apply Custom Tags",
        description: "Attach labels like 'E-Commerce', 'Monthly Retainer', or 'Staging' for granular search and filtering.",
      },
      {
        stepNumber: 4,
        title: "Generate Client-Specific Audits",
        description: "Export consolidated reports or CSVs filtered specifically for that client account.",
      },
    ],
    benefits: [
      {
        title: "Streamline Agency Workflows",
        description: "Keep account managers, developers, and QA engineers focused on the right client domains without visual clutter.",
        iconName: "FolderKanban",
      },
      {
        title: "Scale to 100 Domains Cleanly",
        description: "Manage large multi-brand clients and complex website networks with effortless hierarchical navigation.",
        iconName: "CheckCircle2",
      },
      {
        title: "Fast Filtering & Search",
        description: "Instantly locate any domain using multi-tag filters, search keywords, or folder hierarchies.",
        iconName: "Zap",
      },
      {
        title: "Role-Based Team Collaboration",
        description: "Collaborate seamlessly across up to 15 team seats included on the SiteSecura Agency plan.",
        iconName: "Shield",
      },
    ],
    planAvailability: {
      free: false,
      basic: false,
      pro: false,
      agency: true,
      recommendedPlan: "agency",
      notes: "Client folders and portfolio grouping are exclusively available on the Agency plan, designed for organizations managing up to 100 client domains with 15 team seats.",
    },
    technicalSpecs: [
      { label: "Maximum Monitored Domains", value: "Up to 100 websites" },
      { label: "Folder Capacity", value: "Unlimited client folders & sub-groupings" },
      { label: "Tagging Engine", value: "Custom colored labels with multi-tag boolean filtering" },
      { label: "Team Seats", value: "Up to 15 team member logins included" },
    ],
    faqs: [
      {
        question: "Can I move a website from one folder to another?",
        answer: "Yes. You can reassign domains between folders at any time from your dashboard without losing any historical scan data.",
      },
      {
        question: "Can clients log in to view only their own folder?",
        answer: "The Agency plan includes 15 internal team member logins. For client delivery, agencies typically generate white-label PDF reports or export CSV summaries.",
      },
      {
        question: "How many folders can I create on the Agency plan?",
        answer: "There is no limit on the number of client folders you can create within your 100 monitored website allowance.",
      },
      {
        question: "Can a single website belong to multiple tags?",
        answer: "Yes. Domains can have multiple tags (e.g., 'WordPress', 'VIP Client', 'WooCommerce') for flexible cross-category filtering.",
      },
    ],
    relatedFeatureSlugs: ["white-label-branding", "bulk-website-import", "agency-support"],
    relatedToolRoute: "/solutions/agencies",
    relatedToolName: "Solutions for Agencies",
  },

  "agency-support": {
    id: "agency-support",
    slug: "agency-support",
    route: "/features/agency-support",
    name: "Dedicated Agency Support",
    category: "Agency & Collaboration",
    categorySlug: "agency",
    iconName: "Headphones",
    seoTitle: "Dedicated Agency Priority Support | SiteSecura",
    seoDescription: "Direct priority email support for digital agencies and enterprises. Expert assistance with complex header setups, DNS policies, and white-labeling.",
    eyebrow: "White-Glove Technical Partnership",
    headline: "Dedicated Priority Support from Cybersecurity Engineers",
    tagline: "Direct access to experienced technical engineers who understand complex web infrastructure and agency deadlines.",
    summary:
      "SiteSecura Dedicated Agency Support provides high-volume agencies with expedited, personalized technical assistance. When you have questions regarding strict Content Security Policy directives, complex multi-tenant DNSSEC configurations, or white-label PDF setup, our senior cybersecurity engineers are available to troubleshoot and resolve issues quickly.",
    problem: {
      title: "Generic Support Bots Don't Understand Complex Web Infrastructure",
      description:
        "When an agency is under a tight client deadline to launch a website or resolve a critical security finding, waiting 48 hours for an unhelpful automated chatbot response is unacceptable.",
      points: [
        {
          title: "Slow Ticket Turnarounds",
          text: "Standard SaaS support queues take days to respond, stalling agency deployments and client sign-offs.",
        },
        {
          title: "Superficial Answers from Non-Technical Staff",
          text: "First-tier support agents often lack deep knowledge of TLS handshake ciphers, DMARC alignment, or CSP frame-ancestors.",
        },
        {
          title: "No Accountability for Client Deadlines",
          text: "Off-the-shelf tools treat an agency managing 100 client businesses the same as an individual hobbyist scanner.",
        },
      ],
    },
    solution: {
      title: "Expedited Routing to Senior Security Engineers",
      description:
        "Agency plan tickets bypass general customer queues and route directly to senior engineers with deep networking and cybersecurity expertise.",
      points: [
        {
          title: "Fast-Track Priority SLA",
          text: "Agency inquiries receive priority queue status with rapid response times during business hours.",
        },
        {
          title: "Direct Technical Guidance",
          text: "Get assistance from engineers who understand Nginx, Apache, Cloudflare, and complex DNS policy architectures.",
        },
        {
          title: "White-Label Setup Assistance",
          text: "Hands-on help configuring custom logos, color palettes, and custom disclaimers for your client reports.",
        },
      ],
    },
    howItWorks: [
      {
        stepNumber: 1,
        title: "Submit Support Request",
        description: "Submit a ticket via your dashboard support drawer or dedicated agency email address.",
      },
      {
        stepNumber: 2,
        title: "Priority Tagging & Routing",
        description: "Our routing system recognizes your Agency plan badge and places your ticket at the top of the technical engineering queue.",
      },
      {
        stepNumber: 3,
        title: "Engineer Diagnosis",
        description: "A senior security engineer reviews your domain telemetry, reproduces findings, and diagnoses configuration roadblocks.",
      },
      {
        stepNumber: 4,
        title: "Direct Solution & Follow-Through",
        description: "Receive exact configuration recommendations, server snippets, or report guidance to resolve your client's issue.",
      },
    ],
    benefits: [
      {
        title: "Meet Demanding Client Deadlines",
        description: "Never let a technical security roadblock hold up a major client website launch or retainer renewal.",
        iconName: "Zap",
      },
      {
        title: "Access Deep Security Expertise",
        description: "Treat our engineering team as an extension of your agency's in-house technical department.",
        iconName: "Shield",
      },
      {
        title: "Flawless White-Label Deliverables",
        description: "Ensure your custom branding, logos, and executive PDF reports look pixel-perfect for important client pitches.",
        iconName: "CheckCircle2",
      },
      {
        title: "Proactive Partnership",
        description: "Receive guidance on emerging web security standards, new browser policies, and compliance best practices.",
        iconName: "Headphones",
      },
    ],
    planAvailability: {
      free: "Community",
      basic: "Standard email",
      pro: "Priority email",
      agency: "Dedicated email support",
      recommendedPlan: "agency",
      notes: "Free tier users have access to documentation and community guides. Basic includes standard email support. Pro receives priority email. Agency includes dedicated priority email support with fast-track SLA.",
    },
    technicalSpecs: [
      { label: "Support Channels", value: "Dedicated Agency Email Queue + Dashboard Ticket Drawer" },
      { label: "Response SLA Target", value: "Priority response within standard business hours" },
      { label: "Staffing", value: "Senior Web Security & DevOps Engineers" },
      { label: "Covered Topics", value: "CSP syntax, TLS/SSL configuration, DNSSEC, DMARC/SPF, White-Labeling" },
    ],
    faqs: [
      {
        question: "How do I access dedicated agency support?",
        answer: "When logged into an Agency account, all support submissions through your dashboard are automatically marked with priority routing and delivered to our senior technical team.",
      },
      {
        question: "Can you help me write a Content Security Policy for my client?",
        answer: "Yes! Our engineers can review your domain findings and provide advice on crafting balanced, non-breaking CSP headers.",
      },
      {
        question: "Can my team members contact support directly?",
        answer: "Yes. Any of the 15 authorized team member seats on your Agency account can submit support inquiries on behalf of your agency.",
      },
      {
        question: "Is telephone support included?",
        answer: "Dedicated Agency support is delivered via expedited direct email and dashboard ticketing to ensure all code snippets, domain telemetry, and server configs are documented with precision.",
      },
    ],
    relatedFeatureSlugs: ["white-label-branding", "client-portfolio-management", "bulk-website-import"],
    relatedToolRoute: "/contact",
    relatedToolName: "Contact SiteSecura",
  },
};

export const FEATURE_CATEGORIES = [
  {
    title: "Automated Monitoring & Alerts",
    slug: "monitoring",
    description: "Continuous passive security surveillance, proactive email notifications, and automated regression detection.",
    featureSlugs: [
      "automated-monitoring",
      "email-alerts",
      "change-notifications",
      "security-health-timeline",
      "scan-comparison",
    ],
  },
  {
    title: "Reporting & White-Labeling",
    slug: "reporting",
    description: "Executive PDF security audits, embeddable verified trust badges, custom agency branding, and AI-assisted remediation.",
    featureSlugs: [
      "pdf-security-reports",
      "verified-badge",
      "white-label-branding",
      "ai-security-advisor",
      "monthly-security-digest",
    ],
  },
  {
    title: "Agency & Collaboration",
    slug: "agency",
    description: "Multi-tenant portfolio folders, bulk CSV onboarding and export, team seats, and dedicated priority support.",
    featureSlugs: [
      "bulk-website-import",
      "bulk-csv-export",
      "client-portfolio-management",
      "agency-support",
    ],
  },
];

// Helper to look up feature slug by pricing table name
export const FEATURE_SLUG_BY_NAME: Record<string, string> = {
  "Automated background monitoring": "automated-monitoring",
  "Email alerts": "email-alerts",
  "Instant change notifications": "change-notifications",
  "Security Health Timeline": "security-health-timeline",
  "Compare previous scans": "scan-comparison",
  "Executive PDF security reports": "pdf-security-reports",
  "SiteSecura Verified Badge": "verified-badge",
  "White-label custom branding": "white-label-branding",
  "AI Security Advisor": "ai-security-advisor",
  "Monthly security digest": "monthly-security-digest",
  "CSV bulk website import": "bulk-website-import",
  "Bulk CSV export": "bulk-csv-export",
  "Client grouping & portfolio folders": "client-portfolio-management",
  "Dedicated agency support": "agency-support",
};

export interface FeatureRelatedResource {
  title: string;
  href: string;
  categoryLabel: string;
  description: string;
}

/**
 * Curated cross-cluster resources linking each feature page to relevant documentation,
 * educational guides, audience solutions, and trust/status pages.
 */
export const FEATURE_RELATED_RESOURCES: Record<string, FeatureRelatedResource[]> = {
  "automated-monitoring": [
    {
      title: "Scheduled Scans & Regression Alerts Docs",
      href: "/docs/monitoring/scheduled-scans-and-alerts",
      categoryLabel: "Documentation",
      description: "Learn how recurring checks detect SSL expiry, header drops, and DNS changes.",
    },
    {
      title: "How to Check Your Website Security",
      href: "/blog/how-to-check-your-website-security",
      categoryLabel: "Security Guide",
      description: "Combine one-time security checks with continuous weekly or daily monitoring.",
    },
    {
      title: "Solutions for Small Businesses",
      href: "/solutions/small-businesses",
      categoryLabel: "Solution",
      description: "Keep business websites monitored without manual spreadsheets or reminders.",
    },
  ],
  "email-alerts": [
    {
      title: "Scheduled Scans & Alerts Documentation",
      href: "/docs/monitoring/scheduled-scans-and-alerts",
      categoryLabel: "Documentation",
      description: "Configure alert triggers for certificate renewals and score drops.",
    },
    {
      title: "SSL Certificate Errors Explained",
      href: "/blog/ssl-certificate-errors-explained-causes-and-fixes",
      categoryLabel: "SSL/TLS Guide",
      description: "See why early expiration warnings prevent browser outage screens.",
    },
    {
      title: "Solutions for E-Commerce",
      href: "/solutions/ecommerce",
      categoryLabel: "Solution",
      description: "Protect checkout uptime and customer trust with proactive notifications.",
    },
  ],
  "change-notifications": [
    {
      title: "Defensive HTTP Security Headers Docs",
      href: "/docs/security-checks/http-security-headers",
      categoryLabel: "Documentation",
      description: "Review which header directives trigger security score changes on deploy drift.",
    },
    {
      title: "How to Configure HSTS Without Breaking Subdomains",
      href: "/blog/how-to-configure-hsts-without-breaking-subdomains",
      categoryLabel: "Headers Guide",
      description: "Catch accidental header removals or misconfigured CDN rollouts early.",
    },
    {
      title: "Solutions for Developers & DevOps",
      href: "/solutions/developers",
      categoryLabel: "Solution",
      description: "Monitor production configurations continuously alongside release pipelines.",
    },
  ],
  "security-health-timeline": [
    {
      title: "Understanding SiteSecura Security Scores",
      href: "/docs/getting-started/understanding-security-scores",
      categoryLabel: "Documentation",
      description: "See how category weights map to your historical 0–100 security trajectory.",
    },
    {
      title: "How to Check Your Website Security",
      href: "/blog/how-to-check-your-website-security",
      categoryLabel: "Audit Guide",
      description: "Track remediation progress step by step across TLS, headers, and DNS.",
    },
    {
      title: "Solutions for SaaS Startups",
      href: "/solutions/saas-startups",
      categoryLabel: "Solution",
      description: "Maintain ongoing security posture evidence across growth and vendor reviews.",
    },
  ],
  "scan-comparison": [
    {
      title: "Running Your First Website Security Scan",
      href: "/docs/getting-started/first-security-scan",
      categoryLabel: "Documentation",
      description: "Compare baseline scans cleanly against post-remediation re-scans.",
    },
    {
      title: "What Are Security Headers and Why Do They Matter?",
      href: "/blog/what-are-security-headers-and-why-they-matter",
      categoryLabel: "Headers Guide",
      description: "Verify newly added security headers cleanly improve your posture breakdown.",
    },
    {
      title: "Solutions for Developers & DevOps",
      href: "/solutions/developers",
      categoryLabel: "Solution",
      description: "Diff staging and production external security configurations after deploys.",
    },
  ],
  "pdf-security-reports": [
    {
      title: "Agency White-Labeling & PDF Reports Docs",
      href: "/docs/agency/team-roles-and-whitelabeling",
      categoryLabel: "Documentation",
      description: "Generate structured stakeholder PDFs from external scan snapshots.",
    },
    {
      title: "What Is Website Security? Beginner's Guide",
      href: "/blog/what-is-website-security-beginners-guide",
      categoryLabel: "Foundational Guide",
      description: "Share plain-English explanations alongside executive scorecards.",
    },
    {
      title: "Solutions for Digital Agencies",
      href: "/solutions/agencies",
      categoryLabel: "Solution",
      description: "Deliver repeatable client security summaries for monthly retainers.",
    },
  ],
  "verified-badge": [
    {
      title: "SiteSecura Security & Data Protection",
      href: "/security",
      categoryLabel: "Methodology",
      description: "Review how passive verification criteria uphold integrity on public seals.",
    },
    {
      title: "Solutions for Small Businesses",
      href: "/solutions/small-businesses",
      categoryLabel: "Solution",
      description: "Display visible website security reassurance to prospective buyers.",
    },
    {
      title: "Solutions for E-Commerce",
      href: "/solutions/ecommerce",
      categoryLabel: "Solution",
      description: "Reinforce storefront and checkout trust alongside strong SSL/TLS.",
    },
  ],
  "white-label-branding": [
    {
      title: "Agency White-Labeling & Team Roles Docs",
      href: "/docs/agency/team-roles-and-whitelabeling",
      categoryLabel: "Documentation",
      description: "Configure custom logos, brand colors, and footers across PDF deliverables.",
    },
    {
      title: "Solutions for Digital Agencies",
      href: "/solutions/agencies",
      categoryLabel: "Solution",
      description: "Package security audits under your agency's own identity.",
    },
    {
      title: "About SiteSecura",
      href: "/about",
      categoryLabel: "Company",
      description: "Learn how SiteSecura helps agencies scale practical web security services.",
    },
  ],
  "ai-security-advisor": [
    {
      title: "Security Header Config Generator",
      href: "/docs/tools/security-config-generator",
      categoryLabel: "Config Tool",
      description: "Generate ready-to-paste Nginx, Apache, Caddy, and Cloudflare header blocks.",
    },
    {
      title: "Content Security Policy (CSP) Guide for Developers",
      href: "/blog/content-security-policy-csp-guide-for-developers",
      categoryLabel: "Implementation Guide",
      description: "Turn scan findings into safe, staged CSP and server hardening fixes.",
    },
    {
      title: "Solutions for Developers & DevOps",
      href: "/solutions/developers",
      categoryLabel: "Solution",
      description: "Accelerate finding triage with clear remediation rationale.",
    },
  ],
  "monthly-security-digest": [
    {
      title: "Scheduled Scans & Alerts Documentation",
      href: "/docs/monitoring/scheduled-scans-and-alerts",
      categoryLabel: "Documentation",
      description: "Track recurring domain trends through scheduled monthly rollups.",
    },
    {
      title: "How to Check Your Website Security",
      href: "/blog/how-to-check-your-website-security",
      categoryLabel: "Workflow Guide",
      description: "Maintain a simple recurring review cadence across TLS, headers, and DNS.",
    },
    {
      title: "Solutions for Digital Agencies",
      href: "/solutions/agencies",
      categoryLabel: "Solution",
      description: "Summarize client portfolio stability cleanly each billing cycle.",
    },
  ],
  "bulk-website-import": [
    {
      title: "Adding and Verifying Domain Targets Docs",
      href: "/docs/getting-started/adding-and-verifying-domains",
      categoryLabel: "Documentation",
      description: "Onboard domain lists safely while honoring authorization controls.",
    },
    {
      title: "Authorized Scanning Policy",
      href: "/authorized-scanning",
      categoryLabel: "Policy",
      description: "Review authorized scanning rules for multi-domain portfolios.",
    },
    {
      title: "Solutions for Digital Agencies",
      href: "/solutions/agencies",
      categoryLabel: "Solution",
      description: "Launch external baselines across entire client domain inventories quickly.",
    },
  ],
  "bulk-csv-export": [
    {
      title: "Understanding SiteSecura Security Scores Docs",
      href: "/docs/getting-started/understanding-security-scores",
      categoryLabel: "Documentation",
      description: "Analyze exported numerical score columns and severity distributions.",
    },
    {
      title: "How to Check Your Website Security",
      href: "/blog/how-to-check-your-website-security",
      categoryLabel: "Audit Guide",
      description: "Prioritize remediation across spreadsheets of multi-domain findings.",
    },
    {
      title: "Solutions for Digital Agencies",
      href: "/solutions/agencies",
      categoryLabel: "Solution",
      description: "Integrate exported scan inventories into internal client tracking.",
    },
  ],
  "client-portfolio-management": [
    {
      title: "Agency White-Labeling & Team Permissions Docs",
      href: "/docs/agency/team-roles-and-whitelabeling",
      categoryLabel: "Documentation",
      description: "Segment client workspaces and assign role-based access cleanly.",
    },
    {
      title: "Solutions for Digital Agencies",
      href: "/solutions/agencies",
      categoryLabel: "Solution",
      description: "Manage dozens of client websites cleanly without cross-client leaks.",
    },
    {
      title: "Solutions for SaaS Startups",
      href: "/solutions/saas-startups",
      categoryLabel: "Solution",
      description: "Group marketing, app, and API subdomains for clearer visibility.",
    },
  ],
  "agency-support": [
    {
      title: "Agency White-Labeling & Team Roles Docs",
      href: "/docs/agency/team-roles-and-whitelabeling",
      categoryLabel: "Documentation",
      description: "Onboarding reference for agency seats, branding, and exports.",
    },
    {
      title: "Solutions for Digital Agencies",
      href: "/solutions/agencies",
      categoryLabel: "Solution",
      description: "See how agencies operationalize website security retainers.",
    },
    {
      title: "SiteSecura Service Availability & Status",
      href: "/status",
      categoryLabel: "Operations",
      description: "Inspect live scanner, worker, and PDF service health.",
    },
  ],
};
