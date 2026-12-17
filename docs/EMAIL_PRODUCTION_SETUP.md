# SiteSecura — Production Transactional Email Setup & Operations Guide

This guide describes how to configure credentials, environment variables, Resend webhooks, DNS/mailbox checks, worker queues, and read-only validation for SiteSecura's transactional email system in production (`https://sitesecura.com`).

> **Scope & Safety:** Always validate configuration with `python scripts/validate_email_production_config.py --env-file .env.production` before starting production containers. Never commit real secrets to Git.

---

## Step 1 — Required Credentials

Obtain or generate these three production secrets before starting SiteSecura:

1. **`RESEND_API_KEY` (Sending API Key)**
   - **Where to obtain:** Resend Dashboard -> **API Keys** -> **Create API Key** (permission: **Sending access**, domain scope: `sitesecura.com`).
   - **Expected format:** Starts with `re_` (non-placeholder, no whitespace).
2. **`RESEND_WEBHOOK_SECRET` (Webhook Signing Secret)**
   - **Where to obtain:** Resend Dashboard -> **Webhooks** -> create webhook pointing to `https://sitesecura.com/api/v1/emails/webhooks/resend` -> copy **Signing Secret**.
   - **Expected format:** Svix signing secret starting with `whsec_` (base64 payload >= 16 decoded bytes).
   - **Behavior if missing:** `POST /api/v1/emails/webhooks/resend` fails closed (`503 Service Unavailable`) and refuses unverified events.
3. **`EMAIL_HASH_SECRET` (Privacy HMAC Key)**
   - **Where to obtain:** Generate a dedicated, high-entropy random secret locally or on the server host:
     ```bash
     openssl rand -hex 32
     ```
   - **Why it matters:** Keys HMAC-SHA256 digests (`email_deliveries.recipient_hash` and `email_suppressions.email_hash`). Using a dedicated `EMAIL_HASH_SECRET` allows rotating `SECRET_KEY` independently without breaking historical bounce/complaint suppression lookups.

---

## Step 2 — Production Environment Setup & Shared Service Scope

Use [`.env.production.example`](../.env.production.example) as your template when creating `.env.production` on the server. All four backend/worker containers (`api`, `worker`, `email_worker`, and `beat`) load `${ENV_FILE:-.env.production}` in [`docker-compose.prod.yml`](../docker-compose.prod.yml) and **must share identical email, database, Redis, and HMAC settings**:

```dotenv
# Core & Shared Runtime
ENVIRONMENT=production
NEXT_PUBLIC_APP_URL=https://sitesecura.com
API_URL=https://sitesecura.com/api
SECRET_KEY=<generate_with_openssl_rand_hex_32>

# Transactional Email (Resend)
EMAIL_PROVIDER=resend
RESEND_API_KEY=<live_re_key_from_resend>
RESEND_API_BASE_URL=https://api.resend.com/emails
RESEND_WEBHOOK_SECRET=<live_whsec_secret_from_resend_webhook>
EMAIL_HASH_SECRET=<generate_with_openssl_rand_hex_32>
EMAIL_APP_URL=https://sitesecura.com
EMAIL_FROM="SiteSecura <alerts@sitesecura.com>"
EMAIL_FROM_NAME="SiteSecura"
EMAIL_REPLY_TO="support@sitesecura.com"
# Optional: dedicated inbox for internal contact/support alerts; falls back to EMAIL_REPLY_TO when blank
EMAIL_SUPPORT_INBOX=
EMAIL_TIMEOUT_SECONDS=10.0
EMAIL_MAX_RETRIES=3
EMAIL_RETRY_BACKOFF_SECONDS=2.0
EMAIL_WEBHOOK_MAX_BODY_BYTES=262144
EMAIL_WEBHOOK_MAX_RETRIES=4
```

### Which Services Require Each Variable

| Variable | `api` | `worker` (`-Q celery`) | `email_worker` (`-Q email`) | `beat` |
|---|---|---|---|---|
| `ENVIRONMENT`, `SECRET_KEY` | Required | Required | Required | Required |
| `DATABASE_URL`, `DATABASE_URL_SYNC` | Required | Required | Required | Required |
| `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` | Required | Required | Required | Required |
| `EMAIL_PROVIDER` (`resend`) | Required | Recommended | Required | Required |
| `RESEND_API_KEY`, `RESEND_API_BASE_URL`, `EMAIL_TIMEOUT_SECONDS` | Required | Not used directly | Required | Not used directly |
| `RESEND_WEBHOOK_SECRET` | Required | Not needed | Not needed | Not needed |
| `EMAIL_HASH_SECRET` | Required | Required (digest/alerts dispatch) | Required | Required |
| `EMAIL_APP_URL` | Required | Required | Required | Required |
| `EMAIL_FROM`, `EMAIL_FROM_NAME`, `EMAIL_REPLY_TO`, `EMAIL_SUPPORT_INBOX` | Required | Required (`EMAIL_REPLY_TO` / `EMAIL_SUPPORT_INBOX`) | Required | Required |
| `EMAIL_MAX_RETRIES`, `EMAIL_RETRY_BACKOFF_SECONDS` | Optional | Not needed | Required | Required (recovery sweep) |

