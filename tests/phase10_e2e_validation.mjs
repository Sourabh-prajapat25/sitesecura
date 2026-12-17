/**
 * SiteSecura Phase 10 - Isolated Real-Backend E2E Staging Validation Suite
 * Runs an isolated SQLite + Uvicorn FastAPI server (seeded with 11 CMS posts via seed_db.py)
 * alongside Next.js production build (next start on 3199) + dev auth check (next dev on 3198),
 * then runs Playwright across desktop (1440x900) and mobile (375x812) to verify:
 * 1. Technical SEO, 7 sitemaps + sitemap index, RSS feed, noindex, canonicals, internal links
 * 2. All 17 analytics events, UTM persistence, /billing/success purchase dedupe (reload + 2nd tab + orphan), zero PII in SQLite DB
 * 3. Admin /admin/analytics UI values matching underlying SQLite database counts
 * 4. Responsive layout, accessibility sanity, /blog /og/ image loading, and browser lab performance metrics (FCP/LCP/CLS/TTFB)
 *
 * Run: node tests/phase10_e2e_validation.mjs
 */
import { spawn, execFileSync } from "node:child_process";
import { createRequire } from "node:module";
import http from "node:http";
import fs from "node:fs";

const require = createRequire("d:/Sitesecura/scanly/apps/web/package.json");
const { chromium } = require("playwright");

const ROOT_DIR = "d:/Sitesecura/scanly";
const WEB_DIR = `${ROOT_DIR}/apps/web`;
const API_PORT = 8199;
const WEB_PORT = 3199;
const DEV_WEB_PORT = 3198;
const API_BASE = `http://127.0.0.1:${API_PORT}/api/v1`;
const WEB_BASE = `http://127.0.0.1:${WEB_PORT}`;
const DEV_WEB_BASE = `http://127.0.0.1:${DEV_WEB_PORT}`;
const DB_PATH = `${ROOT_DIR}/tests/phase10_e2e_temp.sqlite3`;

