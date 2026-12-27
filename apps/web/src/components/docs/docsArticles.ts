import { calculateReadingTime } from "@/components/blog/blogUtils";

export interface DocArticle {
  slug: string;
  category: string; // "getting-started" | "security-checks" | "monitoring" | "agency"
  categoryTitle: string;
  title: string;
  seoTitle?: string;
  description: string;
  summary: string;
  lastUpdated: string;
  readingTimeMinutes: number;
  keywords: string[];
  content: string;
  relatedArticles: Array<{ slug: string; category: string; title: string }>;
  relatedTools: Array<{ title: string; href: string; badge: string }>;
  published: boolean;
}

export interface DocCategoryMeta {
  id: string;
  slug: string;
  title: string;
  description: string;
}

export const DOC_CATEGORY_METAS: DocCategoryMeta[] = [
  {
    id: "getting-started",
    slug: "getting-started",
    title: "Getting Started",
    description: "Foundational guides on how SiteSecura evaluates website security, calculates scores, and verifies domain targets.",
  },
  {
    id: "security-checks",
    slug: "security-checks",
    title: "Security Checks Catalog",
    description: "Technical specifications on how our scanning modules audit transport encryption, response headers, and DNS records.",
  },
  {
    id: "monitoring",
    slug: "monitoring",
    title: "Automated Monitoring & Alerts",
    description: "How background automated workers continuously audit your domains and notify you of security regressions.",
  },
  {
    id: "agency",
    slug: "agency",
    title: "Agency & White-Labeling",
    description: "Configuring client organizations, team member seats, and branded PDF audit exports.",
  },
];

/**
 * Normalizes category slugs to canonical form, handling aliases from D1 navigation.
 */
export function normalizeCategorySlug(category: string): string {
  const lower = category.toLowerCase().trim();
  if (lower === "security-checks-catalog" || lower === "security-checks") return "security-checks";
  if (lower === "monitoring-and-alerts" || lower === "monitoring-alerts" || lower === "monitoring") return "monitoring";
  if (lower === "agency-and-whitelabeling" || lower === "agency-whitelabel" || lower === "agency") return "agency";
  if (lower === "getting-started") return "getting-started";
  return lower;
}