Run the read-only production email configuration validator before deploying:

```bash
python scripts/validate_email_production_config.py --env-file .env.production
```

Confirm `VERDICT: PASS` and exit code `0`.

---

## Step 3 — Sender Identities, Header Branding & Mail Reception

SiteSecura selects sender addresses centrally in [`apps/api/app/services/email_routing.py`](../apps/api/app/services/email_routing.py) when `EMAIL_FROM` uses `@sitesecura.com` (and safely falls back to verified `EMAIL_FROM` otherwise; frontend callers can never spoof `from_email`):

| Category | Sender Address | Templates / Alert Types | Reply-To |
|---|---|---|---|
| **Account** | `SiteSecura Accounts <accounts@sitesecura.com>` | `welcome`, `team_invitation` | `support@sitesecura.com` |
| **Reports** | `SiteSecura Reports <reports@sitesecura.com>` | `scan_completion`, `weekly_digest` | `support@sitesecura.com` |
| **Security Alerts** | `SiteSecura Security <alerts@sitesecura.com>` | `ssl_expiry`, `score_drop`, `critical_finding`, `downtime`, `monitoring_recovery`, plain-text `dns_change`, `header_removed` | `support@sitesecura.com` |
| **Customer Support** | `SiteSecura Support <support@sitesecura.com>` | `support_ticket_ack`, `support_ticket_public_reply` | `support@sitesecura.com` |
| **Internal Staff** | `SiteSecura Operations <alerts@sitesecura.com>` (verified fallback) | `contact_internal_alert`, `support_ticket_internal`, `support_ticket_customer_reply_internal` | `support@sitesecura.com` |

All HTML templates share the table-based `🛡️ SiteSecura.` header in [`base.py`](../apps/api/app/services/email_templates/base.py) with no external image dependency.

### Outbound Permission vs. Inbound Mailboxes (DNS / BigRock Checklist)

Domain verification in Resend (`sending=enabled`, `receiving=disabled`) grants **outbound permission to send** as `*@sitesecura.com`. It does **not** automatically provision inbound email reception for `support@sitesecura.com`.

Before expecting replies sent to `support@sitesecura.com` to arrive, manually verify in **BigRock DNS** and your mail provider:
1. **SPF (`TXT` on `@` / send subdomain):** Authorized Resend SPF mechanism (plus your outbound mail host if applicable), obtained directly from Resend Domains dashboard.
2. **DKIM (`TXT` records):** Exact Resend-provided DKIM keys verified in Resend (`status=verified`).
3. **DMARC (`TXT` on `_dmarc`):** Valid policy (`p=none`/`p=quarantine`/`p=reject`) with aggregate reporting.
4. **MX (`MX` on `sitesecura.com`):** Active MX records pointing to your inbound mailbox host where `support@sitesecura.com` (and any forwarding alias) receives mail. Verify by sending an external test message to `support@sitesecura.com`.

---

## Step 4 — Resend Webhook Setup

1. Open **Resend Dashboard -> Webhooks -> Add Webhook**.
2. Set Endpoint URL to:
   ```text
   https://sitesecura.com/api/v1/emails/webhooks/resend
   ```
   *(Verified in [`infra/nginx.prod.conf`](../infra/nginx.prod.conf): `/api/` proxies cleanly to FastAPI, which exempts only `POST /api/v1/emails/webhooks/resend` from Firebase auth and enforces Svix HMAC-SHA256 verification on raw request bytes.)*
3. Subscribe to these supported lifecycle events:
   - `email.sent`
   - `email.delivered`
   - `email.delivery_delayed`
   - `email.bounced` (hard bounces create permanent `hard_bounce` suppression; soft bounces apply 24h cooldown)
   - `email.complained` (creates permanent `complaint` suppression)
   - `email.failed`
   - `email.suppressed`
   *(Note: Engagement events `email.opened`, `email.clicked`, `email.scheduled`, and `email.received` are safely recorded as `ignored` if subscribed and never falsely mark inbox delivery.)*
4. Copy the generated `whsec_...` Signing Secret into `RESEND_WEBHOOK_SECRET` in `.env.production`.

---

## Step 5 — Deployment Prerequisites

