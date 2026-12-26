/**
 * SiteSecura Phase OG5 — End-to-End Social Preview Integrity, CMS Gate & Infrastructure Regression Suite
 *
 * Run with:
 *   node --experimental-strip-types apps/web/scripts/test_og5_social_preview_integrity.mjs
 */

import assert from "node:assert/strict";
import fs from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  buildSocialMetadata,
  isRasterSocialImageUrl,
  isSafeSeoUrl,
  resolveSocialImage,
} from "../src/lib/seo.ts";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const WEB_DIR = path.resolve(__dirname, "..");
const REPO_ROOT = path.resolve(WEB_DIR, "../..");
const require = createRequire(import.meta.url);
const ts = require(path.join(WEB_DIR, "node_modules", "typescript"));

function loadTsModule(relFromSrc) {
  const absPath = path.join(WEB_DIR, "src", relFromSrc);
  const cache = new Map();
  const load = (filePath) => {
    const resolved = fs.existsSync(filePath) ? filePath : `${filePath}.ts`;
    if (cache.has(resolved)) return cache.get(resolved).exports;
    const source = fs.readFileSync(resolved, "utf8");
    const transpiled = ts.transpileModule(source, {
      compilerOptions: {
        module: ts.ModuleKind.CommonJS,
        target: ts.ScriptTarget.ES2022,
        esModuleInterop: true,
      },
      fileName: resolved,
    });
    const mod = { exports: {} };
    cache.set(resolved, mod);
    const localRequire = (spec) => {
      if (spec.startsWith(".")) {
        return load(path.resolve(path.dirname(resolved), spec));
      }
      if (spec.startsWith("@/")) {
        return load(path.join(WEB_DIR, "src", spec.slice(2)));
      }
      return require(spec);
    };
    const fn = new Function("exports", "require", "module", "__filename", "__dirname", transpiled.outputText);
    fn(mod.exports, localRequire, mod, resolved, path.dirname(resolved));
    return mod.exports;
  };
  return load(absPath);
}

const {
  fetchPublishedBlogPostForOg,
  fetchPublishedResourceForOg,
  resolveInternalCmsApiBase,
} = loadTsModule("lib/og/publicContentFetch.ts");

let passed = 0;
let failed = 0;

