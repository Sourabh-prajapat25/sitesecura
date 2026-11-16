# SITESECURA — PHASE UI-2 PRE-IMPLEMENTATION AUDIT & BASELINE

**Document Version:** 1.0.0  
**Phase:** UI-2 (Premium Scan Experience, Security Report Redesign & Guest Registration Conversion)  
**Date:** 2026-11-12  
**Environment:** Local Development Only (`http://localhost:3000` / `http://127.0.0.1:8000`)  
**Auditor Roles:** Principal Frontend Engineer, Senior Next.js Architect, SaaS UI/UX Designer, QA Automation Engineer  

---

## 1. EXECUTIVE SUMMARY & OBJECTIVES

This audit establishes the definitive baseline of SiteSecura's public scanning, security report display, authentication lifecycle, and PDF generation systems prior to any modifications.

Non-negotiable Phase UI-2 boundaries:
1. **Scanner Execution Logic Preserved:** No modifications to `scanner/` modules, scoring algorithms, risk level thresholds, or check definitions.
2. **Continuous Monitoring System Untouched:** The M1–M2.5 Celery Beat schedules, PostgreSQL `FOR UPDATE SKIP LOCKED` dispatchers, watchdog recoveries, and database models remain 100% untouched.
3. **API Contracts Preserved:** No breaking changes to existing FastAPI endpoints, query parameters, or response models.
4. **Authoritative Backend Security:** Firebase Authentication and FastAPI RBAC remain the sole security boundaries. Client-side visibility flags never substitute for backend access control.
5. **Git Safety:** Zero commits, zero pushes, zero tag manipulations, and preservation of all uncommitted working tree modifications.

---

## 2. COMPONENT INVENTORY & FRONTEND ARCHITECTURE

The frontend is built on **Next.js 14 (App Router)**, **TypeScript 5.5**, **Tailwind CSS 3.4**, and **Lucide React**.

| Functional Domain | Primary File Path | Responsibility |
|---|---|---|
| **Public Scan Initiation (Hero)** | `apps/web/src/components/home/LandingScanner.tsx` | Validates input domain, calls `api.startScan()`, and navigates to `/scan/[id]`. |
| **Tool Scan Initiation** | `apps/web/src/components/tools/ToolScannerLauncher.tsx` | Dedicated scanner input launcher for specialized security tool pages. |
| **Scan Execution & Report Route** | `apps/web/src/app/scan/[id]/page.tsx` | Consolidated route managing loading/scanning, failure handling, and completed report presentation. |
| **Pending Scan Context** | `apps/web/src/lib/scanContext.ts` | Storage utility (`sessionStorage` + `localStorage`) managing `sitesecura_pending_scan` context for post-auth continuity. |
| **Score Ring Visualization** | `apps/web/src/components/ScoreRing.tsx` | SVG circular gauge displaying score (0–100) and risk level coloring. |
| **Security Finding Card** | `apps/web/src/components/FindingCard.tsx` | Expandable finding card rendering title, severity badge, plain-English summary, and technical evidence. |
| **Locked Finding Card** | `apps/web/src/components/LockedFindingCard.tsx` | Paywall-protected teaser card for redacted premium findings. |
| **Report Conversion Section** | `apps/web/src/components/ReportConversionSection.tsx` | Entitlement-aware bottom banner presenting context-specific upgrade CTAs. |
| **Upgrade Modal** | `apps/web/src/components/UpgradeModal.tsx` | Modal presenting subscription plans and checkout triggers. |
| **Authentication Provider** | `apps/web/src/components/auth/AuthProvider.tsx` | Firebase Auth listener providing `isAuthenticated`, `plan`, `user`, and `loading`. |
| **Registration Form** | `apps/web/src/app/register/page.tsx` | User signup flow supporting `domain` and `scan_id` query parameters. |
| **Login Form** | `apps/web/src/app/login/page.tsx` | User sign-in flow supporting `redirect` query parameter. |
| **Dashboard Welcome Banner** | `apps/web/src/components/dashboard/PendingScanWelcomeBanner.tsx` | Post-registration dashboard component prompting the user to add their scanned domain. |

---

## 3. SCAN LIFECYCLE & API SPECIFICATION

Tracing the end-to-end scan lifecycle across client and server:

```
[User Input: domain]
       │
       ▼
[LandingScanner.tsx] ──> normalizeDomain() (strips scheme, path, port)
       │
       ▼
POST /api/v1/scans { domain: "example.com" }
       │
       ├─► Anonymous User: Validates IP rate limit (3 scans / 24 hrs).
       ├─► Authenticated User: Validates and reserves organization monthly scan quota.
       │
       ▼
Backend creates Scan(id=<uuid>, status="queued")
       │
       ▼
Enqueues Celery task: scan_website_task.delay(scan_id)
       │
       ▼
Frontend receives ScanResponse(id=<uuid>, status="queued")
       │
       ▼
Frontend router.push(`/scan/${scan.id}`)
       │
       ▼
[apps/web/src/app/scan/[id]/page.tsx]
       │
       ├─► Polling Loop: GET /api/v1/scans/{scan_id} every 2000ms.
       │   (Alternative endpoint: GET /api/v1/scans/{scan_id}/status)
       │
       ├─► Status == "queued"  ──> Render Scanning State
       ├─► Status == "running" ──> Render Scanning State
       ├─► Status == "failed"  ──> Stop polling, render Error State
       └─► Status == "completed" ──> Stop polling, render Full Report
```