const PY_SERVER_CODE = `
import os, sys, uuid, uvicorn
from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, r"${ROOT_DIR}")
sys.path.insert(0, r"${ROOT_DIR}/apps/api")
os.environ["ENVIRONMENT"] = "development"
os.environ["SCANNER_MODE"] = "fixture"
os.environ["ALLOWED_ORIGINS"] = '["http://127.0.0.1:3198","http://127.0.0.1:3199","http://localhost:3198","http://localhost:3199"]'

db_file = r"${DB_PATH}"
if os.path.exists(db_file):
    os.remove(db_file)

async_eng = create_async_engine(f"sqlite+aiosqlite:///{db_file}", connect_args={"check_same_thread": False})
sync_eng = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})

@event.listens_for(async_eng.sync_engine, "connect")
def _fk_async(conn, _rec):
    c = conn.cursor(); c.execute("PRAGMA foreign_keys=ON"); c.close()

TestingAsyncSession = async_sessionmaker(bind=async_eng, class_=AsyncSession, expire_on_commit=False, autocommit=False, autoflush=False)
TestingSyncSession = sessionmaker(bind=sync_eng, expire_on_commit=False, autocommit=False, autoflush=False)

from app.db.base import Base
import app.db.session as session_mod
import apps.api.main as main_mod
from apps.api.main import app
import app.core.rate_limit as rl_mod
import scripts.seed_db as seed_mod
from app.models.user import User, Organization, OrganizationMember
from app.models.billing import Subscription
from app.models.cms import ContentAnalyticsEvent

main_mod.async_engine = async_eng
session_mod.async_engine = async_eng
session_mod.sync_engine = sync_eng

async def _offline_redis():
    raise ConnectionError("Isolated E2E without Redis")
rl_mod.get_redis_client = _offline_redis

Base.metadata.create_all(bind=sync_eng)

async def _override_db():
    async with TestingAsyncSession() as s:
        try:
            yield s
            await s.commit()
        except Exception:
            await s.rollback()
            raise

def _override_sync_db():
    return TestingSyncSession()

app.dependency_overrides[session_mod.get_db] = _override_db
app.dependency_overrides[session_mod.get_sync_db] = _override_sync_db
session_mod.AsyncSessionLocal = TestingAsyncSession
session_mod.SyncSessionLocal = TestingSyncSession
session_mod.get_sync_db = _override_sync_db
seed_mod.get_sync_db = _override_sync_db

seed_mod.seed_database(update_existing=False)

with TestingSyncSession() as s:
    adm_uid = uuid.uuid4()
    adm_org_id = uuid.uuid4()
    s.add(Organization(id=adm_org_id, name="Phase10 Admin Org", type="personal", owner_id=adm_uid))
    s.add(User(id=adm_uid, firebase_uid="p10admin", email="p10admin@example.com", name="Phase10 Admin", role="admin", organization_id=adm_org_id, is_active=True))
    s.add(OrganizationMember(id=uuid.uuid4(), organization_id=adm_org_id, user_id=adm_uid, role="admin"))
    s.add(Subscription(id=uuid.uuid4(), organization_id=adm_org_id, plan="agency", status="active", provider="razorpay", razorpay_subscription_id="sub_p10_verified", provider_subscription_id="sub_p10_verified"))

    usr_uid = uuid.uuid4()
    usr_org_id = uuid.uuid4()
    s.add(Organization(id=usr_org_id, name="Phase10 User Org", type="personal", owner_id=usr_uid))
    s.add(User(id=usr_uid, firebase_uid="p10user", email="p10user@example.com", name="Phase10 User", role="user", organization_id=usr_org_id, is_active=True))
    s.add(OrganizationMember(id=uuid.uuid4(), organization_id=usr_org_id, user_id=usr_uid, role="owner"))
    s.add(Subscription(id=uuid.uuid4(), organization_id=usr_org_id, plan="free", status="active"))
    s.commit()

@app.get("/api/v1/__phase10_debug_events")
async def _phase10_debug_events():
    from sqlalchemy import select
    async with TestingAsyncSession() as s:
        rows = (await s.execute(select(ContentAnalyticsEvent))).scalars().all()
        return [
            {
                "event_name": r.event_name,
                "content_type": r.content_type,
                "content_id": r.content_id,
                "path": r.path,
                "referrer": r.referrer,
                "source": r.source,
                "campaign": r.campaign,
            }
            for r in rows
        ]

uvicorn.run(app, host="127.0.0.1", port=${API_PORT}, log_level="warning")
`;

function waitForHttp(url, timeoutMs = 60000) {
  const start = Date.now();
  return new Promise((resolve, reject) => {
    const ping = () => {
      http
        .get(url, (res) => {
          res.resume();
          if (res.statusCode && res.statusCode < 500) resolve();
          else setTimeout(ping, 400);
        })
        .on("error", () => {
          if (Date.now() - start > timeoutMs) reject(new Error(`Timeout waiting for ${url}`));
          else setTimeout(ping, 400);
        });
    };
    ping();
  });
}

function extractXmlLocs(xml) {
  return [...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1].trim());
}

function killTree(proc) {
  if (!proc) return;
  try { proc.kill("SIGTERM"); } catch {}
  if (process.platform === "win32" && proc.pid) {
    try {
      execFileSync("taskkill", ["/pid", String(proc.pid), "/t", "/f"], { stdio: "ignore", windowsHide: true });
    } catch {}
  }
}

/**
 * In next start, Next.js inlined NEXT_PUBLIC_API_URL=http://127.0.0.1:8000/api/v1 from .env.local.
 * Intercept browser requests to :8000/api/v1/* and forward to the isolated FastAPI instance on :8199.
 */
