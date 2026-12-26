# SiteSecura — Phase 1J Database Migration & Dependency Audit

**Audit Date:** 2026-12-14  
**Verified Alembic Head:** `026_agency_partner_payouts` (`26` revisions total, `1` head, `0` branches, `0` duplicate revision IDs)  
**Important Scope Honesty Notice:** Because Docker Desktop (`com.docker.service` / PostgreSQL 16) is unavailable in this unprivileged Windows session, full clean-database PostgreSQL `001 -> 026` execution remains **`BLOCKED`**. Phase 1I's isolated SQLite fixture only validated the additive `021 -> 026 -> 021 -> 026` Partner Program chain and does **not** constitute full PostgreSQL 16 verification of revisions `001`–`021`.

---

## 1. Full Revision Chain Verification (`001` -> `026`)

| Revision | `down_revision` | Required By | Included in Repo | PostgreSQL Verified in Phase 1J? | Risk & Schema Notes |
|---|---|---|---|---|---|
| `001_initial_schema` | `None` | Core users, orgs, websites, scans, monitoring, alerts, subscriptions, blog, support | Tracked on `HEAD` | **Not Run (Blocked)** | Baseline schema (uses PG `UUID` / `JSONB`). |
| `002_add_missing_indexes` | `001_initial_schema` | Core query performance | Tracked on `HEAD` | **Not Run (Blocked)** | Low — additive indexes only. |
| `003_phase_b_ownership_and_quotas` | `002_add_missing_indexes` | Scan & report ownership (`reports`, `scans`) | Tracked on `HEAD` | **Not Run (Blocked)** | Direct `ALTER TABLE ADD COLUMN` w/ FK (PG-only syntax, fails SQLite `003` check cleanly). |
| `004_phase_c_monitoring` | `003_phase_b_ownership_and_quotas` | Continuous monitoring (`alerts`, `monitoring`) | Tracked on `HEAD` | **Not Run (Blocked)** | Low–Medium — additive monitoring columns. |
| `005_add_ai_generations` | `004_phase_c_monitoring` | AI Security Advisor (`ai_generations`, `usage_records`) | Tracked on `HEAD` | **Not Run (Blocked)** | Low — additive table/columns. |
| `006_blog_posts_publishing_index` | `005_add_ai_generations` | Blog SSR queries & sitemaps | Tracked on `HEAD` | **Not Run (Blocked)** | Low — index addition. |
| `007_add_media_assets` | `006_blog_posts_publishing_index` | CMS media library (`media_assets`, `blog_posts`) | Tracked on `HEAD` | **Not Run (Blocked)** | Low — additive. |
| `008_add_blog_faqs_and_redirects` | `007_add_media_assets` | Blog FAQ schema & SEO redirects (`blog_post_faqs`, `blog_redirects`) | Tracked on `HEAD` | **Not Run (Blocked)** | Low — additive. |
| `009_add_blog_taxonomy_e5` | `008_add_blog_faqs_and_redirects` | Authors & tags (`blog_authors`, `blog_tags`, `blog_post_tags`) | Tracked on `HEAD` | **Not Run (Blocked)** | Low — additive. |
| `010_add_blog_ecosystem_e7` | `009_add_blog_taxonomy_e5` | Resources, newsletter, analytics funnel (`resources`, `newsletter_subscribers`, `content_analytics_events`) | Tracked on `HEAD` | **Not Run (Blocked)** | Low — additive. |
| `011_add_scan_metadata` | `010_add_blog_ecosystem_e7` | Deep scan metadata (`scans`) | Tracked on `HEAD` | **Not Run (Blocked)** | Low — additive. |
| `012_verified_badge_foundation` | `011_add_scan_metadata` | Security verified badges (`security_badge_policies`, `security_verifications`) | Tracked on `HEAD` | **Not Run (Blocked)** | Low — additive. |
| `013_add_onboarding_status` | `012_verified_badge_foundation` | Onboarding flow (`organizations`) | Tracked on `HEAD` | **Not Run (Blocked)** | Low — additive. |
| `014_add_payment_provider_abstraction` | `013_add_onboarding_status` | Multi-provider billing (`payment_transactions`, `subscriptions`) | Tracked on `HEAD` | **Not Run (Blocked)** | **Notice:** `36`-char revision ID — requires `alembic/env.py` `_ensure_postgresql_alembic_version_width()` (`VARCHAR(128)` widening) on fresh DBs. |
| `015_add_notification_preferences` | `014_add_payment_provider_abstraction` | Email opt-in/out preferences (`users`) | Tracked on `HEAD` | **Not Run (Blocked)** | Low — additive. |
| `016_monitoring_reliability` | `015_add_notification_preferences` | Monitoring fencing & retries (`monitoring`) | Tracked on `HEAD` | **Not Run (Blocked)** | Low–Medium — additive monitoring reliability fields. |
| `017_repair_orphaned_monitoring` | `016_monitoring_reliability` | Monitoring incident recovery / data repair | **Untracked (`INCLUDE`)** | **Not Run (Blocked)** | Data repair + FK consistency; test against representative pre-017 dump on staging. |
| `018_nullable_ai_generation_website_id` | `017_repair_orphaned_monitoring` | Guest/tool AI Advisor (`ai_generations.website_id` nullable) | **Untracked (`INCLUDE`)** | **Not Run (Blocked)** | Low — loosens NOT NULL constraint cleanly. Note rev ID is `018_nullable_ai_gen_website`. |
| `019_dodo_webhook_ledger` | `018_nullable_ai_gen_website` | Dodo USD billing & webhook idempotency (`payment_webhook_events`, `subscriptions`) | **Untracked (`INCLUDE`)** | **Not Run (Blocked)** | Critical billing ledger migration; requires `014` + Dodo service code together. |
| `020_email_delivery_ledger` | `019_dodo_webhook_ledger` | Durable email queue (`email_deliveries`, `email_suppressions`, `email_webhook_events`) | **Untracked (`INCLUDE`)** | **Not Run (Blocked)** | Critical for `email_worker` & Resend webhooks; must deploy with `email_tasks.py`. |
| `021_email6_incidents_invites_support` | `020_email_delivery_ledger` | Monitoring incidents, org invites, support threading | **Untracked (`INCLUDE`)** | **Not Run (Blocked)** | Required before `022` and before incident/support/invite email templates. |
| `022_agency_partner_applications` | `021_email6_incidents_invites_support` | Phase 1B Partner intake (`agency_partner_applications`) | **Untracked (`INCLUDE`)** | **SQLite Fixture Only** | Additive table + indexes. |
| `023_agency_partner_accounts_and_invitations` | `022_agency_partner_applications` | Phase 1D Partner workspace & tokens (`agency_partners`, `agency_partner_invitations`) | **Untracked (`INCLUDE`)** | **SQLite Fixture Only** | Enforces unique `user_id` + single-use token hashes. |
| `024_agency_partner_referrals_and_attributions` | `023_agency_partner_accounts_and_invitations` | Phase 1E Referrals & org attributions (`agency_partner_referrals`, `confirmations`, `attributions`) | **Untracked (`INCLUDE`)** | **SQLite Fixture Only** | Partial unique `uq_partner_attr_active_org`; preserves `User.role="agency"` separation. |
| `025_agency_partner_commission_ledger` | `024_agency_partner_referrals_and_attributions` | Phase 1F Immutable ledger & TX breakdown (`agency_partner_commission_ledger`, `payment_transactions` cols) | **Untracked (`INCLUDE`)** | **SQLite Fixture Only** | Enforces `uq_apcl_first_payment_per_attr` and `uq_apcl_reversal_ref`. Do **not** downgrade after financial records exist. |
| `026_agency_partner_payouts` | `025_agency_partner_commission_ledger` | Phase 1G Encrypted payout profiles & monthly settlement (`agency_partner_payout_*`) | **Untracked (`INCLUDE`)** | **SQLite Fixture Only** | Expands `ck_apcl_status` (`eligible`, `settled`), adds partial unique indexes (`uq_appf_default_curr`, `uq_apb_curr_period_active`, `uq_appi_active_comm_entry`). Do **not** downgrade after payout batches exist. |

---

## 2. Dependency Closure Rules

1. **Zero Orphan Code/Schema:** Every untracked migration (`017`–`026`) maps directly to approved code modules in Release Groups 1, 5, 6, 7, and 9 and MUST be included together in any consolidated staging release candidate.
2. **Alembic `version_num` Width:** [apps/api/alembic/env.py](file:///d:/Sitesecura/scanly/apps/api/alembic/env.py) widens `alembic_version.version_num` to `VARCHAR(128)` before running migrations so `36`-char+ revision IDs (`014`, `023`, `024`) succeed on fresh PostgreSQL 16 staging databases.
3. **Mandatory Next Gate:** Execute `alembic upgrade head` against an **empty PostgreSQL 16 container** AND against an **anonymized prior-schema snapshot** once Docker/staging PostgreSQL is online.