### 3.1 Real Scanner Progress vs. Synthetic Stages

**CRITICAL FINDING (Section 4.3 Compliance):**  
Inspection of `apps/api/app/services/scan_service.py` (`execute_scan_job`) reveals:
- When a Celery worker executes the scan job, it transitions status from `"queued"` to `"running"`.
- It executes `run_security_scan(scan.domain, ...)` synchronously within the Celery task.
- Once all checks (SSL, DNS, Headers, Cookies, Tech) complete in Python memory, the worker writes all `ScanCheck` records, `score`, and `score_breakdown` to PostgreSQL and sets `status = "completed"`.
- **The backend DOES NOT record or broadcast intermediate sub-check percentages or completed stages to the database during execution.**
- Therefore, in strict adherence to Rule 4.3, the frontend **must not fabricate fake progress percentages or simulate completed sub-checks with client timers**. It must present an **honest indeterminate progress indicator**, general scan status (`queued`, `running`), real elapsed time, and educational security insights.

---

## 4. AUTHENTICATION & ACCESS CONTROL MATRIX

### 4.1 Authentication State Resolution
In `apps/web/src/components/auth/AuthProvider.tsx`:
- Firebase state is asynchronous. `authLoading: true` indicates unresolved authentication state.
- `authLoading: false && !user` confirms a verified **Guest / Anonymous visitor**.
- `authLoading: false && !!user` confirms an **Authenticated user**.
- Rule 8.2: The conversion modal **must never display while `authLoading` is true**.

### 4.2 Permission & Entitlements Matrix

| Feature / Surface | Guest (Unauthenticated) | Registered Free Plan | Paid Plan (Basic / Pro / Agency) | Authoritative Boundary |
|---|---|---|---|---|
| **Public Scan Trigger** | Max 3 scans / 24 hr per IP | Monthly quota based on plan | Plan quota (10 to 500+ / mo) | Backend (`check_rate_limit`, `check_and_reserve_scan_quota`) |
| **Initial Security Score & Risk** | Visible | Visible | Visible | Backend + Frontend |
| **Executive Narrative Summary** | Visible | Visible | Visible | Generated client-side from returned checks |
| **Top 3 High-Impact Findings** | Visible with full details | Visible with full details | Visible with full details | Backend server-side redaction (`filter_findings_for_viewer`) |
| **Remaining Findings (>3)** | Redacted (`is_locked: true`) | Redacted (`is_locked: true`) | Unlocked (`is_locked: false`) | Backend server-side redaction (`filter_findings_for_viewer`) |
| **Technical Evidence / Headers** | Hidden on locked cards | Hidden on locked cards | Full raw evidence visible | Backend does not send evidence on locked checks |
| **Executive PDF Download** | Locked (`401 Unauthorized`) | Locked (`canDownloadPdf: false`) | Unlocked (`canDownloadPdf: true`) | Backend (`apps/api/app/api/v1/scans.py:download_scan_pdf`) |
| **Scan Again Action** | Allowed (subject to IP rate limit) | Allowed (subject to quota) | Allowed (subject to quota) | Backend `POST /api/v1/scans` |
| **Continuous Monitoring** | Prohibited | Prohibited (locked) | Enabled (weekly automated scans) | Celery Beat + Entitlements |
| **Scan Ownership Claiming** | Backend does not reassign `org_id` | Backend does not reassign `org_id` | Dashboard allows adding domain | Backend (`organization_id` immutable on historical public scan) |

---

## 5. PDF DOWNLOAD INTEGRATION AUDIT

### 5.1 Endpoint & Method
- Endpoint: `GET /api/v1/scans/{scan_id}/pdf`
- Handler: `apps/api/app/api/v1/scans.py:download_scan_pdf`
- Client Method: `api.downloadScanPdf(scanId, domain)` in `apps/web/src/lib/api.ts`

### 5.2 Security & Permissions
- Backend dependency: `auth: AuthContext = Depends(get_current_auth_context)`.
- If an unauthenticated guest calls the endpoint, the server responds with `401 Unauthorized`.
- If a free-tier user calls the endpoint, the frontend entitlement check `canDownloadPdf(plan)` intercepts the click and opens the Upgrade Modal with context `"pdf"`.
- Rate limiting: Authenticated users are limited to 5 PDF downloads per 60 seconds (`ratelimit:pdf:{user_id}`).
- Filename Sanitization: Server returns header `Content-Disposition: attachment; filename="SiteSecura-Security-Report-{domain}-{date}.pdf"`. The client parses this or falls back to a clean client-generated filename.