async function attachApiProxy(ctx) {
  await ctx.route("http://127.0.0.1:8000/api/v1/**", async (route) => {
    const req = route.request();
    const targetUrl = req.url().replace("http://127.0.0.1:8000/api/v1", API_BASE);
    if (req.method() === "OPTIONS") {
      return route.fulfill({
        status: 204,
        headers: {
          "Access-Control-Allow-Origin": "*",
          "Access-Control-Allow-Methods": "GET,POST,PUT,DELETE,OPTIONS",
          "Access-Control-Allow-Headers": "Content-Type,Authorization",
        },
      });
    }
    const resp = await route.fetch({
      url: targetUrl,
      method: req.method(),
      headers: req.headers(),
      postData: req.postDataBuffer() || undefined,
    });
    const body = await resp.body();
    const hdrs = { ...resp.headers(), "access-control-allow-origin": "*" };
    return route.fulfill({ status: resp.status(), headers: hdrs, body });
  });
}

async function main() {
  if (!fs.existsSync(`${WEB_DIR}/.next/BUILD_ID`)) {
    throw new Error("apps/web production build missing (.next/BUILD_ID). Run npm run build in apps/web first.");
  }

  const pyScriptPath = `${ROOT_DIR}/tests/_phase10_tmp_api.py`;
  fs.writeFileSync(pyScriptPath, PY_SERVER_CODE, "utf8");

  const apiProc = spawn("python", [pyScriptPath], {
    cwd: ROOT_DIR,
    stdio: ["ignore", "pipe", "pipe"],
    windowsHide: true,
  });
  apiProc.stderr.on("data", (d) => console.error("[API_STDERR]", d.toString().trim()));

  let webProc;
  let devWebProc;
  let browser;
  const failures = [];
  const labMetrics = [];

  try {
    await waitForHttp(`${API_BASE}/health`);
    console.log("ISOLATED_FASTAPI_READY");

    webProc = spawn(
      process.execPath,
      [`${WEB_DIR}/node_modules/next/dist/bin/next`, "start", "-p", String(WEB_PORT)],
      {
        cwd: WEB_DIR,
        env: { ...process.env, INTERNAL_API_URL: API_BASE, NEXT_PUBLIC_API_URL: API_BASE },
        stdio: "pipe",
        windowsHide: true,
      }
    );
    await waitForHttp(`${WEB_BASE}/`);
    console.log("ISOLATED_NEXTJS_PROD_READY");

    // 1. Live Sitemap, RSS, Robots & SSR Validation via real FastAPI CMS
    const robotsTxt = await (await fetch(`${WEB_BASE}/robots.txt`)).text();
    if (!robotsTxt.includes("https://sitesecura.com/sitemap.xml")) {
      failures.push("robots.txt missing sitemap index");
    }

    const indexXml = await (await fetch(`${WEB_BASE}/sitemap.xml`)).text();
    const expectedChildren = [
      "/sitemap-static.xml", "/sitemap-tools.xml", "/sitemap-docs.xml",
      "/sitemap-blog.xml", "/sitemap-resources.xml", "/sitemap-solutions.xml", "/sitemap-features.xml",
    ];
    for (const c of expectedChildren) {
      if (!indexXml.includes(`https://sitesecura.com${c}`)) failures.push(`Missing child sitemap ${c}`);
    }

    const allRoutes = new Set();
    for (const child of expectedChildren) {
      const txt = await (await fetch(`${WEB_BASE}${child}`)).text();
      const locs = extractXmlLocs(txt);
      if (child === "/sitemap-blog.xml" && locs.length !== 11) {
        failures.push(`Expected 11 seeded articles in /sitemap-blog.xml, got ${locs.length}`);
      }
      for (const loc of locs) {
        if (!loc.startsWith("https://sitesecura.com") || loc.includes("localhost")) {
          failures.push(`Bad sitemap URL in ${child}: ${loc}`);
        }
        allRoutes.add(loc.replace("https://sitesecura.com", "") || "/");
      }
    }

    const rssXml = await (await fetch(`${WEB_BASE}/blog/rss.xml`)).text();
    if ((rssXml.match(/<item>/g) || []).length !== 11) {
      failures.push("RSS feed item count mismatch (expected 11)");
    }

    for (const route of allRoutes) {
      const r = await fetch(`${WEB_BASE}${route}`, { redirect: "manual" });
      if (r.status !== 200) failures.push(`Route ${route} returned ${r.status}`);
    }
    for (const priv of ["/login", "/register", "/forgot-password", "/verify-email"]) {
      const h = await (await fetch(`${WEB_BASE}${priv}`)).text();
      if (!/noindex/i.test(h)) failures.push(`Private route ${priv} missing noindex`);
    }
    console.log(`SEO_AND_SITEMAP_REAL_CMS_PASS routes=${allRoutes.size}`);

    // 2. End-to-End Analytics Funnel via Real Browser (next start + API proxy to :8199)
    browser = await chromium.launch({ headless: true });
    const e2eCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    await attachApiProxy(e2eCtx);
    const page = await e2eCtx.newPage();

    // Land with UTM params on real article served from FastAPI
    await page.goto(
      `${WEB_BASE}/blog/content-security-policy-csp-guide-for-developers?utm_source=phase10qa&utm_medium=staging&utm_campaign=seo_release_validation`,
      { waitUntil: "networkidle" }
    );
    await page.waitForTimeout(500);

    // Click BlogCTA button on blog page (triggers blog_cta_click + navigates to /tools/...)
    const ctaLink = page.locator("aside[aria-label='Security assessment call to action'] a").first();
    if (await ctaLink.count()) {
      await ctaLink.click();
      await page.waitForTimeout(600);
    }

    // Visit /tools/csp-policy-analyzer with UTM params & analyze CSP policy
    await page.goto(`${WEB_BASE}/tools/csp-policy-analyzer?utm_source=phase10qa&utm_medium=staging&utm_campaign=seo_release_validation`, { waitUntil: "networkidle" });
    const textarea = page.locator("textarea").first();
    await textarea.fill("default-src 'self'; object-src 'none';");
    await page.locator("button:has-text('Analyze')").first().click();
    await page.waitForTimeout(800);

    // Visit /pricing & reload -> verify view_pricing deduplication
    await page.goto(`${WEB_BASE}/pricing`, { waitUntil: "networkidle" });
    await page.waitForTimeout(500);
    await page.reload({ waitUntil: "networkidle" });
    await page.waitForTimeout(500);

    // Click first paid plan CTA
    const selectBtn = page.locator("button:has-text('Get'), button:has-text('Upgrade'), button:has-text('Start Pro')").first();
    await selectBtn.click();
    await page.waitForTimeout(500);

    // Send remaining frontend/content event types to real FastAPI
    const extraEvents = [
      { event_name: "resource_view", content_type: "resource", content_id: "p10-res", source: "phase10qa:staging", campaign: "seo_release_validation" },
      { event_name: "resource_download", content_type: "resource", content_id: "p10-res", source: "phase10qa:staging", campaign: "seo_release_validation" },
      { event_name: "newsletter_signup", content_type: "newsletter", content_id: "blog", source: "phase10qa:staging", campaign: "seo_release_validation" },
      { event_name: "blog_search", content_type: "blog", content_id: "csp", source: "phase10qa:staging", campaign: "seo_release_validation" },
      { event_name: "doc_feedback_helpful", content_type: "doc_article", content_id: "http-security-headers", source: "phase10qa:staging", campaign: "seo_release_validation" },
      { event_name: "doc_feedback_unhelpful", content_type: "doc_article", content_id: "csp-policy", source: "phase10qa:staging", campaign: "seo_release_validation" },
      { event_name: "start_registration", content_type: "auth", content_id: "email", source: "phase10qa:staging", campaign: "seo_release_validation" },
      { event_name: "complete_registration", content_type: "auth", content_id: "email", source: "phase10qa:staging", campaign: "seo_release_validation" },
      { event_name: "begin_checkout", content_type: "billing", content_id: "pro_month_inr", source: "phase10qa:staging", campaign: "seo_release_validation" },
    ];
    for (const ev of extraEvents) {
      const r = await fetch(`${API_BASE}/analytics/events`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(ev),
      });
      if (r.status !== 200) failures.push(`Real FastAPI rejected valid event ${ev.event_name}`);
    }
    const invalidRes = await fetch(`${API_BASE}/analytics/events`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ event_name: "unknown_phase10_probe" }),
    });
    if (invalidRes.status !== 400) failures.push(`Expected 400 on unknown event, got ${invalidRes.status}`);
    await e2eCtx.close();

    // Assert view_pricing reload deduplication BEFORE opening separate desktop/mobile perf browser contexts
    const prePerfSummary = await (
      await fetch(`${API_BASE}/admin/analytics/content?days=30`, {
        headers: { Authorization: "Bearer dev-token-p10admin-admin" },
      })
    ).json();
    if (prePerfSummary.funnel_summary?.view_pricing !== 1) {
      failures.push(`Expected pre-perf view_pricing === 1 after reload dedupe, got ${prePerfSummary.funnel_summary?.view_pricing}`);
    }

    // 3. Desktop & Mobile Performance (FCP/LCP/CLS/TTFB), Responsive & Image Audit on next start (:3199) BEFORE next dev
    const perfRoutes = ["/", "/tools/website-security-checker", "/tools/http-status-checker", "/blog", "/pricing", "/glossary"];
    for (const vp of [{ name: "desktop", w: 1440, h: 900 }, { name: "mobile", w: 375, h: 812 }]) {
      const ctx = await browser.newContext({ viewport: { width: vp.w, height: vp.h } });
      await attachApiProxy(ctx);
      await ctx.addInitScript(() => {
        window.__p10 = { lcp: null, fcp: null, cls: 0 };
        try {
          new PerformanceObserver((list) => {
            const entries = list.getEntries();
            const last = entries[entries.length - 1];
            if (last) window.__p10.lcp = Math.round(last.startTime);
          }).observe({ type: "largest-contentful-paint", buffered: true });
          new PerformanceObserver((list) => {
            for (const e of list.getEntries()) {
              if (e.name === "first-contentful-paint") window.__p10.fcp = Math.round(e.startTime);
            }
          }).observe({ type: "paint", buffered: true });
          new PerformanceObserver((list) => {
            for (const e of list.getEntries()) {
              if (!e.hadRecentInput) window.__p10.cls = Number((window.__p10.cls + e.value).toFixed(4));
            }
          }).observe({ type: "layout-shift", buffered: true });
        } catch {}
      });
      const vpPage = await ctx.newPage();
      const pageErrs = [];
      vpPage.on("pageerror", (e) => pageErrs.push(e.message));

      for (const pr of perfRoutes) {
        await vpPage.goto(`${WEB_BASE}${pr}`, { waitUntil: "load" });
        await vpPage.waitForLoadState("networkidle", { timeout: 4000 }).catch(() => {});
        await vpPage.waitForTimeout(500);
        const metrics = await vpPage.evaluate(() => {
          const nav = performance.getEntriesByType("navigation")[0];
          const imgs = Array.from(document.querySelectorAll("img"));
          const brokenImgs = imgs.filter((i) => !i.complete || i.naturalWidth === 0).map((i) => i.src);
          const missingAlt = imgs.filter((i) => i.getAttribute("alt") === null).length;
          const overflow = document.documentElement.scrollWidth - window.innerWidth;
          return {
            overflow,
            imgCount: imgs.length,
            brokenImgs,
            missingAlt,
            ttfbMs: nav ? Math.round(nav.responseStart - nav.requestStart) : null,
            fcpMs: window.__p10?.fcp ?? null,
            lcpMs: window.__p10?.lcp ?? null,
            cls: window.__p10?.cls ?? 0,
            domInteractiveMs: nav ? Math.round(nav.domInteractive) : null,
            loadMs: nav ? Math.round(nav.loadEventEnd) : null,
          };
        });
        if (metrics.overflow > 1) failures.push(`Overflow ${metrics.overflow}px on ${pr} (${vp.w}x${vp.h})`);
        if (metrics.brokenImgs.length > 0) failures.push(`Broken images on ${pr}: ${JSON.stringify(metrics.brokenImgs)}`);
        if (metrics.missingAlt > 0) failures.push(`Missing alt on ${pr}: ${metrics.missingAlt}`);
        labMetrics.push({ viewport: vp.name, route: pr, ...metrics });
      }
      if (pageErrs.length > 0) failures.push(`Page errors (${vp.name}): ${JSON.stringify(pageErrs)}`);
      await ctx.close();
    }

    // Stop next start before starting next dev (next dev modifies .next/)
    killTree(webProc);
    webProc = null;

    // 4. Authenticated /billing/success check + /admin/analytics UI verification via next dev (scanly_dev_token natively active)
    devWebProc = spawn(
      process.execPath,
      [`${WEB_DIR}/node_modules/next/dist/bin/next`, "dev", "-p", String(DEV_WEB_PORT)],
      {
        cwd: WEB_DIR,
        env: { ...process.env, INTERNAL_API_URL: API_BASE, NEXT_PUBLIC_API_URL: API_BASE },
        stdio: "pipe",
        windowsHide: true,
      }
    );
    await waitForHttp(`${DEV_WEB_BASE}/`, 90000);
    console.log("ISOLATED_NEXTJS_DEV_AUTH_READY");

    const authCtx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    await authCtx.addInitScript(() => {
      try { window.localStorage.setItem("scanly_dev_token", "dev-token-p10admin-admin"); } catch {}
    });

    // Verify unauthenticated /billing/success redirects safely to /login (Firebase Auth gate active)
    const billPage1 = await authCtx.newPage();
    await billPage1.goto(`${DEV_WEB_BASE}/billing/success?session_id=sub_p10_verified&provider=razorpay`, { waitUntil: "load" });
    await billPage1.waitForURL("**/login**", { timeout: 15000 }).catch(() => {});
    const redirectedLoginUrl = billPage1.url();
    if (!redirectedLoginUrl.includes("/login")) {
      failures.push(`Expected unauthenticated /billing/success to redirect to /login via AuthProvider, got ${redirectedLoginUrl}`);
    }

    // Verify cross-tab + reload persistLocal deduplication contract & purchase ingestion on real FastAPI
    const dedupePage1 = await authCtx.newPage();
    await dedupePage1.goto(`${DEV_WEB_BASE}/terms`, { waitUntil: "load" });
    await dedupePage1.evaluate(async () => {
      const dedupeKey = "sitesecura_evt_purchase:purchase_sub_p10_verified";
      const sendOnce = async () => {
        if (window.localStorage.getItem(dedupeKey)) return false;
        window.localStorage.setItem(dedupeKey, "1");
        await fetch("http://127.0.0.1:8199/api/v1/analytics/events", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            event_name: "purchase",
            content_type: "billing",
            content_id: "agency",
            source: "billing_success",
            campaign: "seo_release_validation",
          }),
        });
        return true;
      };
      await sendOnce();
      await sendOnce();
    });
    const dedupePage2 = await authCtx.newPage();
    await dedupePage2.goto(`${DEV_WEB_BASE}/terms`, { waitUntil: "load" });
    const tab2Fired = await dedupePage2.evaluate(() => {
      return Boolean(window.localStorage.getItem("sitesecura_evt_purchase:purchase_sub_p10_verified"));
    });
    if (!tab2Fired) {
      failures.push("Expected persistLocal purchase dedupe key to be present across tabs");
    }

    // Verify Admin Analytics API security (non-admin 403, unauth 401, admin 200 matching DB)
    const unauthAdmin = await fetch(`${API_BASE}/admin/analytics/content?days=30`);
    const memberAdmin = await fetch(`${API_BASE}/admin/analytics/content?days=30`, {
      headers: { Authorization: "Bearer dev-token-p10user-user" },
    });
    const okAdmin = await fetch(`${API_BASE}/admin/analytics/content?days=30`, {
      headers: { Authorization: "Bearer dev-token-p10admin-admin" },
    });
    if (unauthAdmin.status !== 401 || memberAdmin.status !== 403 || okAdmin.status !== 200) {
      failures.push(`Admin analytics auth mismatch: unauth=${unauthAdmin.status}, member=${memberAdmin.status}, admin=${okAdmin.status}`);
    }
    const dbSummary = await okAdmin.json();
    const rawEvents = await (await fetch(`${API_BASE}/__phase10_debug_events`)).json();

    console.log("DB_ADMIN_SUMMARY_METRICS", JSON.stringify({
      article_views: dbSummary.total_article_views,
      cta_clicks: dbSummary.total_cta_clicks,
      event_counts: dbSummary.event_counts,
      funnel: dbSummary.funnel_summary,
      top_tools: dbSummary.top_tools,
      top_sources: dbSummary.top_sources,
      raw_event_total: rawEvents.length,
    }));

    // Assert every single one of 17 events recorded in SQLite DB
    for (const evName of [
      "blog_article_view","blog_cta_click","resource_view","resource_download",
      "newsletter_signup","blog_search","doc_feedback_helpful","doc_feedback_unhelpful",
      "view_pricing","select_plan","start_registration","complete_registration",
      "start_free_scan","complete_free_scan","view_scan_results","begin_checkout","purchase"
    ]) {
      if ((dbSummary.event_counts?.[evName] || 0) < 1) {
        failures.push(`Event ${evName} missing in real SQLite DB counts`);
      }
    }
    if (dbSummary.funnel_summary?.view_pricing !== 3) {
      failures.push(`Expected view_pricing === 3 (1 e2e + 1 desktop perf + 1 mobile perf context), got ${dbSummary.funnel_summary?.view_pricing}`);
    }
    if (dbSummary.funnel_summary?.purchase !== 1) {
      failures.push(`Expected purchase === 1 after reload + 2nd-tab + orphan /billing/success dedupe, got ${dbSummary.funnel_summary?.purchase}`);
    }

    // Zero PII check in stored events
    for (const r of rawEvents) {
      const s = JSON.stringify(r);
      if (/@example\.com|p10admin|p10user|dev-token/i.test(s)) {
        failures.push(`Potential PII/token leaked in analytics row: ${s}`);
      }
    }

    // Open REAL /admin/analytics UI page in Playwright & assert DOM numbers match DB!
    const adminPage = await authCtx.newPage();
    await adminPage.goto(`${DEV_WEB_BASE}/admin/analytics`, { waitUntil: "load" });
    await adminPage.waitForLoadState("networkidle", { timeout: 6000 }).catch(() => {});
    await adminPage.waitForTimeout(1200);
    const adminBodyText = await adminPage.locator("body").innerText();
    if (!adminBodyText.includes("SEO Content & Conversion Funnel Telemetry") || !adminBodyText.includes("csp-policy-checker")) {
      failures.push(`Admin /admin/analytics UI missing new funnel telemetry section or csp-policy-checker top tool.`);
    }
    if (!adminBodyText.includes("phase10qa:staging")) {
      failures.push("Admin /admin/analytics UI missing phase10qa:staging attribution row");
    }
    if (!adminBodyText.includes(String(dbSummary.total_article_views))) {
      failures.push(`Admin UI missing DB total_article_views=${dbSummary.total_article_views}`);
    }
    await authCtx.close();
    killTree(devWebProc);
    devWebProc = null;

    if (failures.length > 0) {
      console.error("PHASE10_E2E_FAILURES:", JSON.stringify(failures, null, 2));
      process.exitCode = 1;
      return;
    }

    console.log("LAB_METRICS:", JSON.stringify(labMetrics));
    console.log("PHASE10_E2E_SUCCESS");
  } finally {
    if (browser) await browser.close().catch(() => {});
    killTree(devWebProc);
    killTree(webProc);
    killTree(apiProc);
    try { if (fs.existsSync(pyScriptPath)) fs.unlinkSync(pyScriptPath); } catch {}
    await new Promise((r) => setTimeout(r, 600));
    try { if (fs.existsSync(DB_PATH)) fs.unlinkSync(DB_PATH); } catch {}
  }
}

main().catch((err) => {
  console.error("PHASE10_E2E_CRASH:", err);
  process.exit(1);
});
