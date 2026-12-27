/**
 * SiteSecura Phase OG6 — Linux Docker Build, SSR Firebase Safety & Staging Config Regression Suite
 *
 * Run with:
 *   node --experimental-strip-types apps/web/scripts/test_og6_docker_and_staging_readiness.mjs
 */

import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { buildSocialMetadata, getSiteUrl } from "../src/lib/seo.ts";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WEB_DIR = path.resolve(__dirname, "..");
const REPO_ROOT = path.resolve(WEB_DIR, "../..");

let passed = 0;
let failed = 0;

function test(name, fn) {
  try {
    fn();
    console.log(`  [PASS] ${name}`);
    passed++;
  } catch (err) {
    console.error(`  [FAIL] ${name}`);
    console.error("   ", err?.stack || err);
    failed++;
  }
}

function withEnv(vars, fn) {
  const prev = {};
  for (const k of Object.keys(vars)) {
    prev[k] = process.env[k];
    if (vars[k] === undefined) delete process.env[k];
    else process.env[k] = vars[k];
  }
  try {
    return fn();
  } finally {
    for (const k of Object.keys(vars)) {
      if (prev[k] === undefined) delete process.env[k];
      else process.env[k] = prev[k];
    }
  }
}

console.log("====================================================");
console.log("RUNNING PHASE OG6 DOCKER & STAGING READINESS SUITE");
console.log("====================================================");

test("infra/Dockerfile.web uses node:22-alpine, retry-hardened npm ci, dev prune, non-root nextjs", () => {
  const df = fs.readFileSync(path.join(REPO_ROOT, "infra/Dockerfile.web"), "utf8");
  assert.match(df, /FROM node:22-alpine AS builder/);
  assert.match(df, /FROM node:22-alpine AS runner/);
  assert.match(df, /RUN npm ci --fetch-retries=5/);
  assert.match(df, /RUN npm run build && npm prune --omit=dev/);
  assert.match(df, /USER nextjs/);
});

test("apps/web/src/lib/firebase.ts & auth.ts guard unconfigured NEXT_PUBLIC_FIREBASE_API_KEY during Docker/SSR builds", () => {
  const fb = fs.readFileSync(path.join(WEB_DIR, "src/lib/firebase.ts"), "utf8");
  assert.match(fb, /hasFirebaseApiKey/);
  assert.match(fb, /hasFirebaseApiKey\s*\?/);

  const authSrc = fs.readFileSync(path.join(WEB_DIR, "src/lib/auth.ts"), "utf8");
  assert.match(authSrc, /if\s*\(!auth\)\s*return null/);
  assert.match(authSrc, /if\s*\(!auth \|\| typeof window === "undefined"\)/);
});

test("docker-compose.prod.yml and .env.staging.example wire BLOG_REVALIDATE_SECRET & internal NEXT_REVALIDATE_URL", () => {
  const compose = fs.readFileSync(path.join(REPO_ROOT, "docker-compose.prod.yml"), "utf8");
  assert.match(compose, /INTERNAL_API_URL:\s*http:\/\/api:8000\/api\/v1/);
  assert.match(compose, /BLOG_REVALIDATE_SECRET:\s*\$\{BLOG_REVALIDATE_SECRET:-\}/);

  const stagingEnv = fs.readFileSync(path.join(REPO_ROOT, ".env.staging.example"), "utf8");
  assert.match(stagingEnv, /NEXT_REVALIDATE_URL=http:\/\/web:3000\/api\/revalidate\/blog/);
  assert.match(stagingEnv, /BLOG_REVALIDATE_SECRET=/);
});

test("Staging origin resolution keeps canonical, og:url, og:image, and twitter:image bound to staging origin", () => {
  withEnv(
    {
      NODE_ENV: "production",
      NEXT_PUBLIC_SITE_URL: "https://staging.sitesecura.com",
      NEXT_PUBLIC_APP_URL: "https://staging.sitesecura.com",
    },
    () => {
      assert.equal(getSiteUrl(), "https://staging.sitesecura.com");
      const meta = buildSocialMetadata({
        title: "Pricing | SiteSecura",
        description: "Plans",
        path: "/pricing",
        preset: "pricing",
      });
      assert.equal(meta.alternates?.canonical, "https://staging.sitesecura.com/pricing");
      assert.equal(meta.openGraph?.url, "https://staging.sitesecura.com/pricing");
      assert.equal(meta.openGraph?.images?.[0]?.url, "https://staging.sitesecura.com/og/sitesecura-pricing-v2.png");
      assert.equal(meta.twitter?.images?.[0], "https://staging.sitesecura.com/og/sitesecura-pricing-v2.png");
    }
  );
});

console.log("====================================================");
console.log(`OG6 READINESS SUITE RESULT: ${passed} passed, ${failed} failed`);
console.log("====================================================");
if (failed > 0) process.exit(1);