---

## 6. CURRENT DEFICIENCIES & REDESIGN BLUEPRINT

### 6.1 Problem A: Basic Scanning / Loading Screen
- **Current State:** A single circular spinner, "Scanning Website", and a simple text stage box.
- **Deficiencies:** Excessive empty whitespace, lack of dynamic activity indicators, lack of elapsed timer, no honest handling of long-running or delayed scans, poor visual depth.
- **Redesign Blueprint:**
  - Modern security shield container with ambient cybersecurity pulse animation.
  - Clear header: "Website Security Assessment" with domain badge.
  - Honest indeterminate security radar / perimeter progress wave.
  - Active status pill ("Queued in Celery" / "Executing Defensive Inspection").
  - Real elapsed time counter (seconds elapsed since observation).
  - Informative educational security insights rotating at an accessible 4-second pace.
  - Network disconnect / retry / cancel safeguards.

### 6.2 Problem B: Report Header Action Alignment
- **Current State:** The header actions (`Scan Again`, `Download PDF`, and `Dashboard`) are stacked vertically on mobile and tablet, and create an unbalanced, excessively tall header on desktop.
- **Deficiencies:** Buttons have inconsistent layout behavior; "Scan Again" currently just navigates to `/#scan-hero` instead of initiating a direct rescan.
- **Redesign Blueprint:**
  - Equal-height horizontal button group on desktop (`flex flex-row items-center gap-2.5`).
  - Scan Again: Outline secondary button with instant trigger (`api.startScan`), double-click debounce, spinning loading state, and error toast.
  - Download PDF: Outline secondary button with spinner loading state and error handling.
  - Dashboard: Primary high-contrast button (`bg-slate-900`) for authenticated users.
  - Responsive stacking with full-width touch targets on mobile viewports (< 640px).
  - Robust domain wrapping using `break-all` and flex wrapping to prevent action displacement.

### 6.3 Problem C: Guest Conversion Experience
- **Current State:** Conversion only exists as a static card at the very bottom of the report page (`ReportConversionSection.tsx`). Guests often read the score and bounce without knowing registration is free.
- **Deficiencies:** No unobtrusive conversion modal after viewing the report; no structured return-flow mechanism that safely redirects back to the exact scan after registration or sign-in.
- **Redesign Blueprint:**
  - Implement a dedicated `GuestConversionModal` component.
  - Strict display trigger: Unauthenticated guests only (`!authLoading && !isAuthenticated`), completed scans only, after report is fully visible (subtle 2.5s delay).
  - Session-scoped persistence: Uses `sessionStorage.getItem("sitesecura_guest_modal_dismissed_" + scanId)` so it never re-prompts during the same session on page reload or navigation.
  - Clear value proposition: 4 genuine benefits (save history, detailed guidance, dashboard access, domain monitoring eligibility).
  - Navigation return flow: Links to `/register?scan_id=...&domain=...&redirect=/scan/...` and `/login?redirect=/scan/...`.
  - Accessible dialog semantics: `role="dialog"`, `aria-modal="true"`, focus trapping, Escape key support, scroll lock prevention.

---

## 7. BASELINE BUILD & TEST EXECUTION RESULTS

Commands executed locally in `apps/web`:

| Verification Check | Exact Command | Exit Code | Observed Result | Status |
|---|---|---|---|---|
| **TypeScript Typecheck** | `npm --prefix apps/web run typecheck` | `0` | Clean pass across all 109 routes and components. Zero type errors. | **PASS** |
| **ESLint Check** | `npm --prefix apps/web run lint` | `1` | Interactive prompt (`next lint` prompted configuration because no `.eslintrc.json` was committed). | **BASELINE DOCUMENTED** |
| **Production Build** | `npm --prefix apps/web run build` | `0` | Next.js 14.2.35 generated all 109 pages successfully (SSG/Static/Dynamic). | **PASS** |

### 7.1 Initial Git Working Tree Status
- Working directory: `d:\Sitesecura\scanly`
- Modified files from previous phases (preserved):
  - `.dockerignore`, `.gitignore`, `docker-compose.prod.yml`, `infra/Dockerfile.api`, `infra/Dockerfile.worker`
  - Backend files: `apps/api/app/api/v1/websites.py`, `apps/api/app/core/clock.py`, `apps/api/app/core/config.py`, `apps/api/app/db/session.py`, `apps/api/app/models/*`, `apps/api/app/services/*`, `apps/api/app/tasks/*`
  - Web files: Various content pages, layouts, and components.
- Zero destructive git operations will be executed. All changes will be strictly scoped to `apps/web/src/` and verified with tests.

---

## 8. PHASE UI-2 IMPLEMENTATION READINESS

With the baseline established, architecture audited, and constraints verified:
- **Phase 0 Audit is Complete.**
- Ready to proceed to **Phase K2 (Scanning UI Experience)**.