export const DOC_ARTICLES: DocArticle[] = [
  // ==========================================
  // GETTING STARTED (3 Articles)
  // ==========================================
  {
    slug: "first-security-scan",
    category: "getting-started",
    categoryTitle: "Getting Started",
    title: "Running Your First Website Security Scan",
    seoTitle: "Running Your First Website Security Scan | SiteSecura Docs",
    description: "Learn how SiteSecura performs safe, non-intrusive perimeter security audits in 60 seconds without disrupting production traffic.",
    summary: "Step-by-step walkthrough of initiating a passive security assessment, understanding the scan lifecycle, and reviewing executive findings.",
    lastUpdated: "2026-03-20",
    readingTimeMinutes: 5,
    keywords: ["security scan", "passive scanner", "perimeter audit", "website test", "quickstart", "scan lifecycle"],
    published: true,
    relatedArticles: [
      { slug: "understanding-security-scores", category: "getting-started", title: "Understanding Security Scores & Grades" },
      { slug: "adding-and-verifying-domains", category: "getting-started", title: "Adding and Verifying Domain Targets" },
      { slug: "ssl-tls-certificates", category: "security-checks", title: "SSL/TLS Certificate Validity & Expiration" },
    ],
    relatedTools: [
      { title: "Website Security Checker", href: "/tools/website-security-checker", badge: "Scanner" },
      { title: "HTTP Status & Redirect Checker", href: "/tools/http-status-checker", badge: "HTTP Tool" },
    ],
    content: `## Overview of the SiteSecura Assessment Engine

SiteSecura is an external perimeter security scanner engineered to evaluate public web assets against modern defensive standards. Unlike active vulnerability exploitation tools or invasive penetration testing scripts, SiteSecura operates **purely out-of-band as a passive client**.

When you submit a domain or hostname for evaluation, our scanning nodes simulate a modern browser client and query your public network interfaces to determine whether your cryptographic certificates, defensive HTTP response headers, email authentication records, and domain routing conform to current industry benchmarks.

### Passive Scanning vs Invasive Testing

Understanding the difference between passive auditing and active penetration testing is critical:

- **Non-Destructive Execution**: SiteSecura sends standard HTTP \`GET\` and \`HEAD\` requests alongside authoritative DNS queries. We never inject SQL payloads, submit arbitrary form data, attempt credential brute-forcing, or stress-test application endpoints.
- **Safe for Production Systems**: Because requests follow normal user traffic patterns, running a scan will not trigger rate-limiting exhaustion, corrupt database state, or impact end-user performance.
- **No Agent Installation Required**: Scans evaluate what public adversaries and search engine crawlers can see from the public internet. You do not need to install local software agents or daemon processes on your web servers.

---

## The 60-Second Scan Lifecycle

When you trigger a scan from the SiteSecura homepage or your verified domain dashboard, the request moves through four coordinated phases orchestrated by Celery background worker tasks:

\`\`\`
[1. Target Normalization] -> [2. Network & Safety Validation] -> [3. Parallel Audit Execution] -> [4. Scoring & Report Generation]
\`\`\`

### Phase 1: Target Normalization and URL Sanitization
The engine accepts raw hostnames (e.g. \`example.com\`) or fully qualified URLs (e.g. \`https://example.com/app\`). The system strips redundant path parameters, resolves the base domain target, and checks against RFC 6761 reserved names.

### Phase 2: SSRF and Safe-Network Validation
To protect internal infrastructure and prevent Server-Side Request Forgery (SSRF), SiteSecura validates the target IP addresses prior to initiating any transport handshake. The engine rejects:
- Loopback addresses (\`127.0.0.0/8\`, \`::1\`)
- Private RFC 1918 subnets (\`10.0.0.0/8\`, \`172.16.0.0/12\`, \`192.168.0.0/16\`)
- Link-local and cloud metadata endpoints (\`169.254.169.254\`, \`fe80::/10\`)

### Phase 3: Parallel Defensive Auditing
Once approved, the target is dispatched across four isolated scanning modules executed in parallel:
1. **SSL/TLS Handshake Module**: Negotiates cryptographic parameters, validates certificate trust chains, checks hostname matching (SAN), and reads expiration timestamps.
2. **HTTP Redirect & Transport Module**: Evaluates port 80 cleartext behavior, verifies permanent 301 redirection to HTTPS, and detects downgrade vulnerabilities.
3. **Defensive Response Headers Module**: Inspects mandatory response headers including HSTS, Content-Security-Policy, X-Frame-Options, and X-Content-Type-Options.
4. **Authoritative DNS & Email Module**: Queries public nameservers for SPF TXT records, DMARC policies, and DNSSEC signatures.

### Phase 4: Scoring and Plain-English Report Generation
Deduction penalties are applied to the baseline score (100 points), a final letter grade (A+ through F) is computed, and prioritized remediation recommendations are generated.

---

## Step-by-Step: Running Your First Scan

Follow this procedure to initiate your first audit:

1. **Navigate to the Scan Launcher**: Open the SiteSecura homepage or navigate to the [Website Security Checker](/tools/website-security-checker).
2. **Enter Your Public Target**: Type your domain (e.g., \`yourcompany.com\`) into the target input field. You do not need to include \`https://\` or URL query strings.
3. **Initiate the Audit**: Click **Run Security Scan**.
4. **Monitor Real-Time Progress**: The progress indicator displays the execution status across all four audit modules.
5. **Review the Security Grade and Report**: Upon completion, you will receive an overall numeric score (0–100), an executive risk tier, and an itemized breakdown of pass/fail findings.

---

## What a Scan Proves (and What It Does Not)

It is essential to understand the technical boundary of a passive perimeter audit:

> **Important Distinction**: A high SiteSecura score (e.g. 95/100, Grade A) proves that your public perimeter, encryption configurations, defensive response headers, and email authentication records are hardened against common opportunistic attacks. It does **not** prove that internal application logic, authenticated API endpoints, or database queries are free from zero-day vulnerabilities. Both perimeter hardening and secure software development lifecycle (SDLC) practices are essential.
`,
  },
  {
    slug: "understanding-security-scores",
    category: "getting-started",
    categoryTitle: "Getting Started",
    title: "Understanding SiteSecura Security Scores & Severity Grades",
    seoTitle: "Understanding Security Scores & Severity Grades | SiteSecura",
    description: "Learn how SiteSecura calculates 0–100 security scores, assigns risk tiers, and calculates severity deductions.",
    summary: "Comprehensive mathematical breakdown of the SiteSecura scoring algorithm, penalty weights for Critical, High, Medium, and Low findings, and risk levels.",
    lastUpdated: "2026-03-22",
    readingTimeMinutes: 5,
    keywords: ["security score", "grading algorithm", "risk tiers", "severity weights", "deductions", "remediation priority"],
    published: true,
    relatedArticles: [
      { slug: "first-security-scan", category: "getting-started", title: "Running Your First Website Security Scan" },
      { slug: "http-security-headers", category: "security-checks", title: "Defensive HTTP Security Headers" },
      { slug: "ssl-tls-certificates", category: "security-checks", title: "SSL/TLS Certificate Validity & Expiration" },
    ],
    relatedTools: [
      { title: "Website Security Checker", href: "/tools/website-security-checker", badge: "Full Audit" },
      { title: "Security Headers Checker", href: "/tools/security-headers-checker", badge: "Header Test" },
    ],
    content: `## The SiteSecura Scoring Philosophy

Security metrics should be transparent, actionable, and mathematically deterministic. Many vulnerability scanners generate arbitrary "risk percentages" that leave systems administrators confused about how a specific score was derived.

SiteSecura uses a **deterministic deduction-based scoring formula**. Every scanned website begins with a perfect baseline score of **100 points**. As our scanning modules inspect your target, specific penalty deductions are subtracted based on verified security findings and their assigned severity levels.

---

## Category Weights and Deterministic Deductions

SiteSecura evaluates public websites across five weighted categories totaling **100 maximum points**:

| Category | Max Weight | Evaluated Signals | Exact Deductions Observed on Missing / Weak Checks |
| :--- | :---: | :--- | :--- |
| **HTTPS & SSL/TLS Encryption** | **30 pts** | Certificate trust, expiry window, HTTP-to-HTTPS redirect | Certificate validation error (\`-25\`), TLS connection failure (\`-20\`), expiring \`<=14\` days (\`-10\`), missing or incomplete HTTP→HTTPS redirect |
| **HTTP Security Headers** | **25 pts** | HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy | Missing HSTS (\`-8\`), missing CSP (\`-8\`), missing X-Frame-Options / \`frame-ancestors\` (\`-4\`), missing X-Content-Type-Options (\`-3\`), missing Referrer-Policy (\`-2\`) |
| **DNS & Email Authentication** | **20 pts** | A/AAAA/NS/MX resolution, SPF, DMARC, DNSSEC, DKIM status | Missing DMARC (\`-8\`), missing SPF (\`-7\`), DNSSEC missing/misconfigured; DKIM reported as \`UNKNOWN\` (\`0\` pts — selectors are not guessed) |
| **Server Hygiene & Exposure** | **15 pts** | Detailed \`Server\` / \`X-Powered-By\` banner suppression | Versioned \`Server\` digits or \`X-Powered-By\` banner disclosed (\`-3\`) |
| **Cookie Security & Isolation** | **10 pts** | \`Secure\`, \`HttpOnly\`, \`SameSite\` attributes on \`Set-Cookie\` | Missing \`Secure\` (\`-5\`), missing \`HttpOnly\` (\`-3\`), missing \`SameSite\` (\`-2\`), unparsed cookie header (\`-10\`) |

### Scoring Floor and Rule Precedence
- **Score Floor & Cap**: Scores are clamped cleanly between **0** and **100**.
- **Zero-Deduction Statuses**: Checks evaluated as \`PASS\`, \`INFO\`, \`UNKNOWN\` (such as DKIM selector checks), or \`NOT_APPLICABLE\` (no cookies set) subtract **0 points**.
- **DMARC \`p=none\` & \`Permissions-Policy\`**: DMARC records configured with monitoring mode (\`p=none\`) are flagged for policy strengthening without an automatic score penalty; \`Permissions-Policy\` is inspected and displayed for informational hardening.

---

## Numerical Risk Classifications

Based on the final computed numeric score, SiteSecura assigns one of five objective risk levels:

### 1. Score: 90–100 — Excellent
- **Posture**: Strong defensive baseline. Valid HTTPS and SSL/TLS certificates are enforced, key HTTP security headers (including HSTS and CSP) are deployed, and email authentication records (SPF and DMARC) are present.
- **Action**: Enable scheduled monitoring (Basic, Pro, or Agency) to catch certificate renewals or header drift.

### 2. Score: 75–89 — Good
- **Posture**: Solid foundational transport security with minor header or cookie hardening improvements available. Also satisfies the minimum score threshold (**70+**) required for the Verified Security Badge on paid plans.
- **Action**: Address remaining medium/low items such as \`Referrer-Policy\`, cookie \`SameSite\`, or \`X-Frame-Options\`.

### 3. Score: 60–74 — Medium
- **Posture**: Moderate exposure — core HTTPS works, but primary browser or email defenses (such as HSTS, CSP, SPF, or DMARC) are missing or incomplete.
- **Action**: Prioritize missing \`-7\` and \`-8\` point controls using our [HTTP Security Headers Guide](/docs/security-checks/http-security-headers) or [Security Config Generator](/docs/tools/security-config-generator).

### 4. Score: 40–59 — High Risk
- **Posture**: Significant perimeter gaps across multiple modules (missing transport enforcement, headers, and/or DNS email authentication).
- **Action**: Follow the prioritized findings roadmap in your scan report immediately.

### 5. Score: 0–39 — Critical
- **Posture**: Multiple severe transport or configuration failures (such as invalid SSL/TLS certificates, broken TLS handshakes, and missing defensive headers).
- **Action**: Immediate remediation required to prevent browser trust warnings and unencrypted connections.

---

## Why Missing Headers Trigger Meaningful Deductions

A frequent question from site owners is: *"My website uses HTTPS; why did my score drop from 100 to 70?"*

Transport encryption (HTTPS) only encrypts data in transit between the client and server. It does **not** protect against:
1. **SSL Stripping**: Man-in-the-middle attackers downgrading the initial connection without HSTS.
2. **Clickjacking**: Malicious websites embedding your application in hidden iframes without \`X-Frame-Options\` or \`frame-ancestors\`.
3. **Cross-Site Scripting (XSS)**: Untrusted scripts executing in the context of the user's browser without a Content-Security-Policy.

By applying calibrated deductions for these defensive omissions, SiteSecura encourages comprehensive, defense-in-depth engineering.
`,
  },
  {
    slug: "adding-and-verifying-domains",
    category: "getting-started",
    categoryTitle: "Getting Started",
    title: "Adding and Managing Domain Targets in SiteSecura",
    seoTitle: "Adding & Managing Domain Targets | SiteSecura Docs",
    description: "Learn how to register websites in your SiteSecura dashboard, enforce authorized scanning rules, import domains via CSV, and enable scheduled monitoring.",
    summary: "Step-by-step guide to adding domain targets in /dashboard/websites, plan website quotas, CSV bulk import format, and authorized scanning compliance.",
    lastUpdated: "2026-03-18",
    readingTimeMinutes: 5,
    keywords: ["add domain", "website targets", "authorized scanning", "scheduled monitoring", "CSV import", "quotas"],
    published: true,
    relatedArticles: [
      { slug: "first-security-scan", category: "getting-started", title: "Running Your First Website Security Scan" },
      { slug: "scheduled-scans-and-alerts", category: "monitoring", title: "Automated Scheduled Scans & Alerts" },
      { slug: "team-roles-and-whitelabeling", category: "agency", title: "Agency White-Labeling & Team Roles" },
    ],
    relatedTools: [
      { title: "DNS Lookup Tool", href: "/tools/dns-checker", badge: "DNS Check" },
      { title: "Website Security Checker", href: "/tools/website-security-checker", badge: "Scanner" },
    ],
    content: `## Registering Domains in Your Workspace

Anyone can run up to **3 ad-hoc public scans per 24 hours** from the SiteSecura homepage or free [Security Tools](/tools). Signing up and registering a domain inside your authenticated dashboard (\`/dashboard/websites\`) unlocks persistent history and scheduled workflows:
- **Automated Scheduled Scans**: Weekly scans on Basic, or daily/weekly scans on Pro and Agency.
- **Historical Drift Tracking**: Compare scan scores across 7 days (Free), 30 days (Basic), 90 days (Pro), or 365 days (Agency).
- **Automated Expiry & Score Alerts**: Receive email notifications when certificates near expiry (\`<=14\` days) or scores drop by **5+ points**.
- **PDF Security Reports & AI Guidance**: Export clean PDF reports (all paid plans) and request plain-English AI remediation plans (Pro and Agency).

---

## Adding a Website Target Step-by-Step

1. Sign in to your account and open **Websites** in the left navigation.
2. Click **Add Website** and provide:
   - **Domain / URL**: Enter your domain (e.g., \`example.com\`) or full origin URL (\`https://app.example.com\`). SiteSecura sanitizes protocols, trims trailing paths, and enforces SSRF protection so private/loopback IPs cannot be targeted.
   - **Display Name**: Optional friendly label to identify client or environment assets quickly.
3. Confirm compliance with SiteSecura's [Authorized Scanning Policy](/authorized-scanning) before triggering scans on targets you own or have explicit permission to evaluate.
4. Choose whether to trigger an immediate perimeter scan or configure a recurring monitoring cadence (Basic/Pro/Agency).

---

## Plan Website Quotas & Capabilities

| Plan Tier | Website Quota | Monthly Scan Cap | Automated Monitoring | Deep Passive Crawl |
| :--- | :---: | :---: | :--- | :--- |
| **Free** | **1 website** | 10 scans / month | Not included | Standard scan only |
| **Basic** | **2 websites** | 100 scans / month | **Weekly** | Standard scan only |
| **Pro** | **10 websites** | 500 scans / month | **Daily** or Weekly | Up to **50 pages** (Depth 2) |
| **Agency** | **100 websites** | 3,000 scans / month | **Daily** or Weekly | Up to **100 pages** (Depth 2) |

---

## Onboarding Multiple Domains via CSV (Pro & Agency)

Teams migrating multiple client sites can upload a two-column CSV (\`domain,name\`) directly inside the dashboard without entering websites one by one:
\`\`\`csv
domain,name
example.com,Acme Marketing Site
app.example.com,Acme Customer Portal
\`\`\`
For workspace permissions (Owner, Admin, Member, Viewer) and agency branding options, see the [Agency White-Labeling & Team Roles Guide](/docs/agency/team-roles-and-whitelabeling).
`,
  },

  // ==========================================
  // SECURITY CHECKS CATALOG (5 Articles)
  // ==========================================
  {
    slug: "ssl-tls-certificates",
    category: "security-checks",
    categoryTitle: "Security Checks Catalog",
    title: "SSL/TLS Certificate Validity, Handshakes & Renewal Thresholds",
    seoTitle: "SSL/TLS Certificate Validity & Renewal Checks | SiteSecura",
    description: "How SiteSecura audits cryptographic protocol negotiation (TLS 1.2/1.3), trust chains, SAN coverage, and certificate renewal windows.",
    summary: "Technical documentation on TLS handshake auditing, expiration warning thresholds (30, 14, 7 days), and web server configuration examples.",
    lastUpdated: "2026-03-24",
    readingTimeMinutes: 6,
    keywords: ["SSL", "TLS 1.3", "TLS 1.2", "certificate expiration", "SAN", "handshake", "cipher suites", "HTTPS"],
    published: true,
    relatedArticles: [
      { slug: "http-security-headers", category: "security-checks", title: "Defensive HTTP Security Headers" },
      { slug: "content-security-policy", category: "security-checks", title: "Content Security Policy (CSP)" },
      { slug: "scheduled-scans-and-alerts", category: "monitoring", title: "Automated Scheduled Scans & Alerts" },
    ],
    relatedTools: [
      { title: "SSL/TLS Certificate Checker", href: "/tools/ssl-checker", badge: "Standalone Tool" },
      { title: "HTTP Status & Redirect Checker", href: "/tools/http-status-checker", badge: "Redirect Test" },
    ],
    content: `## Overview of the SSL/TLS Handshake Check

Transport Layer Security (TLS) is the fundamental protocol securing all modern internet communication. Without valid, properly configured TLS certificates, browser sessions are vulnerable to man-in-the-middle (MITM) eavesdropping, cleartext packet sniffing, and credential theft.

SiteSecura's TLS scanning module performs real-time cryptographic handshakes against port 443 of your target domain to evaluate protocol support, certificate authenticity, host matching, and remaining validity lifespan.

---

## What SiteSecura Checks

Our scanning engine evaluates the following cryptographic parameters during every audit:

### 1. Protocol Negotiation (TLS Versions)
- **TLS 1.3 & TLS 1.2**: **PASS**. Both protocols provide robust modern cipher suites and forward secrecy.
- **TLS 1.0 & TLS 1.1**: **FAIL (High Severity, -15 pts)**. Both versions are formally deprecated by RFC 8996 due to fundamental cryptographic vulnerabilities (e.g., POODLE, BEAST, weak CBC ciphers).
- **SSL 2.0 & SSL 3.0**: **FAIL (Critical Severity, -30 pts)**. Insecure legacy protocols.

### 2. Certificate Validity & Expiration Countdown
The engine parses the certificate's \`notBefore\` and \`notAfter\` timestamps:
- **Expired Certificate**: **FAIL (Critical Severity, -30 pts)**. Immediately triggers major browser warnings (e.g., \`NET::ERR_CERT_DATE_INVALID\`).
- **Expiring in $\\le$ 7 Days**: **WARNING (Medium Severity, -5 pts)**. Critical renewal window.
- **Expiring in $\\le$ 14 Days**: **WARNING (Low Severity, -2 pts)**. Escalated renewal warning.
- **Expiring in $\\le$ 30 Days**: **INFO (0 pts)**. Proactive renewal notice.

### 3. Subject Alternative Name (SAN) Host Matching
The certificate must explicitly cover the requested hostname:
- **Exact Match or Wildcard**: **PASS** (e.g. \`example.com\` matches \`example.com\` or \`*.example.com\`).
- **Mismatch**: **FAIL (Critical Severity, -30 pts)**. Triggers browser warning \`SSL_ERROR_BAD_CERT_DOMAIN\`.

### 4. Certificate Authority (CA) Chain of Trust
The certificate must be signed by a recognized root certificate authority in the standard Mozilla/NSS trust store. Self-signed certificates on public endpoints fail validation.

---

## Web Server Configuration Hardening

To ensure your web server only negotiates modern TLS protocols and strong cipher suites, apply the following configurations:

### Nginx Configuration
Edit your server block (typically in \`/etc/nginx/sites-available/default\`):

\`\`\`nginx
server {
    listen 443 ssl http2;
    server_name example.com www.example.com;

    ssl_certificate /etc/letsencrypt/live/example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/example.com/privkey.pem;

    # Enforce TLS 1.2 and 1.3 only
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers off;

    # Modern forward-secret cipher suites
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384:ECDHE-ECDSA-CHACHA20-POLY1305:ECDHE-RSA-CHACHA20-POLY1305:DHE-RSA-AES128-GCM-SHA256:DHE-RSA-AES256-GCM-SHA384;

    # Session caching
    ssl_session_timeout 1d;
    ssl_session_cache shared:SSL:10m;
    ssl_session_tickets off;
}
\`\`\`

### Apache Configuration
Edit your VirtualHost configuration (typically in \`/etc/apache2/sites-available/default-ssl.conf\`):

\`\`\`apache
<VirtualHost *:443>
    ServerName example.com
    SSLEngine on
    SSLCertificateFile /etc/letsencrypt/live/example.com/cert.pem
    SSLCertificateKeyFile /etc/letsencrypt/live/example.com/privkey.pem
    SSLCertificateChainFile /etc/letsencrypt/live/example.com/chain.pem

    # Disable legacy SSL and TLS 1.0/1.1
    SSLProtocol all -SSLv3 -TLSv1 -TLSv1.1

    # Enforce strong ciphers
    SSLCipherSuite HIGH:!aNULL:!MD5:!3DES:!CAMELLIA:!SRP:!PSK
    SSLHonorCipherOrder on
</VirtualHost>
\`\`\`

### Caddy (Automatic HTTPS)
Caddy automatically manages certificates and enforces TLS 1.2/1.3 by default:

\`\`\`caddy
example.com {
    tls {
        protocols tls1.2 tls1.3
    }
    reverse_proxy localhost:8080
}
\`\`\`

---

## Verifying Your TLS Configuration

After reloading your web server configuration, test your endpoint immediately using SiteSecura's free standalone [SSL/TLS Certificate Checker](/tools/ssl-checker). The tool performs an immediate handshake and returns the active protocol versions, cipher suite, issuer authority, and days until expiration.
`,
  },
  {
    slug: "http-security-headers",
    category: "security-checks",
    categoryTitle: "Security Checks Catalog",
    title: "Defensive HTTP Security Headers Configuration Guide",
    seoTitle: "HTTP Security Headers Configuration | SiteSecura Docs",
    description: "Configure Strict-Transport-Security (HSTS), X-Content-Type-Options, X-Frame-Options, and Referrer-Policy to harden web servers.",
    summary: "Complete technical specification on defensive response headers evaluated by SiteSecura, risk severity ratings, and server directives.",
    lastUpdated: "2026-03-25",
    readingTimeMinutes: 6,
    keywords: ["security headers", "HSTS", "X-Frame-Options", "X-Content-Type-Options", "Referrer-Policy", "clickjacking", "nosniff"],
    published: true,
    relatedArticles: [
      { slug: "content-security-policy", category: "security-checks", title: "Content Security Policy (CSP)" },
      { slug: "cookie-security-flags", category: "security-checks", title: "Cookie Security Flags" },
      { slug: "understanding-security-scores", category: "getting-started", title: "Understanding Security Scores" },
    ],
    relatedTools: [
      { title: "Security Headers Checker", href: "/tools/security-headers-checker", badge: "Header Tool" },
      { title: "Security Header Config Generator", href: "/docs/tools/security-config-generator", badge: "Config Builder" },
      { title: "HTTP Status & Redirect Checker", href: "/tools/http-status-checker", badge: "Status Check" },
    ],
    content: `## Overview of Defensive HTTP Response Headers

When a browser loads a web page, the web server returns HTTP response headers alongside the HTML content. These headers act as security instructions for the client's browser, dictating what resources can be executed, how connections must be encrypted, and whether the site can be embedded in third-party frames.

Without defensive response headers, browsers default to permissive legacy behaviors, leaving visitors vulnerable to **SSL stripping**, **clickjacking**, **MIME-sniffing exploits**, and **referrer data leakage**.

---

## Key Headers Evaluated by SiteSecura

SiteSecura's scanner inspects the presence, syntax, and directive strength of the following defensive headers:

### 1. Strict-Transport-Security (HSTS)
- **Purpose**: Instructs browsers that the domain must **only** be accessed via HTTPS, automatically upgrading all \`http://\` links and blocking users from clicking through SSL warning bypasses.
- **Evaluation**:
  - **Pass**: Header present with \`max-age\` of at least 15,552,000 seconds (180 days).
  - **Fail (High Severity, -15 pts)**: Missing header.
  - **Warning (Low Severity, -2 pts)**: \`max-age\` is less than 6 months.
- **Recommended Directive**:
  \`\`\`http
  Strict-Transport-Security: max-age=31536000; includeSubDomains; preload
  \`\`\`

### 2. X-Frame-Options (Clickjacking Protection)
- **Purpose**: Prevents malicious third-party websites from loading your page inside a hidden \`<iframe>\`, an attack known as Clickjacking (UI redressing).
- **Evaluation**:
  - **Pass**: Set to \`DENY\` (blocks all iframe embedding) or \`SAMEORIGIN\` (permits embedding only by the same origin).
  - **Fail (High Severity, -15 pts)**: Missing header (or frame-ancestors directive in CSP).
- **Recommended Directive**:
  \`\`\`http
  X-Frame-Options: SAMEORIGIN
  \`\`\`

### 3. X-Content-Type-Options (MIME Sniffing Prevention)
- **Purpose**: Prevents browsers from guessing (sniffing) the MIME type of a response when the declared \`Content-Type\` header differs from the content, stopping malicious user uploads (e.g. an image containing executable JavaScript) from running as scripts.
- **Evaluation**:
  - **Pass**: Set to \`nosniff\`.
  - **Fail (Medium Severity, -5 pts)**: Missing header.
- **Recommended Directive**:
  \`\`\`http
  X-Content-Type-Options: nosniff
  \`\`\`

### 4. Referrer-Policy
- **Purpose**: Governs how much referrer information (the URL of the current page) is transmitted in the \`Referer\` header when navigating to other domains.
- **Evaluation**:
  - **Pass**: Set to \`strict-origin-when-cross-origin\` or \`no-referrer\`.
  - **Warning (Low Severity, -2 pts)**: Unrestricted referrer (\`unsafe-url\`).
- **Recommended Directive**:
  \`\`\`http
  Referrer-Policy: strict-origin-when-cross-origin
  \`\`\`

### 5. Permissions-Policy
- **Purpose**: Restricts browser features and hardware APIs (e.g., camera, microphone, geolocation) from being accessed by scripts or embedded iframes.
- **Recommended Directive**:
  \`\`\`http
  Permissions-Policy: camera=(), microphone=(), geolocation=()
  \`\`\`

---

## Server Configuration Examples

### Nginx Configuration
Add these directives inside your \`server { ... }\` block in Nginx:

\`\`\`nginx
# Defensive Security Headers
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;
add_header X-Frame-Options "SAMEORIGIN" always;
add_header X-Content-Type-Options "nosniff" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
\`\`\`

### Apache Configuration
Ensure \`mod_headers\` is enabled (\`sudo a2enmod headers\`) and add to your \`.htaccess\` or VirtualHost:

\`\`\`apache
<IfModule mod_headers.c>
    Header always set Strict-Transport-Security "max-age=31536000; includeSubDomains; preload"
    Header always set X-Frame-Options "SAMEORIGIN"
    Header always set X-Content-Type-Options "nosniff"
    Header always set Referrer-Policy "strict-origin-when-cross-origin"
    Header always set Permissions-Policy "camera=(), microphone=(), geolocation=()"
</IfModule>
\`\`\`

### Cloudflare Transform Rules
If your website is proxied through Cloudflare, you can inject these headers at the edge without modifying origin server files:
1. Navigate to **Rules** > **Transform Rules** in the Cloudflare dashboard.
2. Under **Modify Response Header**, add rules for \`Strict-Transport-Security\`, \`X-Frame-Options\`, and \`X-Content-Type-Options\`.

---

## Verifying Your Changes

After deploying these headers, run a targeted scan with the [Security Headers Checker](/tools/security-headers-checker). The tool provides instant verification of each header's presence, syntax, and security value.
`,
  },
  {
    slug: "content-security-policy",
    category: "security-checks",
    categoryTitle: "Security Checks Catalog",
    title: "Content Security Policy (CSP) Directives & XSS Mitigation",
    seoTitle: "Content Security Policy (CSP) & XSS Guide | SiteSecura Docs",
    description: "How SiteSecura inspects Content-Security-Policy headers, evaluates directive strengths, and detects dangerous bypass tokens.",
    summary: "Technical guide to auditing CSP directives, eliminating 'unsafe-inline' and 'unsafe-eval', deploying report-only mode, and establishing defense-in-depth.",
    lastUpdated: "2026-03-26",
    readingTimeMinutes: 7,
    keywords: ["CSP", "Content Security Policy", "XSS", "unsafe-inline", "unsafe-eval", "script-src", "frame-ancestors"],
    published: true,
    relatedArticles: [
      { slug: "http-security-headers", category: "security-checks", title: "Defensive HTTP Security Headers" },
      { slug: "cookie-security-flags", category: "security-checks", title: "Cookie Security Flags" },
      { slug: "first-security-scan", category: "getting-started", title: "Running Your First Website Security Scan" },
    ],
    relatedTools: [
      { title: "CSP Policy Analyzer", href: "/tools/csp-policy-analyzer", badge: "Policy Tool" },
      { title: "Security Header Config Generator", href: "/docs/tools/security-config-generator", badge: "Config Builder" },
      { title: "Security Headers Checker", href: "/tools/security-headers-checker", badge: "Header Test" },
    ],
    content: `## What is a Content Security Policy?

Content Security Policy (CSP) is an HTTP response header that restricts the sources from which browsers can load and execute scripts, stylesheets, images, fonts, media, and object plugins. It is recognized by modern web security standards as the single most effective defense-in-depth mechanism against **Cross-Site Scripting (XSS)** and **data injection attacks**.

Even if an attacker finds a flaw in your input sanitization, a well-formed CSP prevents unauthorized inline scripts from executing and blocks outgoing data exfiltration to attacker-controlled origins.

---

## What SiteSecura's CSP Analyzer Audits

SiteSecura parses the \`Content-Security-Policy\` header and checks for the following vulnerabilities:

### 1. Missing CSP Header
- **Impact**: **FAIL (High Severity, -15 pts)**. Without a CSP, the browser will execute any inline script or load assets from any external domain.

### 2. Presence of \`'unsafe-inline'\` in \`script-src\`
- **Impact**: **WARNING (High Severity)**. The \`'unsafe-inline'\` token disables the primary protection of CSP by allowing inline \`<script>\` blocks and inline event handlers (e.g. \`onclick\`) to execute without validation.
- **Remediation**: Transition to cryptographic nonces (e.g., \`'nonce-rAnd0m'\`) or SHA-256 hashes for legitimate inline scripts.

### 3. Presence of \`'unsafe-eval'\` in \`script-src\`
- **Impact**: **WARNING (Medium Severity)**. Allows strings to be executed as code via JavaScript's \`eval()\`, \`setTimeout("code")\`, and \`Function()\`, a frequent exploitation path for complex client-side injections.

### 4. Overly Permissive Wildcards (\`*\`)
- **Impact**: **WARNING (Medium Severity)**. Setting \`script-src *\` or \`default-src *\` permits assets to load from any domain on the internet, effectively nullifying the whitelist.

### 5. Missing \`object-src 'none'\`
- **Impact**: **WARNING (Low Severity)**. Flash, Java applets, and ActiveX controls are legacy attack vectors. If \`object-src\` is omitted, it falls back to \`default-src\`. It should be explicitly restricted to \`'none'\`.

### 6. Modern Clickjacking Defense (\`frame-ancestors\`)
- **Impact**: Replaces the older \`X-Frame-Options\` header with granular origin whitelisting:
  \`\`\`http
  frame-ancestors 'self' https://trusted-partner.com;
  \`\`\`

---

## Phased CSP Rollout Strategy

Deploying a strict CSP on an existing website can break analytics scripts, marketing tags, or custom UI elements if configured hastily. SiteSecura recommends a **three-phase rollout**:

### Phase 1: Audit with Report-Only Mode
Deploy the policy using the \`Content-Security-Policy-Report-Only\` header. The browser will **not** block any resources, but will send violation reports to your specified endpoint:

\`\`\`http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' https://trusted-cdn.com; report-uri /api/csp-report;
\`\`\`

### Phase 2: Refactor Inline Scripts
Audit violation reports and remove hardcoded inline event handlers. For required inline scripts, generate server-side nonces:

\`\`\`html
<!-- Server generates unique cryptographically random nonce per request -->
<script nonce="EDNnf03nceIOfn39fn3e9h3sdfa">
  console.log("Authorized inline script");
</script>
\`\`\`

### Phase 3: Enforce the Policy
Once report-only violations drop to zero, switch the header from \`Content-Security-Policy-Report-Only\` to the enforcing \`Content-Security-Policy\` header.

---

## Production Configuration Example

A hardened, modern baseline CSP suitable for modern web applications:

\`\`\`http
Content-Security-Policy: default-src 'self'; script-src 'self' https://apis.google.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; img-src 'self' data: https:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self';
\`\`\`

### Nginx Implementation:
\`\`\`nginx
add_header Content-Security-Policy "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none';" always;
\`\`\`

---

## Testing Your CSP

Paste your active or proposed policy into the SiteSecura [CSP Policy Analyzer](/tools/csp-policy-analyzer). The analyzer provides instant directive-by-directive evaluation, highlighting high-risk bypasses, missing directives, and deprecation notices.
`,
  },
  {
    slug: "dns-and-email-security",
    category: "security-checks",
    categoryTitle: "Security Checks Catalog",
    title: "DNS Email Authentication: SPF Records & DMARC Enforcement",
    seoTitle: "DNS Email Security: SPF & DMARC Guide | SiteSecura Docs",
    description: "Protect your domain against spoofing and phishing with authoritative SPF TXT records, DKIM key alignment, and DMARC policies.",
    summary: "Technical documentation on how SiteSecura queries DNS records to evaluate email authentication, policy strengths (none, quarantine, reject), and DNSSEC.",
    lastUpdated: "2026-03-27",
    readingTimeMinutes: 6,
    keywords: ["SPF", "DMARC", "DKIM", "email security", "DNS", "spoofing", "phishing", "DNSSEC"],
    published: true,
    relatedArticles: [
      { slug: "first-security-scan", category: "getting-started", title: "Running Your First Website Security Scan" },
      { slug: "http-security-headers", category: "security-checks", title: "Defensive HTTP Security Headers" },
      { slug: "scheduled-scans-and-alerts", category: "monitoring", title: "Automated Scheduled Scans & Alerts" },
    ],
    relatedTools: [
      { title: "Email Security Checker (SPF/DMARC)", href: "/tools/email-security-checker", badge: "Email Tool" },
      { title: "DNS Lookup Tool", href: "/tools/dns-checker", badge: "DNS Records" },
    ],
    content: `## Why Domain Email Security Matters

The Simple Mail Transfer Protocol (SMTP) was designed in 1982 without built-in identity verification. By default, any mail server on the internet can send messages claiming to originate from \`ceo@yourcompany.com\` or \`billing@yourdomain.com\`.

Attackers routinely exploit this architectural flaw to launch **business email compromise (BEC)** attacks, executive impersonation, and credential phishing against your customers and employees.

To protect your brand reputation, modern mail receivers (including Google, Microsoft 365, and Yahoo) require domains to publish authoritative **SPF**, **DKIM**, and **DMARC** DNS records.

---

## What SiteSecura Checks

SiteSecura's DNS scanning module queries authoritative nameservers for three critical email security controls:

### 1. Sender Policy Framework (SPF)
- **What it does**: A DNS \`TXT\` record that explicitly enumerates which IP addresses and third-party mail providers (e.g. Google Workspace, SendGrid) are authorized to send mail on behalf of your domain.
- **Evaluation**:
  - **Pass**: Valid record starting with \`v=spf1\` ending with a hard fail (\`-all\`) or soft fail (\`~all\`).
  - **Warning**: Overly permissive record ending with neutral (\`?all\`) or pass (\`+all\`).
  - **Fail (High Severity, -15 pts)**: Missing SPF record or multiple conflicting SPF records (RFC 7208 violation).

### 2. DMARC (Domain-based Message Authentication)
- **What it does**: Published as a \`TXT\` record at \`_dmarc.yourdomain.com\`. Tells receiving mail servers what to do if an incoming email fails SPF or DKIM checks, and specifies where to send forensic failure reports.
- **Evaluation**:
  - **Pass (Enforced)**: \`p=reject\` (unauthorized mail is discarded) or \`p=quarantine\` (unauthorized mail is sent to spam).
  - **Warning (Medium Severity, -5 pts)**: \`p=none\` (monitoring mode only; does not protect against spoofing).
  - **Fail (High Severity, -15 pts)**: Missing DMARC record.

### 3. DNSSEC (DNS Security Extensions)
- **What it does**: Cryptographically signs DNS zone records to prevent DNS cache poisoning and man-in-the-middle DNS spoofing.
- **Evaluation**: SiteSecura verifies whether \`DS\` records exist at the parent registry.

---

## Step-by-Step Configuration Guide

### 1. Creating Your SPF Record
Add a \`TXT\` record at your root domain:
- **Host**: \`@\` (or blank)
- **Type**: \`TXT\`
- **Value**:
  \`\`\`
  v=spf1 include:_spf.google.com include:sendgrid.net -all
  \`\`\`
> **Warning**: Never publish more than one SPF record on a single domain. Combine all authorized mail senders into a single \`TXT\` entry.

### 2. Creating Your DMARC Record
Add a \`TXT\` record at the \`_dmarc\` subdomain:
- **Host**: \`_dmarc\` (or \`_dmarc.yourdomain.com\`)
- **Type**: \`TXT\`
- **Initial Monitoring Mode** (Phase 1):
  \`\`\`
  v=DMARC1; p=none; rua=mailto:dmarc-reports@yourdomain.com; sp=none;
  \`\`\`
- **Enforcing Policy** (Phase 2 — Recommended):
  \`\`\`
  v=DMARC1; p=reject; rua=mailto:dmarc-reports@yourdomain.com; aspf=r;
  \`\`\`

---

## Verifying Your DNS Records

Test your DNS and email authentication setup using SiteSecura's free tools:
- Use the [Email Security Checker](/tools/email-security-checker) to validate SPF syntax, DMARC policy strength, and alignment.
- Use the [DNS Lookup Tool](/tools/dns-checker) to inspect real-time authoritative \`TXT\`, \`MX\`, and \`SOA\` records directly from upstream nameservers.
`,
  },
  {
    slug: "cookie-security-flags",
    category: "security-checks",
    categoryTitle: "Security Checks Catalog",
    title: "Cookie Security Attributes: Secure, HttpOnly & SameSite Flags",
    seoTitle: "Cookie Security: Secure, HttpOnly & SameSite | SiteSecura",
    description: "Audit and enforce Secure, HttpOnly, and SameSite attributes on HTTP cookies to prevent session hijacking and cross-site request forgery.",
    summary: "Guidance on cookie security flags inspected by SiteSecura, attack vectors (XSS theft, packet sniffing, CSRF), and server configurations.",
    lastUpdated: "2026-03-28",
    readingTimeMinutes: 5,
    keywords: ["cookies", "HttpOnly", "Secure flag", "SameSite", "CSRF", "session hijacking", "Set-Cookie"],
    published: true,
    relatedArticles: [
      { slug: "http-security-headers", category: "security-checks", title: "Defensive HTTP Security Headers" },
      { slug: "content-security-policy", category: "security-checks", title: "Content Security Policy (CSP)" },
      { slug: "understanding-security-scores", category: "getting-started", title: "Understanding Security Scores" },
    ],
    relatedTools: [
      { title: "Security Headers Checker", href: "/tools/security-headers-checker", badge: "Header Test" },
      { title: "Website Security Checker", href: "/tools/website-security-checker", badge: "Full Audit" },
    ],
    content: `## Overview of Cookie Security Attributes

HTTP cookies are the primary mechanism used by web applications to maintain session state, authenticate users, and store user preferences. Because authentication cookies represent the user's active session, capturing or tampering with them allows attackers to **hijack accounts without knowing the user's password**.

SiteSecura's scanner inspects all \`Set-Cookie\` response headers returned by your web application and verifies whether three essential defensive attributes are present: **Secure**, **HttpOnly**, and **SameSite**.

---

## The Three Core Cookie Security Flags

### 1. The \`Secure\` Attribute
- **Risk Without It**: Cleartext transmission over unencrypted HTTP connections. If a user connects to a public Wi-Fi network and types \`http://yourdomain.com\`, the browser transmits the cookie in plaintext before any HTTPS redirect occurs.
- **Defense**: Tells the browser that the cookie must **only** be transmitted over encrypted HTTPS connections.
- **Evaluation**: Any session cookie missing the \`Secure\` flag triggers a **Medium Severity (-5 pts)** deduction.

### 2. The \`HttpOnly\` Attribute
- **Risk Without It**: Client-side JavaScript theft via Cross-Site Scripting (XSS). If an attacker finds a script injection flaw on your website, they can execute \`document.cookie\` and exfiltrate the session token to a remote server.
- **Defense**: Blocks client-side scripts from reading or writing to the cookie via the DOM. The cookie remains available for HTTP requests but is inaccessible to JavaScript.
- **Evaluation**: Any session cookie missing \`HttpOnly\` triggers a **Medium Severity (-5 pts)** deduction.

### 3. The \`SameSite\` Attribute
- **Risk Without It**: Cross-Site Request Forgery (CSRF). Malicious websites can force the victim's browser to submit authenticated requests (such as transferring funds or changing an email address) to your domain.
- **Defense**: Controls whether cookies are sent along with cross-site requests.
- **Supported Values**:
  - \`SameSite=Strict\`: Highest protection. The cookie is never sent with cross-site requests (even when clicking a regular external link).
  - \`SameSite=Lax\`: Recommended default. The cookie is withheld on cross-site subrequests (images, iframes), but sent when the user navigates top-level links.
  - \`SameSite=None\`: Requires the \`Secure\` flag. Allows third-party cross-origin transmission.

---

## Implementation Examples

### Standard HTTP \`Set-Cookie\` Header:
\`\`\`http
Set-Cookie: session_id=abc123xyz789; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=86400
\`\`\`

### Node.js / Express Example:
\`\`\`javascript
app.use(session({
  secret: process.env.SESSION_SECRET,
  cookie: {
    secure: true,      // Requires HTTPS
    httpOnly: true,    // Inaccessible to JS document.cookie
    sameSite: 'lax',   // CSRF defense
    maxAge: 24 * 60 * 60 * 1000 // 24 hours
  }
}));
\`\`\`

### Python / FastAPI Example:
\`\`\`python
from fastapi import Response

@app.post("/login")
def login(response: Response):
    response.set_cookie(
        key="session_token",
        value="secure_token_abc123",
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=86400
    )
    return {"status": "authenticated"}
\`\`\`

### Nginx Proxy Cookie Flags:
If your backend application is proxied behind Nginx, you can instruct Nginx to automatically enforce these flags on all upstream \`Set-Cookie\` headers:

\`\`\`nginx
# Automatically append Secure, HttpOnly, and SameSite
proxy_cookie_flags ~* secure httponly samesite=lax;
\`\`\`
`,
  },

  // ==========================================
  // MONITORING & ALERTS (1 Article)
  // ==========================================
  {
    slug: "scheduled-scans-and-alerts",
    category: "monitoring",
    categoryTitle: "Automated Monitoring & Alerts",
    title: "Automated Scheduled Scans & Security Regression Alerts",
    seoTitle: "Scheduled Scans & Regression Alerts | SiteSecura Docs",
    description: "Configure automated recurring audits, monitor SSL certificate expiration, and receive alerts when security scores drop.",
    summary: "Operational guide to setting up automated weekly or daily audits, change detection between scan runs, and notification preferences.",
    lastUpdated: "2026-03-22",
    readingTimeMinutes: 5,
    keywords: ["scheduled scans", "monitoring", "score alerts", "SSL expiration alerts", "regression detection", "celery scheduler"],
    published: true,
    relatedArticles: [
      { slug: "first-security-scan", category: "getting-started", title: "Running Your First Website Security Scan" },
      { slug: "ssl-tls-certificates", category: "security-checks", title: "SSL/TLS Certificate Validity & Expiration" },
      { slug: "team-roles-and-whitelabeling", category: "agency", title: "Agency White-Labeling & Team Roles" },
    ],
    relatedTools: [
      { title: "Website Security Checker", href: "/tools/website-security-checker", badge: "Run Scan" },
      { title: "SSL/TLS Certificate Checker", href: "/tools/ssl-checker", badge: "Cert Test" },
    ],
    content: `## The Problem of Configuration Drift

A website may achieve a perfect 100/100 security score today, but configuration drift can degrade that posture overnight:
- An engineer modifies an Nginx reverse-proxy configuration and accidentally removes the \`Strict-Transport-Security\` header.
- A TLS certificate renewal cron job fails silently, leaving a certificate with only 48 hours of validity.
- A marketing team alters DNS records to integrate a new mailing service and overwrites your DMARC or SPF policy.

SiteSecura solves this through **Automated Continuous Monitoring**.

---

## Scan Frequencies and Tier Allocation

Scheduled scans run as background jobs managed by our Celery task worker pipeline:

| Plan Tier | Scan Frequency | Notification Channels | Monitored Websites |
| :--- | :--- | :--- | :--- |
| **Free** | Ad-hoc manual scans | In-dashboard findings & previews | Up to **1 website** |
| **Basic** | **Weekly automated scans** | Email alerts on SSL expiry & score drops | Up to **2 websites** |
| **Pro** | **Daily** or Weekly automated scans | Priority email alerts & scheduled security digests | Up to **10 websites** |
| **Agency** | **Daily** or Weekly automated scans | Priority email alerts, client grouping & scheduled digests | Up to **100 websites** |

---

## Automated Alert Triggers

SiteSecura checks two primary risk conditions across monitored domains:

### 1. SSL/TLS Certificate Expiration Alerts
Certificate outages cause browser trust warnings and immediate traffic loss:
- **Scan Comparison Alerts**: During consecutive scans, SiteSecura detects certificates entering the **30-day**, **14-day**, **7-day**, or expired windows.
- **Scheduled Weekly Expiry Sweep**: A weekly background check scans monitored domains for certificates expiring within **14 days** so renewal failures are caught ahead of downtime.

### 2. Security Score Drop & Header Regression Notifications
Whenever a scheduled audit completes, SiteSecura compares the new assessment against the website's prior baseline:
- If the score drops by **5 or more points**, or key controls (\`HSTS\`, \`CSP\`, \`X-Frame-Options\`, \`X-Content-Type-Options\`, \`Referrer-Policy\`) regress from pass to fail, an automated **email alert** itemizing the change is dispatched.

---

## Configuring Monitoring & Alerts

To manage automated monitoring and alert notifications:
1. Open **Monitoring** (\`/dashboard/monitoring\`) in your dashboard to enable weekly or daily schedules per website.
2. Open **Alerts** (\`/dashboard/alerts\`) and **Settings** (\`/dashboard/settings\`) to review triggered warnings and confirm notification delivery.
3. For team notification access across developers or client stakeholders, see [Team Roles & White-Labeling](/docs/agency/team-roles-and-whitelabeling).
`,
  },

  // ==========================================
  // AGENCY & WHITE-LABELING (1 Article)
  // ==========================================
  {
    slug: "team-roles-and-whitelabeling",
    category: "agency",
    categoryTitle: "Agency & White-Labeling",
    title: "Agency White-Labeling, Team Permissions & PDF Reports",
    seoTitle: "Agency White-Labeling, Roles & PDF Reports | SiteSecura Docs",
    description: "Configure agency brand identity, customize PDF security reports with your logo and palette, manage RBAC seats, and import bulk domains.",
    summary: "Technical walkthrough of SiteSecura's agency capabilities: custom logo and hex color styling, RBAC permissions (Owner, Admin, Member, Viewer), and CSV bulk import.",
    lastUpdated: "2026-03-20",
    readingTimeMinutes: 5,
    keywords: ["white-label", "agency", "PDF reports", "RBAC", "team permissions", "bulk domain import", "client management"],
    published: true,
    relatedArticles: [
      { slug: "adding-and-verifying-domains", category: "getting-started", title: "Adding and Verifying Domain Targets" },
      { slug: "scheduled-scans-and-alerts", category: "monitoring", title: "Automated Scheduled Scans & Alerts" },
      { slug: "understanding-security-scores", category: "getting-started", title: "Understanding Security Scores" },
    ],
    relatedTools: [
      { title: "Website Security Checker", href: "/tools/website-security-checker", badge: "Scanner" },
      { title: "DNS Lookup Tool", href: "/tools/dns-checker", badge: "DNS Tool" },
    ],
    content: `## Purpose of the Agency Tier

Web development agencies, managed service providers (MSPs), and IT consultants manage dozens of client websites simultaneously. For these organizations, providing regular security assurance audits is both a compliance requirement and an ongoing value-add service.

SiteSecura's Agency tier equips teams to deliver professional, branded security reports without exposing the underlying SaaS tooling.

---

## Role-Based Access Control (RBAC) Permissions

To maintain organizational security and enforce the principle of least privilege, SiteSecura workspaces implement a four-tier permission model grounded in our core authorization architecture:

| Workspace Role | Permissions and Capabilities | Recommended Assignment |
| :--- | :--- | :--- |
| **Owner** | Full workspace authority: manage subscription & billing, invite/remove team members, delete workspace, configure white-label branding, full domain access. | Agency Founder / Lead Partner |
| **Admin** | Add/verify client domains, initiate and schedule scans, edit white-label settings, manage client groups. | Senior Technical Director / DevOps Lead |
| **Member** | Trigger ad-hoc scans on existing domains, view reports, download PDF audits, re-run verifications. | Web Developers / QA Engineers |
| **Viewer** | Read-only access to scan reports, historical score charts, and findings. Cannot trigger scans or alter configuration. | Account Managers / Client Representatives |

---

## White-Label Branding Configuration

Agency workspaces can replace all SiteSecura branding in exported audit materials:

### 1. Custom Agency Logo
- Upload a crisp PNG or SVG logo to personalize exported client deliverables.
- Your agency logo replaces SiteSecura branding in the header of exported PDF audit reports.

### 2. Custom Brand Color Palette
- Configure your primary brand hex color (e.g. \`#087fe8\` or \`#10b981\`).
- Exported PDF audit reports style key headings, accent dividers, and badges using your brand palette.

### 3. Custom Report Subtitles & Disclaimers
- Customize exported report titles and footer advisory notes (such as *"Prepared by Your Agency Name"* and your support contact URL).

---

## Bulk Domain Import via CSV

Agencies onboarding multiple client domains can import websites in bulk from **Websites > Import CSV** (\`/dashboard/websites\`).

### CSV File Format:
Prepare a comma-separated file with \`domain\` (column 1) and an optional \`name\` (column 2):

\`\`\`csv
domain,name
example.com,Acme Marketing Site
app.example.com,Acme Customer Portal
blog.example.com,Acme Blog
\`\`\`

### Upload Procedure:
1. Navigate to **Websites** (\`/dashboard/websites\`) in your Agency or Pro workspace.
2. Click **Import CSV** and select your \`.csv\` file.
3. SiteSecura validates each hostname against SSRF and RFC syntax standards and registers valid domains within your workspace quota (10 websites on Pro, 100 websites on Agency).
`,
  },
];