When ready to deploy via [`scripts/deploy.sh`](../scripts/deploy.sh):
- Ensure database migrations reach head **`021_email6_incidents_invites_support`** (`alembic upgrade head`).
- Ensure all required containers start healthy: `postgres`, `redis`, `api`, `worker` (`-Q celery`), `email_worker` (`-Q email -n email@%h`), `beat`, `web`, and `nginx`.
- Verify `scripts/validate_email_production_config.py --env-file .env.production` returns exit code `0`.

---

## Step 6 — Post-Deployment Read-Only Verification

After starting/restarting services on the production host, run read-only health checks:

1. **API Health:**
   ```bash
   curl -fsS https://sitesecura.com/api/v1/health
   ```
2. **Admin Email Telemetry (`require_admin` authenticated):**
   Call `GET https://sitesecura.com/api/v1/admin/email/health` and confirm:
   - `provider == "resend"`
   - Dedicated `email` worker online (`email@...`)
   - No unexpected `failed` backlog or stuck `processing` rows
3. **Celery Queue & Beat Health (on host):**
   ```bash
   docker compose -f docker-compose.prod.yml exec email_worker celery -A app.tasks.celery_app.celery_app inspect active_queues
   docker compose -f docker-compose.prod.yml exec worker celery -A app.tasks.celery_app.celery_app inspect active_queues
   ```
   Confirm `worker` consumes ONLY `celery` and `email_worker` consumes ONLY `email`.
4. **Unsigned Webhook Fail-Closed Check:**
   ```bash
   curl -i -X POST https://sitesecura.com/api/v1/emails/webhooks/resend -H "Content-Type: application/json" -d '{"type":"email.sent"}'
   ```
   Confirm **HTTP `401 Unauthorized`** (`Invalid webhook signature`) — NOT `404` or `503`.

---

## Step 7 — One-Time Controlled Production Test (Manual Owner Step)

Once verified healthy, the owner can trigger one single controlled test email via the authenticated admin endpoint:

- **`POST https://sitesecura.com/api/v1/admin/email/test`**
  - Requires Firebase Admin Bearer token (`require_admin`).
  - Rate-limited (`5/minute`).
  - Supply only recipient (your own inbox) and `template_id="welcome"`. Backend controls sender identity (`accounts@sitesecura.com`).
  - Inspect the resulting row in `email_deliveries` and the corresponding `email.sent` + `email.delivered` events in `email_webhook_events`.

---

## Step 8 — Troubleshooting

| Symptom | Likely Cause | Diagnostic / Resolution |
|---|---|---|
| **Email stuck in `pending` / `queued`** | `email_worker` stopped or Redis unreachable | Check `scanly-prod-email-worker` healthcheck; verify `REDIS_URL`/`CELERY_BROKER_URL`; wait up to 5 min for Beat `recover_pending_email_deliveries_task` or inspect `email_worker` logs. |
| **`email_worker` not consuming tasks** | Worker started without `-Q email` or wrong `CELERY_BROKER_URL` | Confirm `docker-compose.prod.yml` runs `celery ... worker -Q email` and matches API `CELERY_BROKER_URL`. |
| **Resend authentication failure (`401`/`403`)** | Missing/invalid `RESEND_API_KEY` or unrotated placeholder | Re-run `scripts/validate_email_production_config.py --env-file .env.production`; update `RESEND_API_KEY` and recreate `api` + `email_worker`. |
| **Invalid / unverified sender error** | `EMAIL_FROM` domain not verified on Resend or wrong `EMAIL_FROM` | Confirm `sitesecura.com` status is `verified` in Resend dashboard and `EMAIL_FROM` uses `@sitesecura.com`. |
| **Webhook returns `401` / `503`** | Missing/mismatched `RESEND_WEBHOOK_SECRET` (`503`) or bad Svix signature/proxy body mutation (`401`) | Verify `RESEND_WEBHOOK_SECRET` matches Resend webhook signing secret and Nginx passes raw JSON body unmodified. |
| **Duplicate delivery concern** | Multiple workers or retries | Check `email_deliveries.idempotency_key` unique constraint and `attempt_count`; Resend receives `Idempotency-Key` HTTP header per delivery ID (`RESEND_IDEM:{delivery_id}`). |
| **Future sends blocked as `suppressed`** | Recipient had permanent `hard_bounce` or `complaint` event | Inspect `email_suppressions` by HMAC hash (`email_hash`). Complaints and hard bounces permanently suppress non-critical automated deliveries to protect domain reputation. |
| **Email links point to `localhost`** | `EMAIL_APP_URL` overridden with dev URL | Ensure `EMAIL_APP_URL=https://sitesecura.com` in `.env.production` for BOTH `api` and `email_worker` containers (validated fail-closed in prod). |
| **Container fails on startup** | `Settings.validate_production_configuration()` raised `ValueError` | Read container logs for exact missing/placeholder variable and run `scripts/validate_email_production_config.py --env-file .env.production`. |
