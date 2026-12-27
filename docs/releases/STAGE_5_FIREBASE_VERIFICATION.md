# Stage 5 Firebase Credential & Console Restriction Verification

**Project:** SiteSecura (`https://sitesecura.com`)  
**Release Candidate:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`)  
**Verification Status:** **`EXTERNAL VERIFICATION REQUIRED`**  

---

## 1. Local & Container Artifact Audit

| Check | Scope | Result |
|---|---|---|
| Release candidate tree (`D:\Sitesecura\scanly-rc-2026-12`) | Historical `NEXT_PUBLIC_FIREBASE_API_KEY` (`scanly-user`, SHA-256 prefix `748d157a4e63cc5f`) | **`0` occurrences** (`[]`) |
| Built Docker images (`scanly-{api,worker,web}:stage5-rc`) | Service-account JSON, `.env*`, historical key markers | **`0` hits** across container filesystems & layer histories |
| Sanitized templates | Working tree `.env.example` | Sanitized placeholder (`your_firebase_web_api_key`); Admin `FIREBASE_PRIVATE_KEY` absent |
| Credential classification | `b68fa8a:.env.example` line `41` (`39`-char Web API key for `scanly-user` / `scanly-user.firebaseapp.com`) | Public browser Firebase client API key (not Firebase Admin SDK service-account key) |

---

## 2. Why External Google Cloud Verification Cannot Be Claimed Locally

Google Cloud Console (`APIs & Services -> Credentials`) and Firebase Console authentication settings cannot be queried or mutated from this local offline/sandboxed Stage 5 verification environment. Accordingly, active key restrictions are **NOT** claimed verified and remain strictly flagged: **`EXTERNAL VERIFICATION REQUIRED`**.

---

## 3. Mandatory Owner Action Checklist Before Public Release / History Export

1. Open **Google Cloud Console -> APIs & Services -> Credentials** for project **`scanly-user`**.
2. Locate the Browser/Web API key matching SHA-256 fingerprint prefix **`748d157a4e63cc5f`**.
3. Verify **Application restrictions** enforce **HTTP referrers**:
   - `https://sitesecura.com/*`
   - `https://*.sitesecura.com/*`
   - *(Any local/staging origin allowlist entries only as intentionally required.)*
4. Verify **API restrictions** limit the key strictly to Firebase Client Auth / Token endpoints (**Identity Toolkit API**, **Token Service API**).
5. In **Firebase Authentication -> Settings -> Authorized domains**, confirm only authorized domains (`sitesecura.com`, `www.sitesecura.com`, `scanly-user.firebaseapp.com`, and local dev hosts if still desired) are permitted.
6. If planning any public repository export containing historical commit `b68fa8a`, rotate the browser key or scrub git history separately before making the repository public.