async function test(name, fn) {
  try {
    await fn();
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
  for (const key of Object.keys(vars)) {
    prev[key] = process.env[key];
    if (vars[key] === undefined) delete process.env[key];
    else process.env[key] = vars[key];
  }
  const restore = () => {
    for (const key of Object.keys(vars)) {
      if (prev[key] === undefined) delete process.env[key];
      else process.env[key] = prev[key];
    }
  };
  try {
    const out = fn();
    if (out && typeof out.finally === "function") {
      return out.finally(restore);
    }
    restore();
    return out;
  } catch (err) {
    restore();
    throw err;
  }
}

async function main() {
  console.log("====================================================");
  console.log("RUNNING PHASE OG5 INTEGRITY & INFRASTRUCTURE SUITE");
  console.log("====================================================");

  await test("resolveInternalCmsApiBase prefers INTERNAL_API_URL for container SSR/Edge calls", () => {
    withEnv(
      {
        INTERNAL_API_URL: "http://api:8000/api/v1/",
        NEXT_PUBLIC_API_URL: "/api/v1",
      },
      () => {
        assert.equal(resolveInternalCmsApiBase(), "http://api:8000/api/v1");
      }
    );

    withEnv(
      {
        INTERNAL_API_URL: "",
        NEXT_PUBLIC_API_URL: "/api/v1",
      },
      () => {
        assert.equal(resolveInternalCmsApiBase(), "http://127.0.0.1:8000/api/v1");
      }
    );
  });

  await test("fetchPublishedBlogPostForOg & fetchPublishedResourceForOg enforce published_at, draft isolation, and transient fallback", async () => {
    const origFetch = globalThis.fetch;
    const pastIso = new Date(Date.now() - 86_400_000).toISOString();
    const futureIso = new Date(Date.now() + 86_400_000).toISOString();

    try {
      // 1. Invalid slug short-circuits without outbound network call
      let fetchCalls = 0;
      globalThis.fetch = async () => {
        fetchCalls++;
        throw new Error("should not call fetch");
      };
      assert.deepEqual(await fetchPublishedBlogPostForOg("..%2fadmin"), { status: "not_found" });
      assert.deepEqual(await fetchPublishedResourceForOg("UpperCase"), { status: "not_found" });
      assert.equal(fetchCalls, 0);

      // 2. Draft & future-scheduled records return not_found (never leaked to OG PNG renderer)
      globalThis.fetch = async () =>
        new Response(
          JSON.stringify({
            id: "111",
            slug: "draft-leak",
            title: "Secret Draft",
            status: "draft",
            published_at: pastIso,
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        );
      assert.deepEqual(await fetchPublishedBlogPostForOg("draft-leak"), { status: "not_found" });
      assert.deepEqual(await fetchPublishedResourceForOg("draft-leak"), { status: "not_found" });

      globalThis.fetch = async () =>
        new Response(
          JSON.stringify({
            id: "222",
            slug: "future-post",
            title: "Embargoed Release",
            status: "published",
            published_at: futureIso,
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        );
      assert.deepEqual(await fetchPublishedBlogPostForOg("future-post"), { status: "not_found" });
      assert.deepEqual(await fetchPublishedResourceForOg("future-post"), { status: "not_found" });

      // 3. Backend 503 returns unavailable (allows graceful static fallback PNG), HTTP 404 returns not_found
      globalThis.fetch = async () => new Response("Service Unavailable", { status: 503 });
      assert.deepEqual(await fetchPublishedBlogPostForOg("valid-slug"), { status: "unavailable" });
      assert.deepEqual(await fetchPublishedResourceForOg("valid-slug"), { status: "unavailable" });

      globalThis.fetch = async () => new Response("Not Found", { status: 404 });
      assert.deepEqual(await fetchPublishedBlogPostForOg("missing-slug"), { status: "not_found" });

      // 4. Published past record returns ok
      globalThis.fetch = async () =>
        new Response(
          JSON.stringify({
            id: "333",
            slug: "published-post",
            title: "Published Post",
            status: "published",
            published_at: pastIso,
          }),
          { status: 200, headers: { "content-type": "application/json" } }
        );
      const okBlog = await fetchPublishedBlogPostForOg("published-post");
      assert.equal(okBlog.status, "ok");
      assert.equal(okBlog.data.slug, "published-post");
    } finally {
      globalThis.fetch = origFetch;
    }
  });

  await test("OG metadata includes explicit dimensions and image/png MIME for dynamic docs & resource routes", () => {
    withEnv(
      {
        NODE_ENV: "production",
        NEXT_PUBLIC_SITE_URL: "https://sitesecura.com",
      },
      () => {
        const docsMeta = buildSocialMetadata({
          title: "HTTP Security Headers | SiteSecura Docs",
          description: "Hardening headers",
          path: "/docs/security-checks/http-security-headers",
          preset: "docs",
          type: "article",
          image: "/og/docs/security-checks/http-security-headers",
          absoluteTitle: true,
        });
        assert.deepEqual(docsMeta.openGraph?.images?.[0], {
          url: "https://sitesecura.com/og/docs/security-checks/http-security-headers",
          width: 1200,
          height: 630,
          alt: "HTTP Security Headers | SiteSecura Docs",
          type: "image/png",
        });

        const resMeta = buildSocialMetadata({
          title: "Security Checklist | SiteSecura Resources",
          description: "Checklist",
          path: "/resources/pre-launch-checklist",
          preset: "docs",
          type: "article",
          image: "/og/resources/pre-launch-checklist",
          absoluteTitle: true,
        });
        assert.deepEqual(resMeta.openGraph?.images?.[0], {
          url: "https://sitesecura.com/og/resources/pre-launch-checklist",
          width: 1200,
          height: 630,
          alt: "Security Checklist | SiteSecura Resources",
          type: "image/png",
        });
      }
    );
  });

  await test("Security URL filters reject traversal, double-encoding, credentials, foreign extensionless, and prod localhost", () => {
    withEnv(
      {
        NODE_ENV: "production",
        NEXT_PUBLIC_SITE_URL: "https://sitesecura.com",
      },
      () => {
        const malicious = [
          "https://sitesecura.com/og/../admin",
          "https://sitesecura.com/api/v1/media/..%252fsecret.png",
          "https://user:pass@sitesecura.com/og/sitesecura-home-v2.png",
          "https://evil.example/og/blog/injected",
          "https://sitesecura.com/og/blog/test?title=override",
          "http://localhost:8000/api/v1/media/test.png",
          "javascript:alert(1)//.png",
          "https://sitesecura.com/favicon.svg",
          "https://sitesecura.com/logo.ico",
          "https://sitesecura.com/api/v1/media/blog/a%00.png",
        ];
        for (const url of malicious) {
          assert.equal(isRasterSocialImageUrl(url), false, `Must reject ${url}`);
          const resolved = resolveSocialImage(url, "blog");
          assert.equal(resolved.url, "https://sitesecura.com/og/sitesecura-blog-v2.png");
        }
        assert.equal(isSafeSeoUrl("/og/blog/valid-post"), true);
        assert.equal(isSafeSeoUrl("https://sitesecura.com/api/v1/media/blog/hero.png"), true);
      }
    );
  });

  await test("Production/Staging Nginx configs do not hijack /docs or /og/ routes to FastAPI", () => {
    for (const rel of ["infra/nginx.prod.conf", "infra/nginx.staging.conf"]) {
      const conf = fs.readFileSync(path.join(REPO_ROOT, rel), "utf8");
      assert.equal(conf.includes("location /docs"), false, `${rel} must not proxy /docs to FastAPI`);
      assert.equal(conf.includes("location /og"), false, `${rel} must not override /og routing`);
      assert.equal(conf.includes("proxy_pass http://web_upstream"), true, `${rel} must route frontend traffic to web_upstream`);
    }
  });

  await test("sitemap-resources.xml enforces force-dynamic & no-store and blog/[slug] emits real 404 before Suspense flush", () => {
    const resSitemap = fs.readFileSync(path.join(WEB_DIR, "src/app/sitemap-resources.xml/route.ts"), "utf8");
    assert.match(resSitemap, /export const dynamic\s*=\s*["']force-dynamic["']/);
    assert.match(resSitemap, /cache:\s*["']no-store["']/);

    const blogPage = fs.readFileSync(path.join(WEB_DIR, "src/app/blog/[slug]/page.tsx"), "utf8");
    assert.match(blogPage, /if\s*\(!targetSlug\)\s*\{\s*notFound\(\);\s*\}/);

    const dockerfileWeb = fs.readFileSync(path.join(REPO_ROOT, "infra/Dockerfile.web"), "utf8");
    assert.match(dockerfileWeb, /COPY --from=builder \/app\/public \.\/public/);
    assert.match(dockerfileWeb, /COPY --from=builder \/app\/\.next \.\/\.next/);
  });

  console.log("====================================================");
  console.log(`OG5 INTEGRITY SUITE RESULT: ${passed} passed, ${failed} failed`);
  console.log("====================================================");
  if (failed > 0) process.exit(1);
}

main();
