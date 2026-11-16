# SITESECURA — PHASE UI-2.1 PRE-IMPLEMENTATION AUDIT & BASELINE
## Scanning Experience Refinement, Timer Removal & Mobile-First Polish

**Document Version:** 1.0.0  
**Phase:** UI-2.1  
**Date:** 2026-11-12  
**Environment:** Local Development Only (`http://localhost:3000` / `http://127.0.0.1:8000`)  
**Auditor Roles:** Senior Next.js Frontend Engineer, SaaS UI/UX Designer, QA Automation Engineer  

---

## 1. COMPONENT INSPECTION & 10-POINT AUDIT FINDINGS

### Point 1: Elapsed Time Calculation
- In `apps/web/src/components/scan/ScanningView.tsx` (lines 47–68):
  ```ts
  const startTime = useMemo(() => {
    if (scan?.started_at) return new Date(scan.started_at).getTime();
    if (scan?.created_at) return new Date(scan.created_at).getTime();
    return Date.now();
  }, [scan?.started_at, scan?.created_at]);
  ```
  `elapsedSeconds` is calculated via `Math.floor((Date.now() - startTime) / 1000)`.

### Point 2: Elapsed Timer Usage Outside Visual Display
- Line 104 uses `elapsedSeconds` internally: `const isLongScan = elapsedSeconds > 25;` to trigger the advisory notice.
- Lines 183–186 render the visible numerical clock:
  ```tsx
  <span className="flex items-center gap-1 font-mono shrink-0 text-slate-600 font-bold">
    <Clock className="w-3 h-3 text-slate-400" />
    <span>{elapsedSeconds}s</span>
  </span>
  ```
- **Finding:** The elapsed timer is not used for any scan logic or scoring. Removing the visible `<span>{elapsedSeconds}s</span>` display while preserving `isLongScan = elapsedSeconds > 25` internally preserves long-scan messaging without creating user impatience.

### Point 3: Scan Status Acquisition
- `apps/web/src/app/scan/[id]/page.tsx` polls `api.getScan(scanId)` every 2000ms.
- Status values returned by the backend: `"queued"`, `"running"`, `"completed"`, `"failed"`.
- Clean interval clearing on terminal status (`completed` or `failed`) or component unmount.

### Point 4: Indeterminate Progress Wave
- Rendered as an animated linear track using pure CSS keyframes (`indeterminate`).
- Does not expose fake percentage numbers, completely adhering to Rule 4.3.

### Point 5 & 6: Educational Tip Rotation & Cleanup
- Rotates through 5 educational security insights every 4500ms using `setInterval`.
- Properly cleans up on unmount: `return () => clearInterval(insightTimer);`.

### Point 7: Long-Scan Advisory Timestamp Source
- Triggered when `elapsedSeconds > 25`, which accurately measures real elapsed duration from `started_at` or `created_at`.

### Point 8: "Scan a different website" Navigation Behavior
- In `ScanningView.tsx` line 221: `<Link href="/#scan-hero">` simply navigates back to the homepage scanner. It does **not** call a cancellation endpoint.
- Labeling must continue to reflect this accurately as *"Return to scanner"* or *"Scan another website"*, avoiding misleading "Cancel" terminology.

### Point 9: Activity Description Text & Backend Alignment
- `ScanningView.tsx` line 99 currently sets:
  `activityDescription = "Inspecting SSL certificates, DNS records, security headers, and cookie attributes..."`
- On smaller viewports, line 182 truncates this to:  
  `Inspecting SSL certificates, DNS records, security headers, a...`
- It prematurely implies sub-checks are executing in real time.
- **Remediation:** Replace with truthful, concise copy:
  - For running:  
    Title: *"Your website security assessment is in progress"*  
    Supporting: *"We are evaluating the website's defensive security configuration. Your report will appear automatically when the assessment finishes."*
  - For queued:  
    Title: *"Your security assessment is queued"*  
    Supporting: *"Your scan is waiting for an available worker. We will start the assessment automatically."*

### Point 10: Mobile Width Layout Ergonomics (< 430px)
- The scanning card currently uses `p-6 sm:p-10`. On 360px viewports, 48px of total horizontal padding cramps content into 312px.
- The radar visualization is fixed at `w-36 h-36 sm:w-44 sm:h-44` (144px). Scaling down to `w-28 h-28 sm:w-36 sm:h-36` on mobile improves vertical proportion.
- The progress area needs clean responsive stacking so the left description and right live badge wrap without truncation.

---

## 2. REFINEMENT BLUEPRINT

1. **Remove Visible Timer:** Remove `Clock` icon and `{elapsedSeconds}s` from the UI. Retain `elapsedSeconds` in memory for `isLongScan` detection (> 25s).
2. **Compact Live Assessment Indicator:** Replace the timer position with a premium badge:
   - Green/Cyan pulsing dot: `<span className="relative flex h-2 w-2"><span className="animate-ping ... bg-emerald-400" /><span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" /></span>`
   - Label: `ASSESSMENT ACTIVE` or `LIVE ASSESSMENT` (when `status === "running"`).
   - Label: `IN QUEUE` (when `status === "queued"`).
   - Subtext: `Updates automatically`.
3. **Restructure Activity Area:**
   - Two-part layout: Left column with clear assessment status and supporting explanation; Right column with live assessment badge.
   - Stack naturally on mobile with zero truncation.
4. **Enhanced Educational Insight Card:**
   - Top row: `Security Insight` badge + `Tip X of 5` indicator.
   - Middle row: Insight title + readable explanation.
   - Bottom row: 5 subtle progress dots indicating the current active tip + `Learn while your website is assessed`.
5. **Mobile-First Responsive Polish:**
   - Card padding adjusted to `p-4 sm:p-8 md:p-10`.
   - Scaled radar graphic (`w-28 h-28 sm:w-36 sm:h-36 md:w-44 md:h-44`).
   - Domain badge with responsive text size (`text-xs sm:text-sm max-w-full break-all`).
   - Clean spacing across all viewports (360px to 1920px).

---

## 3. BASELINE VERIFICATION RESULTS

- TypeScript Check (`npm --prefix apps/web run typecheck`): **PASS (Exit Code: 0)**
- Production Build (`npm --prefix apps/web run build`): **PASS (Exit Code: 0)**
- Verification Tests (`node apps/web/scripts/test_ui_phase2_verification.mjs`): **PASS (9/9)**
- Responsive Audit (`python apps/web/scripts/verify_phase_ui2_responsive.py`): **PASS (26/26)**
- Git Safety: Clean working tree audit; no scanner, backend, monitoring, or deployment changes.