/**
 * Returns all published documentation articles.
 */
export function getAllArticles(): DocArticle[] {
  return DOC_ARTICLES.filter((a) => a.published);
}

/**
 * Finds an article by category and slug, handling canonical and aliased categories.
 */
export function getArticle(category: string, slug: string): DocArticle | null {
  const normCat = normalizeCategorySlug(category);
  const found = DOC_ARTICLES.find(
    (a) => a.published && a.category === normCat && a.slug.toLowerCase() === slug.toLowerCase()
  );
  return found || null;
}

/**
 * Returns all published articles for a given category.
 */
export function getArticlesByCategory(category: string): DocArticle[] {
  const normCat = normalizeCategorySlug(category);
  return DOC_ARTICLES.filter((a) => a.published && a.category === normCat);
}

/**
 * Returns previous and next article navigation links within the published catalog.
 */
export function getPrevNextArticles(
  category: string,
  slug: string
): { prev: DocArticle | null; next: DocArticle | null } {
  const all = getAllArticles();
  const currentIndex = all.findIndex(
    (a) => a.category === normalizeCategorySlug(category) && a.slug.toLowerCase() === slug.toLowerCase()
  );

  if (currentIndex === -1) {
    return { prev: null, next: null };
  }

  const prev = currentIndex > 0 ? all[currentIndex - 1] : null;
  const next = currentIndex < all.length - 1 ? all[currentIndex + 1] : null;

  return { prev, next };
}

