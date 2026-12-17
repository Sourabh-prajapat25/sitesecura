"""
Scanly Database Seeder
Seeds initial recommendation library, blog categories, and sample educational articles.
Phase E1: Standardized 8 Categories, 5 Foundational Articles, Idempotent Execution.
Run with: python scripts/seed_db.py [--update-posts]
"""
import sys
import os
import uuid
from datetime import datetime, timezone

# Add project root and apps/api to path
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, ".."))
api_dir = os.path.join(project_root, "apps", "api")
if project_root not in sys.path:
    sys.path.insert(0, project_root)
if api_dir not in sys.path:
    sys.path.insert(0, api_dir)

from app.db.session import get_sync_db
from app.models.scan import Recommendation
from app.models.cms import (
    BlogCategory,
    BlogAuthor,
    BlogTag,
    BlogPostTag,
    BlogPost,
    BlogPostFAQ,
)
from scanner.recommendations import RECOMMENDATIONS_CATALOG


def seed_database(update_existing: bool = False):
    db = get_sync_db()
    print("Seeding Scanly database...")

    # 1. Seed Recommendations Library
    rec_count = 0
    for key, data in RECOMMENDATIONS_CATALOG.items():
        existing = db.query(Recommendation).filter_by(check_type=key).first()
        if not existing:
            rec = Recommendation(
                id=uuid.uuid4(),
                check_type=key,
                title=data["title"],
                why_it_matters=data["why_it_matters"],
                how_to_fix=data["how_to_fix"],
                estimated_fix_minutes=data["estimated_fix_minutes"],
                documentation_url=data["documentation_url"],
                severity=data["severity"],
                is_active=True,
            )
            db.add(rec)
            rec_count += 1
    db.commit()
    print(f"[OK] Seeded {rec_count} recommendations.")

    # 2. Seed Standardized Blog Categories (Phase E1)
    categories = [
        {
            "name": "Website Security",
            "slug": "website-security",
            "description": "Essential web security principles, baseline hygiene, and cyber threat protection for modern websites.",
        },
        {
            "name": "SSL/TLS",
            "slug": "ssl-tls",
            "description": "Guides on HTTPS, TLS cipher suites, certificate renewals, and transport-layer encryption.",
        },
        {
            "name": "Security Headers",
            "slug": "security-headers",
            "description": "Defensive HTTP response headers including HSTS, CSP, and X-Content-Type-Options.",
        },
        {
            "name": "DNS & Email Security",
            "slug": "dns-email-security",
            "description": "Protecting domain reputation and preventing spoofing with SPF, DKIM, DMARC, and DNSSEC.",
        },
        {
            "name": "WordPress Security",
            "slug": "wordpress-security",
            "description": "Hardening WordPress installations, managing plugin security, and preventing CMS exploitation.",
        },
        {
            "name": "Small Business Security",
            "slug": "small-business-security",
            "description": "Practical, cost-effective cybersecurity strategies designed for small business owners and teams.",
        },
        {
            "name": "Security Guides",
            "slug": "security-guides",
            "description": "Step-by-step implementation walkthroughs for website vulnerability assessment and hardening.",
        },
        {
            "name": "SiteSecura Updates",
            "slug": "sitesecura-updates",
            "description": "Product updates, security scanner engine improvements, and platform announcements.",
        },
        # Backwards compatibility legacy category slugs
        {
            "name": "SSL & Encryption",
            "slug": "ssl-encryption",
            "description": "Legacy category for SSL and TLS encryption topics.",
        },
        {
            "name": "Headers & Hardening",
            "slug": "headers-hardening",
            "description": "Legacy category for HTTP response header hardening.",
        },
    ]

    cat_map = {}
    new_cat_count = 0
    for cat_data in categories:
        existing = db.query(BlogCategory).filter(
            (BlogCategory.slug == cat_data["slug"]) | (BlogCategory.name == cat_data["name"])
        ).first()
        if not existing:
            cat = BlogCategory(
                id=uuid.uuid4(),
                name=cat_data["name"],
                slug=cat_data["slug"],
                description=cat_data["description"],
            )
            db.add(cat)
            db.flush()
            cat_map[cat.slug] = cat.id
            new_cat_count += 1
        else:
            cat_map[existing.slug] = existing.id
    db.commit()
    print(f"[OK] Seeded {new_cat_count} new categories (total checked: {len(categories)}).")

    # 2b. Seed Canonical Engineering Author & Standard Tags (Phase 4)
    default_author = db.query(BlogAuthor).filter_by(slug="sitesecura-security-engineering").first()
    if not default_author:
        default_author = BlogAuthor(
            id=uuid.uuid4(),
            name="SiteSecura Security Engineering",
            slug="sitesecura-security-engineering",
            bio="Technical team behind SiteSecura's passive website security scanner, transport encryption checks, HTTP header audits, and continuous monitoring tools.",
        )
        db.add(default_author)
        db.flush()

    standard_tags = [
        ("Website Security", "website-security"),
        ("Web Security", "web-security"),
        ("SSL/TLS", "ssl-tls"),
        ("HTTPS", "https"),
        ("Redirects", "redirects"),
        ("Security Headers", "security-headers"),
        ("CSP", "csp"),
        ("HSTS", "hsts"),
        ("Cookie Security", "cookie-security"),
        ("DNS Security", "dns-security"),
        ("Email Security", "email-security"),
        ("DMARC", "dmarc"),
    ]
    tag_map = {}
    for tag_name, tag_slug in standard_tags:
        existing_tag = db.query(BlogTag).filter(
            (BlogTag.slug == tag_slug) | (BlogTag.name == tag_name)
        ).first()
        if not existing_tag:
            t_obj = BlogTag(id=uuid.uuid4(), name=tag_name, slug=tag_slug)
            db.add(t_obj)
            db.flush()
            tag_map[t_obj.slug] = t_obj.id
        else:
            tag_map[existing_tag.slug] = existing_tag.id
    db.commit()

    # 3. Seed Realistic Educational Blog Posts (Phase E1 + Phase 2 + Phase 4)
    posts = [
        {
            "title": "What Is Website Security? A Complete Beginner's Guide",
            "seo_title": "What Is Website Security? A Practical Guide",
            "meta_description": "Learn what website security means for small businesses, why external checks matter, and how HTTPS, security headers, cookies, and DNS protect visitors.",
            "slug": "what-is-website-security-beginners-guide",
            "excerpt": "A practical guide to website security fundamentals, common external exposure risks, and the core defenses every website owner should keep configured.",
            "content": """Website security is the ongoing practice of protecting a website, its domain, and its visitors from interception, impersonation, misconfiguration, and unauthorized access. Even a simple marketing site or small business storefront relies on multiple public layers—DNS, TLS certificates, HTTP responses, and email authentication—that attackers routinely probe with automated tools.

For website owners without a dedicated security team, security often sounds like an enterprise software problem. In practice, most avoidable incidents start with everyday configuration gaps: an expired certificate, a missing redirect from HTTP to HTTPS, unprotected session cookies, or unauthenticated email records that let scammers spoof your domain.

## Why Website Security Matters for Small Businesses

Automated scanners probe public domains continuously, regardless of company size or industry. When a public configuration slips, the impact hits trust and availability immediately:

- **Visitor trust warnings:** Modern browsers display prominent warnings when a TLS certificate expires or mismatches the requested domain, causing visitors to leave before your page loads.
- **Session and form exposure:** Unencrypted HTTP connections or cookies missing `Secure` and `HttpOnly` attributes expose login sessions and form submissions to interception or script access.
- **Brand impersonation via email:** Without SPF and DMARC DNS policies, external senders can forge your domain name in phishing campaigns aimed at customers or staff.
- **Unexpected downtime and SEO risk:** Redirect loops, misconfigured DNS, or blocked origin responses prevent both users and search engine crawlers from reaching key pages.

## The Five Pillars of External Website Security

A useful way to understand public website posture is to look at the same external signals browsers, mail providers, and passive security scanners inspect from outside your server.

### 1. HTTPS and SSL/TLS Encryption

HTTPS encrypts traffic between a visitor's browser and your web server using TLS certificates. Good transport posture means serving a valid, non-expired certificate, disabling deprecated protocol versions such as TLS 1.0 and TLS 1.1, preferring TLS 1.2 or TLS 1.3, and redirecting all plain `http://` requests to `https://`. Learn the protocol distinctions in [HTTPS vs SSL vs TLS: What's the Difference?](/blog/https-vs-ssl-vs-tls-difference).

### 2. Defensive HTTP Security Headers

Response headers tell browsers how to handle scripts, frames, and encrypted connections. Five high-impact headers form the baseline:

- `Strict-Transport-Security` (HSTS)
- `Content-Security-Policy` (CSP)
- `X-Frame-Options`
- `X-Content-Type-Options`
- `Referrer-Policy`

Explore practical syntax and tradeoffs in [What Are Security Headers and Why Do They Matter?](/blog/what-are-security-headers-and-why-they-matter).

### 3. Secure Cookie Attributes

When a site sets session or preference cookies via `Set-Cookie`, three attributes control browser exposure: `Secure` (HTTPS only), `HttpOnly` (hidden from client-side JavaScript), and `SameSite` (`Lax` or `Strict` to reduce cross-site request forgery risk).

### 4. DNS Integrity and Email Authentication

Public DNS records govern more than IP resolution. Publishing an accurate SPF record, enforcing a DMARC policy at `_dmarc.yourdomain.com`, and enabling DNSSEC where supported protect both domain integrity and email deliverability. Read [What Is DMARC? A Practical Guide to Email Security](/blog/what-is-dmarc-guide-to-email-security) for a step-by-step walkthrough.

### 5. Clean Server Hygiene and Status Behavior

Small oversights—such as exposing verbose `Server` or `X-Powered-By` version banners, broken redirect chains, or server errors—give automated reconnaissance scripts extra hints and degrade reliability.

## How Passive Security Checks Work vs. Application Testing

External security checks and internal application testing serve complementary roles:

| Check Type | What It Inspects | Typical Cadence |
| :--- | :--- | :--- |
| **Passive external scan** | TLS certificate, HTTP status/redirects, security headers, cookies, DNS/SPF/DMARC, server banners | On every deploy and on a recurring schedule |
| **Internal code & dependency audit** | Application authentication, database queries, software packages, access control logic | During development and before releases |

A high external posture score shows that public transport, browser headers, cookies, and DNS are well configured—it does not replace secure coding, patched CMS plugins, or strong admin passwords.

## Practical First Steps You Can Take Today

1. Run a baseline scan with the free [Website Security Checker](/tools/website-security-checker) to see your live TLS, header, cookie, and DNS findings.
2. Follow [How to Check Your Website Security](/blog/how-to-check-your-website-security) to prioritize fixes from highest to lowest risk.
3. Review [Running Your First Security Scan](/docs/getting-started/first-security-scan), [Understanding Security Scores](/docs/getting-started/understanding-security-scores), and common definitions in the [Cybersecurity Glossary](/glossary) to interpret each finding clearly.
4. For ongoing protection across launches and renewals, explore [Website Security for Small Businesses](/solutions/small-businesses) and [Automated Background Monitoring](/features/automated-monitoring).""",
            "category_slug": "website-security",
            "status": "published",
        },
        {
            "title": "HTTPS vs SSL vs TLS: What's the Difference?",
            "seo_title": "HTTPS vs SSL vs TLS: Key Differences Explained",
            "meta_description": "Understand how HTTPS, SSL, and TLS differ, why SSL 3.0 and TLS 1.0/1.1 are retired, and how to check your site's certificate and redirect chain.",
            "slug": "https-vs-ssl-vs-tls-difference",
            "excerpt": "Learn the exact relationship between SSL, TLS, and HTTPS, why modern browsers require TLS 1.2 or 1.3, and how to verify your site's setup.",
            "content": """Many website owners use **SSL**, **TLS**, and **HTTPS** as if they mean the same thing. They work together to secure web traffic, yet each term describes a distinct layer: SSL and TLS are cryptographic protocols (with TLS replacing SSL), while HTTPS is HTTP running inside a TLS-encrypted connection.

Knowing which term refers to what helps you read hosting control panels, certificate expiration notices, and security audit findings without confusion.

## Quick Comparison: SSL vs. TLS vs. HTTPS

| Term | What It Is | Current Status | Role on Your Website |
| :--- | :--- | :--- | :--- |
| **SSL** | Original encryption protocol (1.0–3.0) | Retired and insecure | Legacy name still used for "SSL certificates" |
| **TLS** | Modern cryptographic successor to SSL | TLS 1.2 & 1.3 active; 1.0/1.1 deprecated | Encrypts data and authenticates the server during handshakes |
| **HTTPS** | HTTP carried over TLS | Required baseline for public sites | Protects URLs, forms, and cookies in transit |

## What Is SSL?

Secure Sockets Layer (SSL) was introduced in the 1990s to encrypt early web traffic. Repeated protocol weaknesses—including BEAST and POODLE against SSL 3.0—led standards bodies and major browsers to retire every SSL version completely.

Even though hosting providers and registrars still say "SSL certificate" out of habit, modern websites do not actually want SSL enabled on the server. When you renew an "SSL certificate," it is used over **TLS**.

## What Is TLS?

Transport Layer Security (TLS) is the modern, standardized protocol maintained by the IETF that replaced SSL. When a visitor loads your domain, the browser and server perform a TLS handshake to verify the domain's X.509 certificate, agree on a cipher suite, and derive session keys.

### Protocol Versions Website Owners Should Know

- **TLS 1.0 and TLS 1.1:** Officially deprecated across major browsers and compliance standards. Leaving them enabled triggers warnings in security checks.
- **TLS 1.2:** Widely supported across older and newer clients when configured with modern cipher suites.
- **TLS 1.3:** The current standard, offering faster handshakes and removing older, error-prone cryptographic algorithms.

## What Is HTTPS?

Hypertext Transfer Protocol Secure (HTTPS) is standard HTTP traffic wrapped inside a TLS tunnel. Without HTTPS, every login form, search query, and cookie travels over public networks in plain text.

### What HTTPS Protects (and What It Doesn't)

HTTPS accomplishes two essential guarantees in transit:

1. **Confidentiality and integrity:** Network intermediaries (such as public Wi-Fi operators or ISPs) cannot read or silently alter page content or submitted form fields.
2. **Server authentication:** A valid certificate trusted by the visitor's browser confirms the server legitimately represents the hostname in the address bar.

However, HTTPS does not sanitize unsafe JavaScript inside your pages or prevent framing attacks. You still need [HTTP security headers](/blog/what-are-security-headers-and-why-they-matter) and properly flagged cookies for defense in depth.

## Common HTTPS & Certificate Mistakes

- **Missing HTTP-to-HTTPS redirect:** Serving HTTPS on `https://yourdomain.com` while leaving `http://yourdomain.com` unredirected exposes first-visit traffic. Verify redirect behavior with the [HTTP Status & Redirect Checker](/tools/http-status-checker).
- **Incomplete certificate chains:** Missing intermediate certificates work in some desktop browsers but fail in mobile clients or API consumers.
- **Short renewal margins or silent expiration:** Certificates from automated authorities like Let's Encrypt typically renew every 60–90 days; if cron or DNS validation breaks silently, the site goes down cleanly only until the expiry timestamp.
- **Mixed content:** Loading images, scripts, or stylesheets over `http://` inside an `https://` page degrades browser trust.

## How to Verify Your SSL/TLS and HTTPS Setup

You can inspect your domain right now using the [SSL & TLS Certificate Checker](/tools/ssl-checker) or run a full posture scan with the [Website Security Checker](/tools/website-security-checker). For detailed guidance on interpreting certificate dates, issuer chains, and protocol support, see the [SSL/TLS Certificates Documentation](/docs/security-checks/ssl-tls-certificates) and configure automated reminders via [Scheduled Scans and Alerts](/docs/monitoring/scheduled-scans-and-alerts).""",
            "category_slug": "ssl-tls",
            "status": "published",
        },
        {
            "title": "What Are Security Headers and Why Do They Matter?",
            "seo_title": "HTTP Security Headers for Website Owners",
            "meta_description": "See how HSTS, Content-Security-Policy, X-Frame-Options, X-Content-Type-Options, and Referrer-Policy protect visitors—plus how to test your live headers.",
            "slug": "what-are-security-headers-and-why-they-matter",
            "excerpt": "Learn how five essential HTTP response headers—HSTS, CSP, X-Frame-Options, X-Content-Type-Options, and Referrer-Policy—defend visitors in the browser.",
            "content": """Whenever a visitor opens your website, your web server or CDN sends back more than HTML: it also returns **HTTP response headers** that tell the browser how to treat that response. Security headers are specific instructions that narrow dangerous browser defaults—helping block clickjacking, MIME-type sniffing, protocol downgrades, and many cross-site scripting (XSS) attacks.

Because headers live in your web server, CDN, or framework configuration rather than inside database records, adding them is often one of the fastest security wins a website owner can make.

## Why HTTPS Alone Is Not Enough

TLS encrypts bytes between your server and the visitor, which stops third parties on the network from spying or tampering in transit. Yet once a page arrives inside the browser, TLS cannot prevent:

- An attacker loading your login screen inside an invisible `<iframe>` (clickjacking).
- A first visit to `http://` being intercepted before any redirect happens (SSL stripping).
- An injected script executing from an untrusted third-party domain (XSS).
- Sensitive query-string tokens leaking in `Referer` headers when users click outbound links.

Defensive HTTP headers close those browser-side gaps.

## Five Essential Security Headers Checked by SiteSecura

SiteSecura's external header check inspects five core response headers on your target URL:

| Header | Primary Threat Mitigated | Baseline Directive Example |
| :--- | :--- | :--- |
| `Strict-Transport-Security` | SSL stripping & accidental HTTP loads | `max-age=31536000; includeSubDomains` |
| `Content-Security-Policy` | XSS & unauthorized external resource loads | `default-src 'self'; object-src 'none';` |
| `X-Frame-Options` | Clickjacking via hidden iframes | `DENY` or `SAMEORIGIN` |
| `X-Content-Type-Options` | MIME-type confusion attacks | `nosniff` |
| `Referrer-Policy` | Sensitive URL path/query leakage | `strict-origin-when-cross-origin` |

### 1. Strict-Transport-Security (HSTS)

HSTS tells compliant browsers to remember that your domain must only be loaded over HTTPS for the duration of `max-age` (commonly `31536000` seconds, or one year). Once a browser caches HSTS, even clicking an old `http://` bookmark switches to `https://` locally before a plain-text request ever leaves the device.

**Rollout tip:** Only add `includeSubDomains` once every subdomain has valid HTTPS, and test with a short `max-age` (such as `300`) before committing to a full year. Read [HTTPS vs SSL vs TLS](/blog/https-vs-ssl-vs-tls-difference) if you are still rolling out HTTPS everywhere.

### 2. Content-Security-Policy (CSP)

CSP defines an explicit allowlist of where scripts, stylesheets, images, fonts, and frames can load from. A strong CSP sharply reduces the impact of XSS by preventing unauthorized inline scripts and unapproved third-party JavaScript domains.

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'self'
```

**Rollout tip:** Avoid deploying an aggressive policy blind on a live site with analytics or tag managers. Start with `Content-Security-Policy-Report-Only`, validate every legitimate asset source, and verify directives in the [CSP Policy Analyzer](/tools/csp-policy-analyzer) and [Content Security Policy Reference](/docs/security-checks/content-security-policy).

### 3. X-Frame-Options

`X-Frame-Options` stops other domains from embedding your pages inside `<frame>` or `<iframe>` elements—preventing clickjacking attacks against login forms or account controls.

```http
X-Frame-Options: SAMEORIGIN
```

Use `DENY` if no external or internal page ever needs to embed your URLs, or `SAMEORIGIN` if your own site embeds widgets from the same origin. Note that modern CSP's `frame-ancestors` directive also controls framing cleanly.

### 4. X-Content-Type-Options

Setting `X-Content-Type-Options: nosniff` prevents browsers from guessing ("MIME-sniffing") the file format of a response differently from its declared `Content-Type`. This stops user-uploaded files or mislabeled assets from being interpreted as executable scripts.

### 5. Referrer-Policy

When a visitor clicks a link from your site to an external website, browsers normally send a `Referer` header. `Referrer-Policy: strict-origin-when-cross-origin` keeps internal analytics intact while sending only the origin (`https://yourdomain.com`), not sensitive page paths or query strings, to third-party domains.

## Safe Rollout Workflow Without Breaking Your Site

1. **Inspect current headers:** Check what your origin and CDN currently return with the [HTTP Security Headers Checker](/tools/security-headers-checker).
2. **Enable safe defaults first:** `X-Content-Type-Options: nosniff`, `Referrer-Policy`, and `X-Frame-Options: SAMEORIGIN` rarely break normal pages.
3. **Stage HSTS and CSP carefully:** Test HSTS with a short `max-age` and test CSP in report-only mode before enforcing.
4. **Re-check after CDN or server changes:** Confirm headers apply to both HTML pages and redirects. Plan strict transport enforcement with [How to Configure HSTS Without Breaking Your Subdomains](/blog/how-to-configure-hsts-without-breaking-subdomains), generate server blocks in the [Security Configuration Snippet Generator](/docs/tools/security-config-generator), review the [HTTP Security Headers Documentation](/docs/security-checks/http-security-headers), or run a full [Website Security Checker](/tools/website-security-checker) scan to see how headers affect your overall score.""",
            "category_slug": "security-headers",
            "status": "published",
        },
        {
            "title": "What Is DMARC? A Practical Guide to Email Security",
            "seo_title": "What Is DMARC? SPF, DKIM & Email Security Guide",
            "meta_description": "Understand how DMARC works with SPF and DKIM to stop domain spoofing, compare p=none, quarantine, and reject, and test your domain's live DNS records.",
            "slug": "what-is-dmarc-guide-to-email-security",
            "excerpt": "Learn how DMARC builds on SPF and DKIM to stop domain spoofing, improve email deliverability, and safely move from monitoring to enforcement.",
            "content": """**DMARC** (Domain-based Message Authentication, Reporting, and Conformance) is a DNS-based email authentication standard that tells receiving mail providers how to verify messages claiming to come from your domain—and what to do when verification fails.

Without DMARC, an attacker does not need access to your server or inbox to send phishing emails that look like they came from `support@yourdomain.com`. For small businesses, that can damage customer trust and cause legitimate invoices or password resets to land in spam.

## Why Email Domains Can Be Spoofed by Default

SMTP—the core protocol behind internet email—was designed without built-in sender identity checks. Much like writing someone else's return address on a paper envelope, any mail server can transmit a message with your domain in the visible `From:` header unless you publish cryptographic and server-level rules in DNS.

## How SPF, DKIM, and DMARC Work Together

DMARC is not a standalone replacement for other records; it builds directly on **SPF** and **DKIM** and adds two crucial pieces: **identifier alignment** and **enforcement reporting**.

| Record | Location in DNS | What It Verifies | Handles Alone? |
| :--- | :--- | :--- | :--- |
| **SPF** | `TXT` at root domain (`@`) | Whether the sending IP is on your authorized server list | Breaks on some forwarding; no reporting or `From:` alignment |
| **DKIM** | `TXT` at `<selector>._domainkey` | Cryptographic signature proving the message wasn't altered | Signatures verify sender key, not `From:` policy enforcement |
| **DMARC** | `TXT` at `_dmarc.yourdomain.com` | Alignment with visible `From:` domain + failure action + reports | Combines SPF/DKIM alignment and sets enforcement policy |

### SPF (Sender Policy Framework)

An SPF record lists the IPs and third-party services (such as Google Workspace, Microsoft 365, or your transactional email provider) allowed to send mail for your domain:

```text
v=spf1 include:_spf.google.com ~all
```

Keep DNS lookups within SPF's 10-lookup limit, and publish only one `v=spf1` record per domain.

### DKIM (DomainKeys Identified Mail)

DKIM signs outbound messages with a private key stored by your mail provider, while publishing the matching public key in DNS under a provider-specific selector (`selector1._domainkey.yourdomain.com`). Notice that passive external scanners cannot guess arbitrary DKIM selector names automatically, so DKIM should be verified inside your DNS and email provider dashboard.

### DMARC Policy Modes: `none` vs. `quarantine` vs. `reject`

Your DMARC `TXT` record at `_dmarc.yourdomain.com` specifies how strictly receiving mail servers handle unaligned or failing mail:

- **`p=none` (Monitor only):** Does not block mail, but sends aggregate XML reports (`rua=mailto:...`) so you can inventory every legitimate system sending as your domain.
- **`p=quarantine` (Filter suspicious mail):** Instructs receivers to send unauthenticated messages to the spam or junk folder while you build confidence.
- **`p=reject` (Full protection):** Instructs receivers to reject unauthenticated messages completely—stopping direct domain spoofing.

Example starter monitoring record:

```text
v=DMARC1; p=none; rua=mailto:dmarc-reports@yourdomain.com; adkim=r; aspf=r
```

## Safe Rollout Path From `p=none` to Enforcement

Jumping straight to `p=reject` on an active business domain can block legitimate newsletters, CRM notifications, or billing emails if those tools aren't yet aligned with SPF and DKIM. Follow a phased rollout:

1. **Inventory every sender:** List your workspace email, helpdesk, storefront, CRM, and billing platforms.
2. **Publish SPF and enable DKIM everywhere:** Ensure each service uses your custom domain DKIM signing where supported.
3. **Start with `p=none` and review reports:** Check aggregate reports for 2–4 weeks until legitimate sources pass consistently.
4. **Move to `p=quarantine` (or staged percentage `pct=25` -> `100`), then `p=reject`.**

## Why Even Non-Sending Domains Need DMARC

If a domain never sends email at all—such as a parked brand domain or redirect domain—publishing `v=spf1 -all` and `v=DMARC1; p=reject;` tells mail providers not to trust *any* email claiming to be from that domain.

## How to Audit Your Domain's Live DNS & Email Records

Check your public SPF and DMARC records immediately with the [Email Security Checker](/tools/email-security-checker) or inspect broader DNS resolution and DNSSEC status with the [DNS & DNSSEC Checker](/tools/dns-checker). To understand how all three email protocols align together, read our [SPF vs DKIM vs DMARC Comparison & Alignment Guide](/blog/spf-vs-dkim-vs-dmarc-comparison-and-alignment-guide), run a complete external audit in the [Website Security Checker](/tools/website-security-checker), and review remediation notes in the [DNS and Email Security Documentation](/docs/security-checks/dns-and-email-security).""",
            "category_slug": "dns-email-security",
            "status": "published",
        },
        {
            "title": "How to Check Your Website Security",
            "seo_title": "How to Check Website Security: 6-Step Guide",
            "meta_description": "Follow a practical step-by-step workflow to check your website's HTTPS, TLS certificates, security headers, cookies, and DNS records—and prioritize fixes safely.",
            "slug": "how-to-check-your-website-security",
            "excerpt": "A practical, step-by-step workflow for auditing HTTPS, HTTP headers, cookies, DNS email records, and response behavior without guesswork.",
            "content": """Checking your website security doesn't require penetration-testing tools or a security engineering background. By auditing the exact public signals browsers, email providers, and automated scanners see, you can spot common misconfigurations early and fix them in priority order.

This walkthrough covers five practical checks you can run in under ten minutes—plus how to turn one-time checks into a repeatable maintenance habit. If you are new to these concepts, start with [What Is Website Security? A Complete Beginner's Guide](/blog/what-is-website-security-beginners-guide).

## Step 1: Verify HTTPS, Certificate Health, and Redirects

Start with transport encryption because every other browser safeguard depends on it:

- Confirm both `http://yourdomain.com` and `http://www.yourdomain.com` redirect cleanly to your primary `https://` origin without loops or unnecessary hops.
- Check certificate validity dates, domain/SAN coverage, issuer chain completeness, and support for TLS 1.2 or TLS 1.3 (while disabling deprecated TLS 1.0/1.1).

**Tools to run:** Test certificate validity in the [SSL & TLS Certificate Checker](/tools/ssl-checker) and trace redirect hops in the [HTTP Status & Redirect Checker](/tools/http-status-checker). For background on what each protocol does, read [HTTPS vs SSL vs TLS: What's the Difference?](/blog/https-vs-ssl-vs-tls-difference).

## Step 2: Inspect HTTP Security Headers

Next, verify whether your live responses return the five defensive browser headers checked by passive scanners:

1. `Strict-Transport-Security` (HSTS)
2. `Content-Security-Policy` (CSP)
3. `X-Frame-Options`
4. `X-Content-Type-Options`
5. `Referrer-Policy`

Check both your homepage and important application routes (such as login or checkout URLs), because CDN rules or reverse proxies sometimes attach headers inconsistently across paths.

**Tool to run:** Inspect live response headers with the [HTTP Security Headers Checker](/tools/security-headers-checker) or dig deeper into CSP rules with the [CSP Policy Analyzer](/tools/csp-policy-analyzer).

## Step 3: Check Session and Application Cookie Flags

If your website sets cookies—whether for customer logins, shopping carts, or CSRF tokens—check how those `Set-Cookie` headers are configured:

- **`Secure`:** Ensures the cookie is only transmitted over encrypted HTTPS connections.
- **`HttpOnly`:** Prevents JavaScript from reading sensitive session cookies via `document.cookie`.
- **`SameSite` (`Lax` or `Strict`):** Helps mitigate cross-site request forgery attacks.

If your static site sets no cookies at all, SiteSecura marks cookie security as **Not Applicable** with zero score penalty. See the [Cookie Security Flags Documentation](/docs/security-checks/cookie-security-flags) for implementation examples.

## Step 4: Audit DNS, SPF, and DMARC Records

Security extends beyond port 443. Check your domain's public DNS records to make sure attackers cannot spoof your email or quietly tamper with resolution:

- Verify an active `SPF` record (`v=spf1 ...`) covering legitimate senders.
- Confirm a `DMARC` record exists at `_dmarc.yourdomain.com` and plan a path from `p=none` monitoring toward `p=quarantine` or `p=reject` (see [What Is DMARC?](/blog/what-is-dmarc-guide-to-email-security)).
- Verify DKIM selectors directly inside your DNS/email provider dashboard, since passive external scans cannot guess provider-specific selector names.
- Check whether `DNSSEC` (`DNSKEY`) is enabled at your DNS host.

**Tools to run:** Run the [Email Security Checker](/tools/email-security-checker) and [DNS & DNSSEC Checker](/tools/dns-checker).

## Step 5: Run a Full Passive Baseline Scan and Interpret the Score

Individual checks are great for targeted debugging, while an all-in-one baseline gives you a single prioritized summary. Run your domain through the [Website Security Checker](/tools/website-security-checker), which evaluates five weighted categories on a **0–100 scale** (starting at 100 and deducting points per finding):

| Score Range | Risk Classification | What to Do Next |
| :--- | :--- | :--- |
| **90–100** | Excellent | Maintain monitoring for certificate renewals and header drift |
| **75–89** | Good | Address remaining medium/low header or DNS hardening items |
| **60–74** | Medium Risk | Prioritize missing HTTPS/HSTS, cookie flags, or DMARC alignment |
| **40–59** | High Risk | Fix critical TLS, plain HTTP, or core security exposures promptly |
| **0–39** | Critical Risk | Remediate urgent transport, certificate, or severe configuration failures |

Keep in mind what a score represents: it measures your public external configuration accurately, not internal application code, database permissions, or CMS plugin vulnerabilities. Learn full category weights in [Understanding Security Scores](/docs/getting-started/understanding-security-scores).

## Step 6: Turn One-Time Audits Into Ongoing Monitoring

Configurations drift over time—hosting migrations drop security headers, DNS edits break SPF records, and automated TLS renewals can fail unnoticed. Scheduling recurring checks catches regressions before browsers or customers notice them. Review [Scheduled Scans and Alerts](/docs/monitoring/scheduled-scans-and-alerts), explore [Automated Background Monitoring](/features/automated-monitoring) or [Website Security for Small Businesses](/solutions/small-businesses), or start with [Running Your First Security Scan](/docs/getting-started/first-security-scan) to keep your public baseline continuously verified.""",
            "category_slug": "security-guides",
            "status": "published",
        },
        {
            "title": "SSL Certificate Errors Explained: Causes, Browser Warnings, and Step-by-Step Fixes",
            "seo_title": "SSL Certificate Errors: Causes & Step-by-Step Fixes",
            "meta_description": "Understand common SSL certificate errors, browser warnings, expired certificates, hostname mismatches, and practical steps to restore trusted HTTPS connections.",
            "slug": "ssl-certificate-errors-explained-causes-and-fixes",
            "excerpt": "Decode browser SSL warnings like NET::ERR_CERT_DATE_INVALID and SSL_ERROR_BAD_CERT_DOMAIN, fix broken intermediate certificate chains, and prevent silent renewal lapses.",
            "category_slug": "ssl-tls",
            "tag_slugs": ["ssl-tls", "https", "website-security"],
            "status": "published",
            "faqs": [
                {
                    "question": "Why does my website show 'Your connection is not private' when my SSL certificate is active?",
                    "answer": "This warning commonly happens when the intermediate Certificate Authority (CA) chain is omitted by the web server (serving cert.pem instead of fullchain.pem), or when the certificate's Subject Alternative Names (SAN) do not match the requested hostname such as www versus apex.",
                },
                {
                    "question": "What does the error code NET::ERR_CERT_DATE_INVALID mean?",
                    "answer": "NET::ERR_CERT_DATE_INVALID indicates that the certificate's valid date window does not match the current clock. Either the certificate has passed its Not After expiration date, its Not Before timestamp is in the future, or the visitor's local system clock is incorrect.",
                },
                {
                    "question": "What is the difference between cert.pem and fullchain.pem in Certbot?",
                    "answer": "cert.pem contains only your leaf server certificate. fullchain.pem concatenates your leaf certificate with the required intermediate CA chain. Web servers like Nginx and modern Apache should serve fullchain.pem so mobile devices and clean browsers can verify trust.",
                },
                {
                    "question": "Does a valid SSL certificate guarantee that my website cannot be hacked?",
                    "answer": "No. An SSL/TLS certificate validates server identity and encrypts network traffic in transit between browser and server. It does not patch application code bugs, weak admin passwords, vulnerable plugins, or server misconfigurations.",
                },
                {
                    "question": "How far in advance should SSL certificates be renewed?",
                    "answer": "Best practice is to automate renewals well before expiration—for example, standard ACME clients like Certbot begin attempting renewal 30 days before a 90-day certificate expires—and to maintain external expiration alerts at 30 and 14 days remaining.",
                },
            ],
            "content": """When visitors see a full-screen browser warning reading **"Your connection is not private"** or **"Potential Security Risk Ahead,"** trust drops immediately. Behind those warnings is a specific failure during the **Transport Layer Security (TLS)** handshake on port 443—most often an expired certificate, a hostname mismatch, a missing intermediate certificate chain, or an unsupported protocol version.

This guide breaks down the exact browser error codes across Chrome and Firefox, explains why each failure occurs, and shows how to diagnose and fix server-side certificate issues safely.

## How Browsers Validate SSL/TLS Certificates

During the HTTPS handshake, your server presents an **X.509 digital certificate**. Before displaying HTML, browsers perform five checks:

1. **Date Validity:** Current UTC time falls between `Not Before` and `Not After`.
2. **Hostname / SAN Matching:** The requested domain appears in the certificate's **Subject Alternative Name (SAN)** extension.
3. **Chain of Trust:** The leaf certificate traces cryptographically through intermediate CAs to a trusted Root CA in the client's store.
4. **Revocation Status:** The certificate has not been revoked via OCSP or CRL.
5. **Protocol & Cipher Support:** Both sides negotiate TLS 1.2 or TLS 1.3 cleanly.

## Decoding Common Browser Error Codes

| Chrome / Firefox Error Code | Primary Root Cause | First Diagnostic Step |
| :--- | :--- | :--- |
| `NET::ERR_CERT_DATE_INVALID` / `SEC_ERROR_EXPIRED_CERTIFICATE` | Certificate expired, not yet active, or client device clock skewed | Check live expiry date; run renewal and reload web server |
| `NET::ERR_CERT_COMMON_NAME_INVALID` / `SSL_ERROR_BAD_CERT_DOMAIN` | Requested hostname omitted from SAN list (often `www` vs. apex) | Reissue certificate covering both apex and subdomains |
| `NET::ERR_CERT_AUTHORITY_INVALID` / `SEC_ERROR_UNKNOWN_ISSUER` | Self-signed cert or missing intermediate CA certificate | Configure `fullchain.pem` instead of `cert.pem` |
| `NET::ERR_CERT_REVOKED` / `SEC_ERROR_REVOKED_CERTIFICATE` | Issuing CA revoked the certificate | Generate fresh keys and reissue immediately |
| `ERR_SSL_VERSION_OR_CIPHER_MISMATCH` / `SSL_ERROR_UNSUPPORTED_VERSION` | Server offers only deprecated TLS 1.0/1.1 or incompatible ciphers | Enable TLS 1.2 and TLS 1.3 in server TLS settings |

## Root Cause 1: Certificate Expiration

Automated Certificate Authorities such as Let's Encrypt issue certificates with **90-day lifetimes** (while CA/Browser Forum rules cap publicly trusted certificates well short of multi-year windows). If a renewal timer fails or an ACME DNS challenge breaks silently, the site keeps operating normally until the exact second `Not After` expires—then fails abruptly for all visitors.

Also remember to **reload** the web server after renewal: renewing files on disk does nothing if Nginx, Apache, or a load balancer continues serving an old certificate cached in memory.

## Root Cause 2: Hostname Mismatch and SAN Boundaries

Under RFC 6125, modern browsers ignore the legacy `Common Name (CN)` attribute and validate exclusively against the **Subject Alternative Name (SAN)** extension:

- **Apex vs. `www` mismatch:** A certificate issued solely for `example.com` fails when a user visits `https://www.example.com`. Include both hostnames in the SAN list.
- **Wildcard limits:** A wildcard `*.example.com` matches `api.example.com` and `www.example.com`, but it does **not** cover the bare apex `example.com` or deeper levels like `dev.api.example.com`. Include both `example.com` and `*.example.com`.

## Root Cause 3: Missing Intermediate Certificates (`cert.pem` vs. `fullchain.pem`)

A recurring headache is seeing a site work on desktop Chrome while failing on mobile Safari, Android, or `curl` with `NET::ERR_CERT_AUTHORITY_INVALID` / `SEC_ERROR_UNKNOWN_ISSUER`.

This happens when a server sends only the leaf certificate (`cert.pem`) without the intermediate CA bundle (`chain.pem`):

- Desktop browsers sometimes mask missing intermediates via **Authority Information Access (AIA)** background fetches or local intermediate caches.
- Mobile browsers, Firefox, and strict API clients refuse unchained leaves immediately.

Always point your web server to **`fullchain.pem`** (leaf + intermediates), keeping `privkey.pem` readable only by root (`0600`).

## Root Cause 4: Self-Signed Certificates & Client Clock Skew

- **Self-signed / local dev CAs:** OpenSSL self-signed certificates work on `localhost`, never on public production sites. Always use a publicly trusted CA.
- **Client clock skew:** Suppose an example certificate is valid from October 1 to December 30, while a visitor's laptop clock has drifted back by years after a battery reset. The browser compares local clock time against `Not Before` and triggers `NET::ERR_CERT_DATE_INVALID` even though the server certificate is healthy. Testing from a second network/device confirms quickly whether the fault is local or server-side.

## Root Cause 5: Protocol Mismatch vs. Certificate Failure

`ERR_SSL_VERSION_OR_CIPHER_MISMATCH` means the TLS handshake failed protocol or cipher negotiation—not necessarily that your X.509 certificate expired. Disabling deprecated SSLv3, TLS 1.0, and TLS 1.1 while enabling TLS 1.2 and TLS 1.3 resolves this error without needing a new certificate.

## Server Remediation Examples (Nginx & Apache)

### Nginx (`fullchain.pem` + Modern TLS Protocols)

Note: Nginx `1.25.1+` deprecates `listen 443 ssl http2;` in favor of a separate `http2 on;` directive. Older Nginx builds use `listen 443 ssl http2;`.

```nginx
server {
    listen 443 ssl;
    http2 on;
    server_name example.com www.example.com;

    # Serve fullchain.pem (leaf + intermediate CAs), not cert.pem
    ssl_certificate /etc/letsencrypt/live/example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/example.com/privkey.pem;

    # Enable modern TLS protocols only
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_prefer_server_ciphers off;
}
```

### Apache (`httpd.conf` / VirtualHost)

On Apache `2.4.8+`, `SSLCertificateFile` accepts `fullchain.pem` directly:

```apache
<VirtualHost *:443>
    ServerName example.com
    ServerAlias www.example.com

    SSLEngine on
    SSLCertificateFile /etc/letsencrypt/live/example.com/fullchain.pem
    SSLCertificateKeyFile /etc/letsencrypt/live/example.com/privkey.pem

    SSLProtocol all -SSLv3 -TLSv1 -TLSv1.1
</VirtualHost>
```

For environment-specific cipher suite tuning matching your OpenSSL version, consult the [Mozilla SSL Configuration Generator](https://ssl-config.mozilla.org/).

## Automating Renewals & Deploy Hooks Safely

```bash
# Test ACME renewal cleanly without overwriting live certs
sudo certbot renew --dry-run

# Verify systemd timer activity
sudo systemctl list-timers | grep certbot

# Reload Nginx only when a certificate actually renews
sudo certbot renew --deploy-hook "systemctl reload nginx"
```

## Diagnosing SSL Health With SiteSecura (and Scope Limits)

Inspect your live certificate and redirects proactively rather than waiting for user reports:

- **[SSL & TLS Certificate Checker](/tools/ssl-checker):** Checks certificate validity, expiration countdown, issuer CA, SAN coverage, and TLS protocol support on port 443.
- **[HTTP Status & Redirect Checker](/tools/http-status-checker):** Confirms `http://` variants redirect cleanly to `https://` without redirect loops or insecure downgrades.
- **[Website Security Checker](/tools/website-security-checker):** Evaluates HTTPS/TLS alongside response headers, cookies, and DNS posture.

Keep an essential security distinction in mind: passing an SSL/TLS check proves that your transport layer encrypts traffic and authenticates your domain name—it does **not** prove your application code, admin accounts, or server packages are free of vulnerabilities. Review [HTTPS vs SSL vs TLS](/blog/https-vs-ssl-vs-tls-difference), the [SSL/TLS Certificates Documentation](/docs/security-checks/ssl-tls-certificates), and [Automated Scheduled Scans & Alerts](/docs/monitoring/scheduled-scans-and-alerts) for ongoing certificate tracking.""",
        },
        {
            "title": "Content Security Policy (CSP) Explained: A Practical Guide for Web Developers",
            "seo_title": "Content Security Policy (CSP) Guide for Developers",
            "meta_description": "Learn how Content Security Policy works, understand CSP directives and nonces, test Report-Only policies, and deploy safer browser security rules.",
            "slug": "content-security-policy-csp-guide-for-developers",
            "excerpt": "Master W3C CSP directives, fallback mechanics, cryptographic nonces, Content-Security-Policy-Report-Only testing, and Nginx header inheritance.",
            "category_slug": "security-headers",
            "tag_slugs": ["security-headers", "web-security", "csp"],
            "status": "published",
            "faqs": [
                {
                    "question": "What is the difference between default-src and script-src in CSP?",
                    "answer": "default-src acts as the fallback for fetch directives that are not explicitly declared. If you define script-src, the browser uses script-src strictly for scripts and ignores default-src for script execution. Certain document/navigation directives like base-uri, form-action, and frame-ancestors never fall back to default-src.",
                },
                {
                    "question": "Why is using 'unsafe-inline' risky in a Content Security Policy?",
                    "answer": "'unsafe-inline' allows the browser to execute inline script blocks and inline DOM event handlers such as onclick or onload. Because Cross-Site Scripting (XSS) payloads frequently rely on injected inline scripts, allowing 'unsafe-inline' without a nonce or hash disables CSP's primary XSS protection.",
                },
                {
                    "question": "How do cryptographic nonces work with 'unsafe-inline'?",
                    "answer": "The server generates a fresh random token on every HTTP response, sends it in script-src 'nonce-<token>', and puts the matching nonce attribute on trusted script tags. In CSP Level 2 and Level 3 browsers, seeing a valid nonce or hash causes the browser to ignore 'unsafe-inline' automatically while older browsers fall back cleanly.",
                },
                {
                    "question": "Can Content Security Policy prevent SQL injection?",
                    "answer": "No. CSP is a browser-side defense governing where the browser can load and execute client resources. It cannot protect backend database queries, server authentication checks, or API authorization logic.",
                },
                {
                    "question": "How can I test a strict CSP safely without breaking live pages?",
                    "answer": "Start by sending Content-Security-Policy-Report-Only instead of the enforcing Content-Security-Policy header. Browsers log every policy violation to your reporting endpoint so you can audit third-party scripts and widgets before enforcing blocks.",
                },
            ],
            "content": """**Content Security Policy (CSP)** is an HTTP response header that instructs modern browsers which sources are trusted to load and execute scripts, stylesheets, images, fonts, frames, and network connections. By defining explicit allowlists—or requiring per-request cryptographic nonces—CSP creates a critical browser-level defense against Cross-Site Scripting (XSS) and data injection.

Even when frameworks like React automatically encode JSX output, third-party dependencies, CMS plugins, and dynamic DOM sinks can still expose XSS vectors. CSP narrows what an injected script can run or exfiltrate inside the user's browser.

## How Content Security Policy Operates in the Browser

When a page arrives with a `Content-Security-Policy` header, the browser attaches those rules to the document's security context. Whenever the parser encounters `<script>`, `<link>`, `<img>`, `<iframe>`, or a `fetch()` call:

- **Trusted origin / matching nonce or hash:** The browser fetches and executes the resource normally.
- **Policy violation:** The browser blocks the load or script execution, prints a console error, and optionally sends a JSON telemetry report to your reporting endpoint.

## Core W3C CSP Level 3 Directives

### Fetch Directives

| Directive | Resources Controlled | Practical Baseline Example |
| :--- | :--- | :--- |
| `default-src` | Fallback for undeclared fetch directives | `default-src 'self'` |
| `script-src` | Valid JavaScript sources & execution policies | `script-src 'self' 'nonce-<PER_REQUEST_NONCE>'` |
| `style-src` | Stylesheet origins and inline `<style>` rules | `style-src 'self'` |
| `img-src` | Images (`<img>`, CSS backgrounds, favicons) | `img-src 'self' data: https://cdn.example.com` |
| `font-src` | Web fonts loaded via `@font-face` | `font-src 'self'` |
| `connect-src` | `fetch()`, XHR, WebSockets, `sendBeacon` endpoints | `connect-src 'self' https://api.example.com` |
| `object-src` | Legacy embedded objects (`<object>`, `<embed>`) | `object-src 'none'` |
| `frame-src` | Allowed origins for child `<iframe>` embeds | `frame-src 'self'` |

### Document & Navigation Directives (Do NOT Fall Back to `default-src`)

Under W3C CSP Level 3, three high-value boundary directives **never** inherit from `default-src` and must be declared explicitly:

- **`base-uri 'self'` (or `'none'`):** Prevents attackers from injecting `<base href="https://evil.example">` to hijack relative `<script>` URLs.
- **`form-action 'self'`:** Restricts where HTML `<form>` submissions can post data.
- **`frame-ancestors 'self'` (or `'none'`):** Replaces legacy `X-Frame-Options` for clickjacking protection. Note that `frame-ancestors` **must** be delivered as an HTTP header—`<meta http-equiv="Content-Security-Policy">` tags ignore it.

## Fallback and Inheritance Mechanics

Remember two rules when debugging unexpected blocks:
1. Setting `script-src` completely overrides `default-src` for JavaScript—it does not merge with `default-src`.
2. Leaving out `connect-src` causes `fetch()` calls to inherit `default-src` automatically; leaving out `base-uri`, `form-action`, or `frame-ancestors` leaves those capabilities unrestricted by CSP.

## Why `'unsafe-inline'` and `'unsafe-eval'` Weaken CSP

Adding `'unsafe-inline'` to `script-src` lets every inline `<script>` tag and inline event handler (`onload`, `onclick`) run indiscriminately—meaning CSP can no longer distinguish your analytics snippet from an injected XSS payload. Similarly, `'unsafe-eval'` permits string-to-code execution via `eval()` and `new Function()`. Avoid `'unsafe-inline'` and `'unsafe-eval'` in production scripts whenever possible.

## Modern Strict CSP: Per-Request Nonces, Hashes, and `'strict-dynamic'`

Instead of relying on `'unsafe-inline'`, use per-request nonces or deterministic hashes:

### 1. Cryptographic Nonces (Generated Fresh on Every Request)

A nonce ("number used once") must be generated by a cryptographically secure random generator (`crypto.randomBytes(16).toString('base64')`) on **every single uncached HTTP response**:

```http
# Generate a new <PER_REQUEST_NONCE> dynamically on every response — NEVER hardcode or cache static HTML with a fixed nonce
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-<PER_REQUEST_NONCE>'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self';
```

Matching HTML script tag for that response:

```html
<script nonce="<PER_REQUEST_NONCE>">
  console.log("Trusted request-scoped script running.");
</script>
```

Never reuse a static nonce across requests or serve CDN-cached HTML containing a fixed nonce: if an attacker can predict or observe the cached token once, they can inject matching `<script nonce="...">` tags cleanly.

### 2. SHA-256 Hashes (Great for Static Pages Without SSR Nonces)

If you deploy static HTML where per-request nonce injection isn't available, allow specific inline blocks by SHA-256 digest:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'sha256-47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=';
```

### 3. `'strict-dynamic'` for Tag Managers and Dynamic Loaders

Pairing a nonce with `'strict-dynamic'` lets a trusted root script load child scripts dynamically without fragile third-party domain allowlists (note that modern browsers ignore `'unsafe-inline'` and scheme/host allowlists in `script-src` once `'nonce-...'` or `'strict-dynamic'` is present).

## Staged Deployment Using `Content-Security-Policy-Report-Only`

Never switch a strict CSP straight into enforcement on a busy storefront or app. Test with `Content-Security-Policy-Report-Only` first:

```http
Reporting-Endpoints: csp-endpoint="https://example.com/api/csp-reports"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' https://cdn.example.com; object-src 'none'; report-to csp-endpoint; report-uri /api/csp-reports;
```

1. Serve **`Content-Security-Policy-Report-Only`** alongside `Reporting-Endpoints` / `report-to` (and legacy `report-uri` for older browsers during transition).
2. Watch telemetry logs for 7–14 days to discover legitimate analytics, payment frames, and CDN fonts.
3. Refine directives or adopt hashes/nonces for inline code.
4. Rename the header to **`Content-Security-Policy`** to begin blocking violations (you can even keep running a stricter `Report-Only` policy alongside a baseline enforcing header!).

## Server Examples: Nginx and Apache

Avoid blindly pasting `'unsafe-inline'` into `style-src` as a default. Keep styles in external CSS files (`style-src 'self'`), or apply targeted SHA-256 hashes/nonces for inline style blocks if a UI library injects them.

### Nginx (`add_header` Inheritance Trap)

In Nginx, adding **any** `add_header` directive inside a child `location { ... }` block silently cancels all `add_header` directives inherited from the parent `server` block! Keep security headers in an included snippet file (`include /etc/nginx/snippets/security-headers.conf;`) wherever a location block sets its own `add_header`:

```nginx
# /etc/nginx/snippets/security-headers.conf
add_header Content-Security-Policy "default-src 'self'; script-src 'self' https://cdn.example.com; style-src 'self'; font-src 'self'; img-src 'self' data: https:; connect-src 'self' https://api.example.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self';" always;
add_header X-Frame-Options "SAMEORIGIN" always;
```

### Apache (`httpd.conf` / `.htaccess` with `mod_headers`)

```apache
<IfModule mod_headers.c>
    Header always set Content-Security-Policy "default-src 'self'; script-src 'self' https://cdn.example.com; style-src 'self'; font-src 'self'; img-src 'self' data: https:; connect-src 'self' https://api.example.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'self';"
    Header always set X-Frame-Options "SAMEORIGIN"
</IfModule>
```

*(Note: verify `mod_headers` is enabled and test in staging first—some CMS/CDN setups merge or append duplicate headers.)*

## Common CSP Pitfalls

| Mistake | Security or Functional Impact | Fix |
| :--- | :--- | :--- |
| Reusing a static `'nonce-...'` | Predictable token lets attackers bypass script restrictions | Generate a fresh 128-bit+ random nonce per uncached HTTP response |
| Unquoted keywords (`script-src self`) | Browser interprets `self` as hostname `http://self` | Always quote `'self'`, `'none'`, `'strict-dynamic'` |
| Permissive schemes (`https:` in `script-src`) | Allows attacker scripts hosted on any HTTPS domain | Allowlist specific FQDNs, nonces, or hashes instead |
| `data:` inside `script-src` | Enables `data:text/javascript,...` XSS payloads | Keep `data:` strictly out of `script-src` |
| Omitting `base-uri` & `form-action` | Attackers inject `<base>` or redirect forms off-site | Always declare `base-uri 'self'; form-action 'self';` |

## Testing Your Policy With SiteSecura

Before deploying to production, test your policy in SiteSecura's **[CSP Policy Analyzer](/tools/csp-policy-analyzer)**:
- **Mode A (Offline Paste):** Analyzes raw CSP policy text directly in your browser without outbound network calls.
- **Mode B (Live URL Fetch):** Inspects active `Content-Security-Policy` headers returned by your live HTTPS domain with built-in SSRF checks.

Pair CSP inspection with the **[HTTP Security Headers Checker](/tools/security-headers-checker)**, **[Website Security Checker](/tools/website-security-checker)**, [Security Headers Overview](/blog/what-are-security-headers-and-why-they-matter), and the [Content Security Policy Reference](/docs/security-checks/content-security-policy).""",
        },
        {
            "title": "SPF vs DKIM vs DMARC: Complete Comparison & Alignment Guide",
            "seo_title": "SPF vs DKIM vs DMARC: Comparison & Alignment Guide",
            "meta_description": "Compare SPF, DKIM, and DMARC, understand domain alignment and email forwarding, and learn how to configure email authentication more reliably.",
            "slug": "spf-vs-dkim-vs-dmarc-comparison-and-alignment-guide",
            "excerpt": "Compare how SPF, DKIM, and DMARC protect different layers of email, why identifier alignment matters, and how to roll out DMARC enforcement without breaking mail.",
            "category_slug": "dns-email-security",
            "tag_slugs": ["dns-security", "email-security", "dmarc"],
            "status": "published",
            "faqs": [
                {
                    "question": "Can I use DMARC without configuring SPF or DKIM first?",
                    "answer": "No. DMARC evaluates policy and alignment on top of SPF and DKIM. For an email to pass DMARC, at least one of SPF or DKIM must pass authentication and align with the organizational domain in the visible From: header.",
                },
                {
                    "question": "Why does SPF often fail when an email is automatically forwarded?",
                    "answer": "SPF checks the connecting IP address of the mail server currently delivering the message. When a mailbox forwards an email to another provider, the forwarding server's IP is rarely authorized in the original sender's SPF record, so SPF fails. DKIM usually survives forwarding because its signature travels inside the headers.",
                },
                {
                    "question": "What is the 10-DNS-lookup limit in SPF?",
                    "answer": "RFC 7208 restricts SPF evaluation to 10 DNS queries triggered by mechanisms such as include:, a, mx, ptr, exists:, and redirect=. Exceeding 10 lookups (or publishing more than one v=spf1 TXT record) produces an SPF PermError.",
                },
                {
                    "question": "What is the difference between relaxed and strict DMARC alignment?",
                    "answer": "In relaxed alignment (aspf=r, adkim=r — the default), subdomains match the parent organizational domain (mail.example.com aligns with example.com). Strict alignment (aspf=s, adkim=s) requires an exact domain match between the authenticating identity and the visible From: header.",
                },
                {
                    "question": "Why can't every automated scanner discover DKIM records automatically?",
                    "answer": "DKIM public keys live on selector-specific subdomains such as selector1._domainkey.example.com or google._domainkey.example.com. Because selectors vary by email vendor and custom naming, passive domain scanners without an email sample or selector list cannot reliably detect every DKIM key from DNS alone.",
                },
            ],
            "content": """Email authentication relies on three complementary DNS standards—**SPF**, **DKIM**, and **DMARC**—because SMTP (`RFC 5321`) originally included no built-in proof that the visible `From:` address belongs to the sender. Each protocol verifies a different part of an email transaction, and only together do they block direct domain spoofing reliably.

## Why Every Email Has Two Sender Identities

Every SMTP message carries two distinct sender fields:
1. **Envelope Sender (`Return-Path` / `MAIL FROM`):** Used between servers for routing and bounce messages; normally hidden from recipients.
2. **Header Sender (`From:`):** The visible display address shown in Gmail, Outlook, and Apple Mail.

Without authentication, any server can send an email claiming `From: billing@yourdomain.com`. SPF, DKIM, and DMARC close that gap layer by layer.

## Side-by-Side Comparison: SPF vs. DKIM vs. DMARC

| Feature | SPF (RFC 7208) | DKIM (RFC 6376) | DMARC (RFC 7489) |
| :--- | :--- | :--- | :--- |
| **Core Mechanism** | Authorized IP & sender allowlist | Asymmetric cryptographic signature | Policy enforcement & `From:` alignment |
| **DNS Location** | Apex TXT (`example.com`) | `<selector>._domainkey.example.com` | `_dmarc.example.com` |
| **Domain Checked** | `Return-Path` envelope domain | `d=` domain inside `DKIM-Signature` | Visible `From:` header domain |
| **Survives Forwarding?** | No (forwarder IP differs) | Yes (unless body/headers altered) | Yes (when aligned DKIM survives) |
| **Stops Visible Spoofing?** | No (doesn't check `From:`) | No (lacks receiver block policy) | Yes (`p=quarantine` or `p=reject`) |
| **Aggregate Reporting?** | No | No | Yes (`rua=` XML reports) |

## SPF (Sender Policy Framework): Authorizing Sending Servers

Published as a `TXT` record at your domain root, SPF lists which IPs and mail providers may send mail on your domain's behalf:

```dns
example.com. IN TXT "v=spf1 include:_spf.google.com ip4:198.51.100.4 ~all"
```

### Key SPF Operational Rules
- **Single record only:** Publishing **two** separate `v=spf1` TXT records on the same domain triggers an immediate `PermError`. Merge all authorized senders into one string.
- **RFC 7208 10-DNS-lookup ceiling:** Mechanisms like `include:`, `a`, `mx`, `ptr`, `exists:`, and `redirect=` trigger extra DNS queries (including nested includes). Exceeding **10 lookups** (or `2` void `NXDOMAIN` lookups) returns `SPF PermError`, breaking authentication. Direct `ip4:` and `ip6:` entries cost zero lookups.
- **No visibility on `From:`:** SPF checks `Return-Path`, not the visible `From:` address seen by users.

## DKIM (DomainKeys Identified Mail): Cryptographic Message Integrity

DKIM proves that a message was cryptographically signed by the domain's private key and that signed headers and body text were not altered in transit:

- The sending server signs the email and attaches a `DKIM-Signature:` header (`d=example.com; s=google; ...`).
- Receiving servers query DNS at `<selector>._domainkey.<domain>` (for example, `google._domainkey.example.com`) to fetch the public key (prefer 2048-bit RSA or Ed25519 keys where supported).

**Important Passive Scanning Limitation:** Unlike apex SPF (`example.com`) or `_dmarc.example.com`, DKIM selectors are chosen by each provider or administrator. No passive external domain scanner can automatically guess every possible selector name across arbitrary mail vendors—verify active DKIM keys directly inside your DNS host and mail provider settings.

## DMARC: Alignment, Policy Enforcement & Aggregate Reporting

DMARC ties SPF and DKIM directly to the visible **`From:`** address and tells receiving mail servers how to handle failures:

```dns
_dmarc.example.com. IN TXT "v=DMARC1; p=none; rua=mailto:dmarc-reports@example.com; aspf=r; adkim=r"
```

### Understanding Identifier Alignment

For DMARC to **Pass**, passing raw SPF or DKIM is not enough—the domain authenticated by SPF (`Return-Path`) or DKIM (`d=`) must **align** with the visible `From:` domain:

- **Relaxed alignment (`aspf=r`, `adkim=r` — default):** Organizational domains match (`mail.example.com` aligns with `example.com`).
- **Strict alignment (`aspf=s`, `adkim=s`):** Exact domain match required with no subdomain differences.

### Policy Modes (`p=`)
- **`p=none`:** Monitoring only; delivers failing mail and sends daily aggregate XML reports (`rua=`). *(Note: most major providers disable forensic `ruf=` reports for privacy reasons, so monitor `rua=` feeds.)*
- **`p=quarantine`:** Routes unauthenticated/unaligned mail to spam/junk folders (supports gradual rollout with `pct=`).
- **`p=reject`:** Blocks failing mail outright—stopping direct `From:` spoofing.

## Email Forwarding, Mailing Lists, and ARC

Because forwarders relay mail from their own IP addresses, raw SPF breaks on forwarded mail while DKIM survives unless a mailing list modifies message headers or appends footers. **ARC (Authenticated Received Chain — RFC 8617)** allows intermediaries to preserve prior SPF/DKIM/DMARC evaluation results cleanly.

## Safe 4-Stage Rollout From `p=none` to `p=reject`

1. **Publish `p=none` with `rua=` reports:** Audit every legitimate sender (workspace mail, helpdesk, billing, marketing ESPs) for 2–4 weeks.
2. **Fix SPF and enable DKIM on every sender:** Ensure third-party senders sign with custom DKIM domains matching your `From:` domain.
3. **Move to `p=quarantine` (`pct=25` -> `100`):** Monitor reports for unexpected legitimate failures.
4. **Enforce `p=reject`:** Lock down your domain against spoofing (and set `v=spf1 -all` + `p=reject` on parked non-sending domains too).

Remember also: while major providers like Google and Yahoo enforce SPF/DKIM/DMARC requirements for bulk senders, valid authentication records do not guarantee inbox placement by themselves—reputation, consent, and content quality still matter.

## Auditing Domain Authentication With SiteSecura

Inspect your live public DNS posture with SiteSecura's free tools:
- **[Email Security Checker](/tools/email-security-checker):** Checks live `v=spf1` TXT and `_dmarc` DNS records, extracts your DMARC policy mode (`p=none`/`quarantine`/`reject`), inspects MX routing records, and transparently explains why selector-dependent DKIM requires provider-side verification.
- **[DNS & DNSSEC Checker](/tools/dns-checker):** Inspects live `A`, `AAAA`, `MX`, `NS`, `TXT`, `CAA`, and `DNSSEC` (`DNSKEY`) records.
- **[Website Security Checker](/tools/website-security-checker):** Audits email authentication alongside HTTPS/TLS, HTTP headers, and cookie flags.

Read [What Is DMARC? A Practical Guide to Email Security](/blog/what-is-dmarc-guide-to-email-security) and the [DNS & Email Security Documentation](/docs/security-checks/dns-and-email-security) for next steps.""",
        },
        {
            "title": "How to Fix HTTP Not Redirecting to HTTPS Without Creating Redirect Loops",
            "seo_title": "Fix HTTP Not Redirecting to HTTPS Without Loops",
            "meta_description": "Learn how to fix HTTP not redirecting to HTTPS cleanly in Nginx, Apache, and behind reverse proxies or CDNs without causing redirect loops or chains.",
            "slug": "how-to-fix-http-not-redirecting-to-https",
            "excerpt": "Step-by-step configurations to force HTTP-to-HTTPS 301/308 redirects in Nginx, Apache, and reverse proxy setups—while avoiding infinite redirect loops and multi-hop chains.",
            "category_slug": "ssl-tls",
            "tag_slugs": ["ssl-tls", "https", "redirects", "website-security"],
            "status": "published",
            "faqs": [
                {
                    "question": "Should HTTP to HTTPS redirects use 301 Moved Permanently or 308 Permanent Redirect?",
                    "answer": "301 is universally supported for standard website GET navigation and SEO signals. 308 is also a permanent redirect, with the stricter guarantee that clients preserve the original HTTP method (such as POST) rather than rewriting it to GET.",
                },
                {
                    "question": "Why does forcing HTTPS cause ERR_TOO_MANY_REDIRECTS behind a CDN or reverse proxy?",
                    "answer": "An infinite redirect loop usually happens when TLS terminates at the CDN or load balancer, which then forwards plain HTTP (or Flexible SSL) traffic back to your origin server. If your origin server checks only its local scheme and sends another HTTPS redirect, the proxy and origin loop forever.",
                },
                {
                    "question": "Is it safe to redirect based on any incoming X-Forwarded-Proto header?",
                    "answer": "No. Arbitrary clients on the internet can spoof X-Forwarded-Proto directly if your origin server is publicly reachable. Only trust forwarded protocol headers when your origin blocks direct non-proxy access or validates the trusted proxy IP ranges explicitly.",
                },
                {
                    "question": "Should http://example.com redirect straight to https://www.example.com in a single hop?",
                    "answer": "Yes. Consolidating protocol upgrades and www canonicalization into a single permanent redirect reduces round-trip latency and crawl waste compared to two-hop chains.",
                },
            ],
            "content": """If someone types your domain without `https://` or follows an older `http://` link, your server must immediately upgrade that connection with a permanent redirect. When port 80 responds with `200 OK` over plain HTTP—or bounces endlessly between HTTP and HTTPS—visitors face cleartext traffic exposure, search engines split canonical signals, and SiteSecura flags a missing HTTPS redirect finding.

Fixing HTTP-to-HTTPS redirection looks simple on paper, yet reverse proxies, CDN TLS modes, and canonical `www` rules frequently turn a quick redirect change into `ERR_TOO_MANY_REDIRECTS` or sluggish multi-hop chains.

## Why Leaving Plain HTTP Accessible Matters

Even when your HTTPS site works properly, leaving `http://yourdomain.com` open without a redirect creates real exposure:

- **First-request interception:** Any cookie without `Secure`, login submission, or URL path on an initial `http://` visit travels unencrypted over local Wi-Fi or public networks.
- **No HSTS bootstrap:** Browsers ignore `Strict-Transport-Security` headers sent over plain HTTP—without HTTPS redirection, HSTS cannot protect returning visitors reliably unless preloaded.
- **Broken or diluted SEO signals:** Search crawlers may index insecure `http://` URLs or waste crawl budget traversing inconsistent protocol variants.

## Inspect Your Current Redirect Chain First

Before changing server rules, test **all four URL variations** of your domain to see exactly how each responds today:

1. `http://yourdomain.com`
2. `http://www.yourdomain.com`
3. `https://yourdomain.com`
4. `https://www.yourdomain.com`

Run each HTTP URL through SiteSecura's **[HTTP Status & Redirect Checker](/tools/http-status-checker)** to trace every status code, `Location` header, and hop timing—especially checking for multi-hop chains, `302` temporary redirects where permanent redirects belong, or HTTPS-to-HTTP downgrades.

### Choosing `301`, `302`, `307`, or `308`

| Status Code | Semantics | Method Behavior | Recommended for HTTP -> HTTPS? |
| :--- | :--- | :--- | :--- |
| **`301`** | Permanent | Browsers commonly switch `POST` to `GET` | **Yes** — standard choice for public web pages |
| **`308`** | Permanent | Strictly preserves `POST`/`PUT` methods | **Yes** — preferred for APIs or non-GET endpoints |
| **`302` / `307`** | Temporary | Preserves `GET` (`302`) or exact method (`307`) | **No** — avoid for permanent HTTPS enforcement |

*(Security note: sensitive `POST` forms should never be submitted to `http://` in the first place—serve pages over HTTPS and enforce HTTPS forms.)*

## Nginx Configuration (Avoid Chains and Infinite Loops)

### Standard Origin With Direct Port 80 and Port 443 Control

If Nginx terminates TLS directly on port 443 and you canonicalize on `example.com`, route both `http://example.com` and `http://www.example.com` in separate explicit server blocks—avoiding slow `if` conditionals inside Nginx:

```nginx
# Port 80: Redirect both apex and www straight to canonical HTTPS in one hop
server {
    listen 80;
    listen [::]:80;
    server_name example.com www.example.com;

    return 301 https://example.com$request_uri;
}

# Port 443: Redirect www HTTPS -> apex HTTPS cleanly
server {
    listen 443 ssl;
    http2 on;
    server_name www.example.com;

    ssl_certificate /etc/letsencrypt/live/example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/example.com/privkey.pem;

    return 301 https://example.com$request_uri;
}

# Canonical HTTPS application block
server {
    listen 443 ssl;
    http2 on;
    server_name example.com;

    ssl_certificate /etc/letsencrypt/live/example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/example.com/privkey.pem;
    # Application proxy / root config follows...
}
```

### Checking `certbot` ACME Renewal Paths

If using Let's Encrypt HTTP-01 challenges (`/.well-known/acme-challenge/`), test renewal with `sudo certbot renew --dry-run` after adding redirects so your HTTPS server block also serves or proxies challenge files cleanly.

## Apache (`.htaccess` or VirtualHost) Configuration

When you have VirtualHost access (preferred for speed), place a clean `Redirect permanent` inside your `<VirtualHost *:80>` block:

```apache
<VirtualHost *:80>
    ServerName example.com
    ServerAlias www.example.com
    Redirect permanent / https://example.com/
</VirtualHost>
```

If you only have shared-hosting `.htaccess` access (`mod_rewrite` enabled):

```apache
<IfModule mod_rewrite.c>
    RewriteEngine On
    # Standard direct-TLS check when Apache handles HTTPS directly
    RewriteCond %{HTTPS} !=on
    RewriteRule ^ https://%{HTTP_HOST}%{REQUEST_URI} [L,R=301]
</IfModule>
```

*(Combine canonical `www` / non-`www` matching into one condition if enforcing a single host, so Apache does not emit two redirects.)*

## Reverse Proxies, CDNs, and Cloudflare Loop Traps

Most modern production redirect loops happen because a **CDN or load balancer** sits in front of your origin server:

```text
Browser --(HTTPS)--> CDN / Load Balancer --(HTTP?)--> Origin Server
Browser <--(301 Redirect back to https://)-- Origin Server  ==> INFINITE LOOP!
```

### Why Cloudflare "Flexible SSL" Triggers Loops and Leaves Risk

In **Flexible** mode, Cloudflare accepts HTTPS from the visitor's browser, then connects to your origin web server over **unencrypted port 80 HTTP**. That creates two problems:
1. Traffic between Cloudflare and your origin server remains plain HTTP—never treat Flexible SSL as a complete end-to-end encrypted configuration.
2. If your origin Nginx/Apache config has an unconditional HTTP->HTTPS redirect (or WordPress forces `https://`), your origin rejects port 80 with `301 https://...`, causing Cloudflare to retry port 80 until the browser gives up with **`ERR_TOO_MANY_REDIRECTS`**.

**Correct Fix:** Install a real TLS certificate (such as a trusted CA cert or Cloudflare Origin CA cert) on your origin server and switch CDN SSL/TLS mode to **Full (Strict)** so both legs run over encrypted port 443—then enable edge **Always Use HTTPS** cleanly.

### Safe Handling of `X-Forwarded-Proto` Behind Load Balancers

If an internal cloud load balancer terminates TLS and forwards HTTP to private origin containers over an isolated VPC:

- **Do NOT blindly trust `X-Forwarded-Proto` on a public server.** Any external attacker can send `X-Forwarded-Proto: https` directly to your origin IP to bypass HTTPS redirects or trick framework URL builders.
- Configure your server or framework (`set_real_ip_from` / trusted proxy CIDR list, firewall restricting origin port 80/443 strictly to load balancer IPs) to accept `X-Forwarded-Proto` **only from verified upstream proxy IPs**, and verify the header has an exact value like `http` vs `https` before redirecting.

## Avoiding Multi-Hop Redirect Chains

A classic subtle performance and SEO drag looks like this:

- `http://www.example.com` -> `301 https://www.example.com` -> `301 https://example.com`

Two sequential redirects double TCP, TLS, and HTTP latency on first visit and waste search crawler requests. Always redirect `http://` variants straight to your final canonical `https://` hostname in **one single hop**. Similarly, avoid changing paths in the same hop unless a specific page has permanently moved—preserving `$request_uri` ensures visitors arriving on deep links land on the matching HTTPS path instead of bouncing back to your homepage.

## Common Troubleshooting Scenarios

### 1. Browsers Still Redirect to HTTPS, Yet External Scanners Fail Port 80
If your own browser reaches HTTPS automatically even when you type `http://`, your browser may have previously cached an `HSTS` (`Strict-Transport-Security`) header and skipped port 80 entirely on your machine. External scanners (and first-time visitors or crawlers) do not have that local HSTS cache—they actually connect to port 80 first. Always check raw server behavior in an incognito session, `curl -I http://yourdomain.com`, or an external HTTP tracer rather than trusting your regular browser tab.

### 2. Firewall Blocking Port 80 Altogether
Some teams try to "enforce HTTPS" by closing TCP port 80 in a cloud security group or server firewall. Blocking port 80 breaks normal usability for users who type `yourdomain.com` without `https://` (many browsers still default or fall back depending on history and bookmarks), breaks standard HTTP-01 Let's Encrypt validation, and prevents automated redirect checks from completing cleanly. Keep port 80 open **solely** to serve lightweight `301`/`308` redirects to `https://` (and ACME challenges if needed).

### 3. Application-Level Redirects Conflicting With Nginx or Apache
Frameworks and CMS platforms (such as WordPress `siteurl` / `home` options or middleware HTTPS enforcers) sometimes redirect HTTP requests inside PHP or Node.js *after* Nginx already routed or modified the request. When web-server rules and CMS rules disagree on canonical `www` vs. non-`www` hostnames, visitors get trapped in endless cross-hostname bounces (`https://www.example.com` -> `https://example.com` -> `https://www.example.com`). Standardize host canonicalization cleanly at a single edge or origin web-server layer.

## Verifying Your Final Redirect Setup

After deploying changes, verify end-to-end behavior cleanly:

1. Re-run both `http://yourdomain.com` and `http://www.yourdomain.com` through the redirect tracer above—confirm `redirect_count == 1`, `301` (or `308`) -> `200 OK`, and zero SSL downgrades.
2. Check your certificate chain and expiry via the **[SSL & TLS Certificate Checker](/tools/ssl-checker)**.
3. Re-run the **[Website Security Checker](/tools/website-security-checker)** to confirm your HTTPS redirect check passes without penalty.
4. Once HTTPS works reliably across every subdomain you intend to cover, plan your HSTS rollout using our [Safe HSTS Configuration Guide](/blog/how-to-configure-hsts-without-breaking-subdomains), and review [HTTPS vs SSL vs TLS](/blog/https-vs-ssl-vs-tls-difference) and the [SSL/TLS Certificates Documentation](/docs/security-checks/ssl-tls-certificates).""",
        },
        {
            "title": "How to Configure HSTS Without Breaking Your Subdomains",
            "seo_title": "How to Configure HSTS Without Breaking Subdomains",
            "meta_description": "Follow a safe staged rollout for HTTP Strict Transport Security (HSTS), configure max-age and includeSubDomains carefully, and verify live headers.",
            "slug": "how-to-configure-hsts-without-breaking-subdomains",
            "excerpt": "Deploy Strict-Transport-Security step by step using a safe max-age ramp, audit subdomains before includeSubDomains, and avoid premature preload lockouts.",
            "category_slug": "security-headers",
            "tag_slugs": ["security-headers", "hsts", "https", "web-security"],
            "status": "published",
            "faqs": [
                {
                    "question": "Why isn't an HTTP-to-HTTPS 301 redirect enough without HSTS?",
                    "answer": "An HTTP-to-HTTPS redirect requires an initial plain HTTP request over the network before the server sends the 301 response. Once a browser caches an HSTS header, it automatically upgrades future http:// links and bookmarks to https:// locally before any plain HTTP packet leaves the device.",
                },
                {
                    "question": "What breaks if I add includeSubDomains before every subdomain supports HTTPS?",
                    "answer": "Browsers will refuse plain HTTP connections to every subdomain—such as staging.example.com, legacy microsites, or internal tools mapped under your domain—leaving users unable to bypass certificate warnings if TLS is missing or invalid.",
                },
                {
                    "question": "Should I add preload and submit to hstspreload.org immediately?",
                    "answer": "No. Preload lists are compiled directly into browser releases, making removal slow and disruptive if you ever need HTTP on a legacy subdomain. Roll out short max-age values first, verify stability at 31536000 (one year), and only preload when your entire domain tree is committed permanently to HTTPS.",
                },
                {
                    "question": "Should Nginx or Apache send Strict-Transport-Security on port 80 HTTP responses?",
                    "answer": "No. Under RFC 6797, user agents ignore Strict-Transport-Security headers received over unencrypted HTTP because an attacker on the network could forge them. Serve HSTS strictly on HTTPS (port 443) responses.",
                },
            ],
            "content": """**HTTP Strict Transport Security (HSTS)** is an HTTP response header (`Strict-Transport-Security`) that tells browsers to refuse unencrypted `http://` connections to your domain for a specified duration. Unlike a server-side 301 redirect, HSTS operates **inside the visitor's browser cache**—automatically upgrading typed URLs, bookmarks, and subresource requests to `https://` before any plain-text request touches the network.

Because browsers enforce HSTS strictly and remember it for the full `max-age` period, rushing straight to `max-age=31536000; includeSubDomains; preload` can break unencrypted staging portals, legacy subdomains, or internal tools for months. Follow this staged rollout to get HSTS right the first time.

## HTTP Redirect vs. HSTS: How They Work Together

| Control | Where It Runs | Protects First-Ever Visit? | Protects Returning Visits Before Network Request? |
| :--- | :--- | :--- | :--- |
| **301 HTTP -> HTTPS Redirect** | Your server / CDN | Yes, if untampered | No (initial HTTP packet can still be intercepted on public Wi-Fi) |
| **HSTS (`Strict-Transport-Security`)** | Visitor's browser cache | No (unless preloaded) | **Yes** — browser rewrites `http://` to `https://` locally |

If you haven't set up clean redirection yet, complete [How to Fix HTTP Not Redirecting to HTTPS](/blog/how-to-fix-http-not-redirecting-to-https) before enabling HSTS.

## Anatomy of the `Strict-Transport-Security` Header

Under **RFC 6797**, HSTS supports three directives:

- **`max-age=<seconds>` (Required):** How long (in seconds) browsers remember to enforce HTTPS-only access. Common target: `31536000` (1 year), reached gradually after short test stages. Setting `max-age=0` instructs compliant browsers to clear cached HSTS for that host immediately.
- **`includeSubDomains` (Optional):** Extends HTTPS enforcement to **every subdomain** beneath the domain sending the header (including `staging.`, `mail.`, `status.`, `docs.`, and internal CNAME services).
- **`preload` (Optional):** Signals intent to be included in browser-hardcoded preload lists via `hstspreload.org` (requires `max-age` of at least `31536000`, `includeSubDomains`, `preload`, and serving HSTS on the apex domain after redirecting HTTP to HTTPS).

## Why Persistence Demands a Safe Rollout Strategy

Once a visitor's browser caches `max-age=31536000`, **the browser refuses to load that domain over plain HTTP—and blocks bypass options on invalid certificates—for up to 365 days**. You cannot remotely push a "reset" header over plain HTTP to users whose browsers already have cached HSTS if HTTPS goes down.

That makes pre-checks essential:
1. **Verify automated certificate renewals** across your apex and subdomains (`certbot renew --dry-run`).
2. **Audit every active DNS subdomain** before ever adding `includeSubDomains`: check marketing landing tools, legacy `blog.`/`shop.` hosts, `staging.` environments, webhook callbacks, and external SaaS CNAMEs.

### Quick Subdomain Inventory Checklist Before Enabling `includeSubDomains`

| Subdomain Pattern | Common Purpose | What Fails If HTTPS Breaks Under `includeSubDomains` |
| :--- | :--- | :--- |
| `www.` | Primary alias for apex traffic | Visitors arriving on `www` see hard non-bypassable TLS error blocks |
| `staging.` / `dev.` | QA environments, sometimes using self-signed or private CAs | Team & client preview links stop working cleanly in browsers |
| `app.` / `api.` | Authenticated web apps & mobile/SPA backend requests | CORS/API calls fail silently or reject requests outright |
| `mail.` / `webmail.` | Hosted webmail or DNS-CNAME portals lacking valid TLS for custom host | Staff lose browser access to webmail portals |
| Legacy marketing CNAMEs | Third-party white-label landing pages or campaign tools | Forgotten external hosts without automated SSL lose visitor access |

## Recommended 4-Stage HSTS Rollout

| Stage | Header Value | Duration | Goal |
| :--- | :--- | :--- | :--- |
| **1. Short Canary Test** | `max-age=300` (5 minutes) | 1–2 days | Confirm HTTPS loads cleanly with no broken mixed assets; easy recovery |
| **2. Short Production Window** | `max-age=86400` (1 day) | 1 week | Catch edge cases across daily traffic & CDNs |
| **3. Extended Confidence** | `max-age=2592000` (30 days) | 2–4 weeks | Verify cert renewals survive a normal month |
| **4. Full Production Baseline** | `max-age=31536000` *(add `includeSubDomains` only after subdomain TLS audit)* | Ongoing | Full 1-year protection; **only** consider `preload` last if permanent across all subdomains |

Do **not** treat `preload` submission as step one. Once your domain enters browser preload lists, removal requires manual requests and waiting for browser release cycles.

## Nginx & Apache Configuration Examples

Serve HSTS **only inside HTTPS (port 443)** responses—RFC 6797 instructs browsers to ignore HSTS over plain HTTP anyway.

### Nginx (`server` Block on Port 443)

Remember Nginx's `add_header` inheritance behavior: if any child `location` block sets `add_header`, re-include your shared security headers snippet inside that location block. Use `always` so HSTS applies even on `4xx`/`5xx` HTTPS error pages:

```nginx
# Inside port 443 SSL server block (start with max-age=300 before raising)
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
```

*(Omit `includeSubDomains` until every subdomain serves valid HTTPS.)*

### Apache (`<VirtualHost *:443>` with `mod_headers`)

```apache
<IfModule mod_headers.c>
    Header always set Strict-Transport-Security "max-age=31536000; includeSubDomains" "expr=%{HTTPS} == 'on'"
</IfModule>
```

*(Notice `expr=%{HTTPS} == 'on'` prevents `.htaccess` files shared across ports 80 and 443 from emitting HSTS on plain HTTP responses on Apache 2.4+.)*

### Reverse Proxies, CDNs, and Frameworks

Check where headers are added in your stack before enabling HSTS in server config:
- If Cloudflare, Fastly, or your web framework (such as Next.js `headers()` config inside `next.config.js`) already sets `Strict-Transport-Security`, adding another copy in Nginx creates **duplicate HSTS headers** with conflicting `max-age` values.
- When two `Strict-Transport-Security` headers appear in one HTTP response, RFC 6797 requires browsers to process only the first valid `Strict-Transport-Security` header and ignore subsequent ones—leading to unpredictable rollout times if a proxy prepends its own short or overly aggressive default.
- Pick one canonical layer (CDN edge OR origin proxy) to own security headers cleanly.

### How to Inspect or Reset HSTS During Local Testing

During staged testing on a domain you manage, two quick checks keep debugging predictable:
- **Check live response headers from the command line:**
  ```bash
  curl -I https://yourdomain.com
  ```
  Verify that only **one** `Strict-Transport-Security` header appears, and confirm `curl -I http://yourdomain.com` returns `301`/`308` to HTTPS *without* sending an HSTS header on the plain HTTP hop.
- **Temporarily reduce or clear cached HSTS for troubleshooting:** If you tested `max-age=300` safely, wait five minutes for natural expiry. If you must invalidate cached browser state immediately on a host you control, serve `Strict-Transport-Security: max-age=0` over valid HTTPS (or clear local browser domain state in Chromium's `chrome://net-internals/#hsts` test panel during local development). Remember that clearing your local browser cache never resets what external visitors have already cached—another reason to scale `max-age` patiently.

## Verification & Common HSTS Mistakes

Test your live domain after each rollout step:
1. Run the **[HTTP Security Headers Checker](/tools/security-headers-checker)** to verify `Strict-Transport-Security` is present, formatted accurately, and carries a sufficient `max-age`.
2. Inspect raw response headers with `curl -I https://yourdomain.com` to confirm no duplicate `Strict-Transport-Security` lines exist.
3. Generate standardized templates using the **[Security Header Config Generator](/docs/tools/security-config-generator)**.
4. Avoid these common traps:
   - Enabling `includeSubDomains` while `staging.yourdomain.com` still uses HTTP or an expired self-signed cert.
   - Sending HSTS over port 80 instead of strictly over HTTPS.
   - Missing `always` in Nginx so error pages omit HSTS.

Learn how HSTS integrates with other browser defenses in [What Are Security Headers and Why Do They Matter?](/blog/what-are-security-headers-and-why-they-matter), confirm your underlying TLS chain in the [SSL Certificate Checker](/tools/ssl-checker), enable [Instant Change Notifications](/features/change-notifications) to detect dropped headers automatically, and check the [HTTP Security Headers Documentation](/docs/security-checks/http-security-headers).""",
        },
        {
            "title": "Securing Session Cookies: Practical Guide to HttpOnly, Secure, and SameSite",
            "seo_title": "Securing Cookies: HttpOnly, Secure & SameSite",
            "meta_description": "Configure Secure, HttpOnly, and SameSite cookie attributes properly, understand __Host- prefixes and proxy pitfalls, and avoid session exposure mistakes.",
            "slug": "how-to-secure-session-cookies-httponly-secure-samesite",
            "excerpt": "Practical guide to Set-Cookie attributes (Secure, HttpOnly, SameSite), __Host- prefixes, reverse-proxy TLS pitfalls, and how passive cookie checks evaluate your site.",
            "category_slug": "security-guides",
            "tag_slugs": ["cookie-security", "web-security", "website-security"],
            "status": "published",
            "faqs": [
                {
                    "question": "If my site already uses HTTPS, do I still need the Secure cookie attribute?",
                    "answer": "Yes. Without the Secure flag, a browser can still attach that cookie to an unencrypted http:// request on the same host (such as an outdated link or network downgrade attempt before HSTS takes effect), exposing session tokens in plain text.",
                },
                {
                    "question": "Does setting HttpOnly protect against every kind of Cross-Site Scripting (XSS)?",
                    "answer": "No. HttpOnly blocks client-side JavaScript from reading the cookie via document.cookie, stopping direct token theft. However, an injected XSS script can still perform authenticated fetch() actions within the victim's active session, so input encoding and CSP remain essential.",
                },
                {
                    "question": "When should I use SameSite=Lax instead of SameSite=Strict?",
                    "answer": "SameSite=Lax is the recommended default for most web applications because it blocks cross-site subrequests while keeping the user logged in when clicking normal external top-level links into your site. SameSite=Strict blocks cookies even on top-level external links, which suits high-sensitivity portals at the cost of extra sign-in prompts.",
                },
                {
                    "question": "Why did SiteSecura mark cookie security as Not Applicable for my website?",
                    "answer": "Marketing sites, documentation hubs, and static sites that do not send any Set-Cookie headers on public page responses have no exposed cookies to harden. SiteSecura marks those scans as Not Applicable with zero score deduction.",
                },
            ],
            "content": """Whenever a web application issues session identifiers, authentication tokens, or preference cookies via HTTP `Set-Cookie` headers, three attributes govern how browsers protect them: **`Secure`**, **`HttpOnly`**, and **`SameSite`**. Misconfiguring even one attribute can expose user sessions to plain-text network interception, script exfiltration, or Cross-Site Request Forgery (CSRF).

At the same time, not every website needs cookies at all—static marketing sites that issue zero cookies carry no cookie exposure. This guide explains exactly how each attribute works, its real limits, common framework/reverse-proxy pitfalls, and how to test live headers.

## How Session Cookies Get Exposed

Without protective flags on a `Set-Cookie` response header, browsers apply permissive legacy rules—sending cookies over unencrypted `http://`, allowing JavaScript to read `document.cookie`, and potentially forwarding cookies across third-party origin requests.

| Attribute | Protects Against | Browser Behavior | Key Limitation |
| :--- | :--- | :--- | :--- |
| **`Secure`** | Network sniffing on plain HTTP | Sends cookie over `https://` connections only | Does not block JS (`document.cookie`) or XSS |
| **`HttpOnly`** | Direct token theft via `document.cookie` | Hides cookie from client-side JavaScript | Does not stop XSS scripts from triggering authenticated requests |
| **`SameSite`** | Most cross-origin CSRF paths | Restricts cross-site cookie attachment (`Strict`, `Lax`, `None`) | Not a complete CSRF replacement on same-site subdomains or GET state changes |

## 1. The `Secure` Attribute

Adding `Secure` instructs browsers never to transmit the cookie over plain `http://`.

- **Why HTTPS alone isn't enough:** Even if your site redirects HTTP to HTTPS, an unmarked cookie can leak during an initial plain `http://` subrequest or active downgrade before HSTS is enforced.
- **What it does not do:** `Secure` protects transport confidentiality, not server storage, client XSS, or subdomain cookie tossing.

## 2. The `HttpOnly` Attribute

Adding `HttpOnly` blocks client-side JavaScript APIs (`document.cookie`) from reading or modifying the cookie.

- **Critical nuance:** `HttpOnly` raises the bar against session token exfiltration during an XSS incident, **but it does not prevent every form of XSS**. If an attacker executes JavaScript on your origin, that script can still issue authenticated `fetch()` requests (changing passwords, adding admin users) because the browser attaches `HttpOnly` cookies automatically on same-origin requests. Always combine `HttpOnly` with proper output encoding and a strong Content Security Policy.

## 3. `SameSite`: `Strict`, `Lax`, and `None`

`SameSite` controls whether browsers include a cookie on cross-site requests:

- **`SameSite=Lax` (Balanced default):** Sends cookies on safe top-level navigations (clicking a link from email or search to `https://yoursite.com/dashboard`), while withholding them on cross-site embedded subrequests (`<img>`, `<iframe>`, third-party `POST` forms).
- **`SameSite=Strict`:** Withholds the cookie on **every** cross-site request—including top-level links from external sites! Ideal for sensitive banking/admin boundaries, though visitors arriving from an external link appear logged out on first click.
- **`SameSite=None; Secure`:** Permits cross-site cookies (for example, legitimate embedded SSO/OAuth widgets). **Browser requirement:** `SameSite=None` **must always include `Secure`**—modern browsers reject `SameSite=None` without `Secure`.

### Defense-in-Depth Beyond `SameSite`

Never rely on `SameSite` alone for CSRF defense:
- Different subdomains sharing the same eTLD+1 (`app.example.com` vs. `blog.example.com`) count as **same-site** under the `SameSite` spec.
- State-changing endpoints should never rely on `GET` requests, and sensitive forms/APIs should enforce anti-CSRF tokens or `Origin`/`Fetch Metadata` validation.

## Cookie Prefixes: `__Host-` and `__Secure-`

OWASP recommends cookie name prefixes enforced directly by the browser to stop sibling subdomains or plain HTTP hosts from overwriting session cookies:

- **`__Host-` Prefix:** Strongest protection. Requires `Secure`, **`Path=/`**, and **NO `Domain=` attribute** (locking the cookie exclusively to the exact issuing host—never shared with subdomains).
  ```http
  Set-Cookie: __Host-session=<TOKEN>; Path=/; Secure; HttpOnly; SameSite=Lax
  ```
- **`__Secure-` Prefix:** Requires `Secure`, while allowing a `Domain=` attribute if cross-subdomain SSO is genuinely needed.

## Implementation & Reverse Proxy Considerations

### Generic Express / Node.js Pattern

*(Note: verify your exact framework/library version; reverse proxies alter how Node/Python apps detect HTTPS.)*

```javascript
// Trust only the immediate known reverse proxy hop in production so req.secure reflects HTTPS
app.set("trust proxy", 1);

res.cookie("__Host-session", sessionToken, {
  httpOnly: true,
  secure: process.env.NODE_ENV === "production",
  sameSite: "lax",
  path: "/",
});
```

### The Reverse-Proxy `trust proxy` Pitfall

When TLS terminates at Nginx, a cloud load balancer, or Cloudflare, your backend framework often sees an internal `http://` connection on `localhost:3000`. Many frameworks refuse to set `Secure` cookies over what looks like plain HTTP—or crash/fail auth silently if `trust proxy` is misconfigured. Configure `trust proxy` explicitly **only for your known upstream proxy** (never trusting arbitrary client headers), and test in staging over real HTTPS.

### Python (FastAPI / Starlette) Example

Verify your exact ASGI framework version; only disable `https_only` in strictly isolated local HTTP development, never on public deployments:

```python
response.set_cookie(
    key="__Host-session",
    value=session_token,
    httponly=True,
    secure=True,
    samesite="lax",
    path="/",
)
```

Notice there is no `domain=` argument above—omitting `Domain` is mandatory for `__Host-` prefixed cookies and ensures no sibling subdomain can receive or overwrite that session cookie.

### Common Edge Case: SSO Logins vs. Embedded Widgets

Website owners frequently hit login drops right after tightening `SameSite`:
- **External OAuth/SSO callbacks (`GET` redirects back to `/auth/callback`):** `SameSite=Lax` generally works smoothly because top-level navigations preserve `Lax` cookies. Switching blindly to `SameSite=Strict` breaks seamless return logins when users arrive from external links or identity providers.
- **Cross-site POST callbacks or third-party embedded `<iframe>` widgets:** Neither `Strict` nor `Lax` attaches cookies on cross-site `POST` requests or cross-site iframes. Either redesign cross-origin flows to avoid relying on ambient cookies (preferred where practical) or scope cross-site requirements strictly with `SameSite=None; Secure` on dedicated cookies while keeping sensitive admin/session cookies isolated.

## Testing Live `Set-Cookie` Headers & Avoiding Common Mistakes

Inspect your live cookie attributes using three methods:

1. **Automated External Scan:** Run SiteSecura's **[Website Security Checker](/tools/website-security-checker)**—our cookie check flags missing `Secure`, `HttpOnly`, or `SameSite` attributes on observed `Set-Cookie` headers, and marks static sites with no cookies as **Not Applicable** (zero score deduction).
2. **CLI Header Check:**
   ```bash
   curl -I https://yourdomain.com/login
   ```
   Look carefully at every `Set-Cookie:` line returned on login, homepage, and API endpoints.
3. **Browser DevTools:** Open **Application -> Cookies** (Chrome/Edge) or **Storage -> Cookies** (Firefox) and confirm checkmarks for `Secure`, `HttpOnly`, and `SameSite`.

### Common Mistakes to Avoid
- Storing raw session JWTs in browser `localStorage` or `sessionStorage` instead of `HttpOnly` cookies (any JS/XSS script can read `localStorage` immediately).
- Using `SameSite=None` during local testing without `Secure`.
- Leaving CDN cache active on responses setting user `Set-Cookie` headers.

Continue hardening your site with [What Are Security Headers and Why Do They Matter?](/blog/what-are-security-headers-and-why-they-matter), [How to Check Your Website Security](/blog/how-to-check-your-website-security), the [Cookie Security Flags Documentation](/docs/security-checks/cookie-security-flags), our [Cookie Flags Glossary definitions](/glossary#cookie-flags), and [E-Commerce Checkout Security Solutions](/solutions/ecommerce).""",
        },
    ]

    post_count = 0
    updated_count = 0
    now_utc = datetime.now(timezone.utc)
    for p_data in posts:
        cat_id = cat_map.get(p_data["category_slug"])
        seo_title = p_data.get("seo_title", p_data["title"])
        meta_description = p_data.get("meta_description", p_data["excerpt"])
        existing = db.query(BlogPost).filter_by(slug=p_data["slug"]).first()
        target_post = None
        if not existing:
            target_post = BlogPost(
                id=uuid.uuid4(),
                title=p_data["title"],
                slug=p_data["slug"],
                excerpt=p_data["excerpt"],
                content=p_data["content"],
                category_id=cat_id,
                author_id=default_author.id,
                seo_title=seo_title,
                meta_description=meta_description,
                status=p_data["status"],
                published_at=now_utc,
            )
            db.add(target_post)
            db.flush()
            post_count += 1
        elif update_existing:
            existing.title = p_data["title"]
            existing.excerpt = p_data["excerpt"]
            existing.content = p_data["content"]
            existing.category_id = cat_id
            if existing.author_id is None:
                existing.author_id = default_author.id
            existing.seo_title = seo_title
            existing.meta_description = meta_description
            existing.status = p_data["status"]
            if existing.published_at is None:
                existing.published_at = now_utc
            existing.updated_at = now_utc
            target_post = existing
            updated_count += 1

        if target_post is not None:
            for t_slug in p_data.get("tag_slugs", []):
                t_id = tag_map.get(t_slug)
                if t_id:
                    has_link = db.query(BlogPostTag).filter_by(
                        blog_post_id=target_post.id,
                        tag_id=t_id,
                    ).first()
                    if not has_link:
                        db.add(BlogPostTag(blog_post_id=target_post.id, tag_id=t_id))

            if "faqs" in p_data:
                if update_existing and existing is not None:
                    db.query(BlogPostFAQ).filter_by(blog_post_id=target_post.id).delete()
                    db.flush()
                existing_faq_count = db.query(BlogPostFAQ).filter_by(blog_post_id=target_post.id).count()
                if existing_faq_count == 0:
                    for idx, faq_item in enumerate(p_data["faqs"]):
                        db.add(
                            BlogPostFAQ(
                                id=uuid.uuid4(),
                                blog_post_id=target_post.id,
                                question=faq_item["question"],
                                answer=faq_item["answer"],
                                display_order=idx,
                            )
                        )
    db.commit()
    print(f"[OK] Seeded {post_count} new educational blog posts, updated {updated_count} existing (total checked: {len(posts)}).")

    db.close()
    print("Database seeding completed successfully.")


if __name__ == "__main__":
    seed_database(update_existing="--update-posts" in sys.argv)