export interface DocRelatedResource {
  title: string;
  href: string;
  categoryLabel: string;
}

/**
 * Curated cross-cluster links from technical documentation to educational guides,
 * platform features, solutions, and trust methodology pages.
 */
export const DOC_RELATED_RESOURCES: Record<string, DocRelatedResource[]> = {
  "first-security-scan": [
    {
      title: "What Is Website Security? A Complete Beginner's Guide",
      href: "/blog/what-is-website-security-beginners-guide",
      categoryLabel: "Foundational Guide",
    },
    {
      title: "How to Check Your Website Security",
      href: "/blog/how-to-check-your-website-security",
      categoryLabel: "Audit Workflow",
    },
    {
      title: "SiteSecura Security & Passive Methodology",
      href: "/security",
      categoryLabel: "Architecture",
    },
  ],
  "understanding-security-scores": [
    {
      title: "How to Check Your Website Security",
      href: "/blog/how-to-check-your-website-security",
      categoryLabel: "Score Breakdown",
    },
    {
      title: "AI Security Advisor Fix Roadmaps",
      href: "/features/ai-security-advisor",
      categoryLabel: "Platform Feature",
    },
    {
      title: "Security Health Timeline",
      href: "/features/security-health-timeline",
      categoryLabel: "Platform Feature",
    },
  ],
  "adding-and-verifying-domains": [
    {
      title: "Authorized Scanning & Permissible Targets",
      href: "/authorized-scanning",
      categoryLabel: "Policy",
    },
    {
      title: "CSV Bulk Website Import",
      href: "/features/bulk-website-import",
      categoryLabel: "Platform Feature",
    },
    {
      title: "Automated Background Monitoring",
      href: "/features/automated-monitoring",
      categoryLabel: "Platform Feature",
    },
  ],
  "ssl-tls-certificates": [
    {
      title: "HTTPS vs SSL vs TLS: What's the Difference?",
      href: "/blog/https-vs-ssl-vs-tls-difference",
      categoryLabel: "SSL/TLS Guide",
    },
    {
      title: "SSL Certificate Errors Explained: Causes & Fixes",
      href: "/blog/ssl-certificate-errors-explained-causes-and-fixes",
      categoryLabel: "Troubleshooting",
    },
    {
      title: "How to Fix HTTP Not Redirecting to HTTPS",
      href: "/blog/how-to-fix-http-not-redirecting-to-https",
      categoryLabel: "Redirect Setup",
    },
  ],
  "http-security-headers": [
    {
      title: "What Are Security Headers and Why Do They Matter?",
      href: "/blog/what-are-security-headers-and-why-they-matter",
      categoryLabel: "Overview Guide",
    },
    {
      title: "How to Configure HSTS Without Breaking Subdomains",
      href: "/blog/how-to-configure-hsts-without-breaking-subdomains",
      categoryLabel: "HSTS Guide",
    },
    {
      title: "Instant Header Drift Notifications",
      href: "/features/change-notifications",
      categoryLabel: "Platform Feature",
    },
  ],
  "content-security-policy": [
    {
      title: "Content Security Policy (CSP) Guide for Developers",
      href: "/blog/content-security-policy-csp-guide-for-developers",
      categoryLabel: "CSP Implementation",
    },
    {
      title: "Security Solutions for Developers & DevOps",
      href: "/solutions/developers",
      categoryLabel: "Solution",
    },
    {
      title: "CSP Definition in Security Glossary",
      href: "/glossary#content-security-policy",
      categoryLabel: "Glossary",
    },
  ],
  "dns-and-email-security": [
    {
      title: "What Is DMARC? A Practical Guide to Email Security",
      href: "/blog/what-is-dmarc-guide-to-email-security",
      categoryLabel: "DMARC Guide",
    },
    {
      title: "SPF vs DKIM vs DMARC: Comparison & Alignment Guide",
      href: "/blog/spf-vs-dkim-vs-dmarc-comparison-and-alignment-guide",
      categoryLabel: "Email Auth Guide",
    },
    {
      title: "Email Spoofing Defense for Small Businesses",
      href: "/solutions/small-businesses",
      categoryLabel: "Solution",
    },
  ],
  "cookie-security-flags": [
    {
      title: "Securing Session Cookies: HttpOnly, Secure & SameSite",
      href: "/blog/how-to-secure-session-cookies-httponly-secure-samesite",
      categoryLabel: "Cookie Hardening",
    },
    {
      title: "E-Commerce Checkout & Session Protection",
      href: "/solutions/ecommerce",
      categoryLabel: "Solution",
    },
    {
      title: "Cookie Security Flags in Glossary",
      href: "/glossary#cookie-flags",
      categoryLabel: "Glossary",
    },
  ],
  "scheduled-scans-and-alerts": [
    {
      title: "Automated Background Monitoring",
      href: "/features/automated-monitoring",
      categoryLabel: "Platform Feature",
    },
    {
      title: "Automated Email Alerts",
      href: "/features/email-alerts",
      categoryLabel: "Platform Feature",
    },
    {
      title: "Monthly Security Digest",
      href: "/features/monthly-security-digest",
      categoryLabel: "Platform Feature",
    },
  ],
  "team-roles-and-whitelabeling": [
    {
      title: "Website Security for Digital Agencies",
      href: "/solutions/agencies",
      categoryLabel: "Solution",
    },
    {
      title: "White-Label Custom Branding",
      href: "/features/white-label-branding",
      categoryLabel: "Platform Feature",
    },
    {
      title: "Client Grouping & Portfolio Folders",
      href: "/features/client-portfolio-management",
      categoryLabel: "Platform Feature",
    },
  ],
};
