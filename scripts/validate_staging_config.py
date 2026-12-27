#!/usr/bin/env python3
"""
SiteSecura — Read-Only Staging Configuration & Isolation Validator (Phase 1I)

Safely validates a staging Settings instance (and optionally compares SHA-256 digests against
a reference production env file without EVER printing secret values or making network calls)
to prevent staging from booting with production databases, live payment gateways, production
encryption keys, or production origin URLs.

Exit codes:
  0 — Staging isolation & safety validation passed.
  1 — Isolation violation, invalid/reused key, or live credential detected.
  2 — Invalid CLI invocation or unreadable env file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from cryptography.fernet import Fernet

_SCRIPT_PATH = Path(__file__).resolve()
_REPO_ROOT = _SCRIPT_PATH.parents[1]
_API_ROOT = _REPO_ROOT / "apps" / "api"
for _p in (str(_REPO_ROOT), str(_API_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app.core.config import Settings  # noqa: E402

ISOLATED_COMPARISON_FIELDS: tuple[str, ...] = (
    "SECRET_KEY",
    "DATABASE_URL",
    "DATABASE_URL_SYNC",
    "REDIS_URL",
    "CELERY_BROKER_URL",
    "CELERY_RESULT_BACKEND",
    "FIREBASE_PROJECT_ID",
    "RESEND_API_KEY",
    "RESEND_WEBHOOK_SECRET",
    "EMAIL_HASH_SECRET",
    "DODO_API_KEY",
    "DODO_WEBHOOK_SECRET",
    "RAZORPAY_KEY_ID",
    "RAZORPAY_KEY_SECRET",
    "RAZORPAY_WEBHOOK_SECRET",
    "PARTNER_PAYOUT_ENCRYPTION_KEY",
    "BLOG_REVALIDATE_SECRET",
)

_PLACEHOLDER_MARKERS: tuple[str, ...] = ("replace_with_", "changeme", "your_", "example_secret")
_PROD_HOSTS: set[str] = {"sitesecura.com", "www.sitesecura.com", "app.sitesecura.com", "api.sitesecura.com"}


def _contains_placeholder(value: Optional[str]) -> bool:
    low = (value or "").strip().lower()
    return any(marker in low for marker in _PLACEHOLDER_MARKERS)


def _parse_env_keys(env_path: Path) -> Dict[str, str]:
    parsed: Dict[str, str] = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        parsed[k.strip()] = v.strip().strip('"').strip("'")
    return parsed


def _digest_or_none(value: Optional[str]) -> Optional[str]:
    clean = (value or "").strip()
    if not clean:
        return None
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()


def validate_staging_firebase_credentials(
    cfg: Settings,
    *,
    raw_env: Optional[Dict[str, str]] = None,
    check_file_exists: bool = False,
) -> tuple[List[str], List[str]]:
    """
    Validates staging Firebase credential delivery (Option A file mount or Option B inline env)
    without ever exposing private keys or secrets.
    """
    errors: List[str] = []
    warnings: List[str] = []

    project_id = (cfg.FIREBASE_PROJECT_ID or "").strip()
    client_email = (cfg.FIREBASE_CLIENT_EMAIL or "").strip()
    private_key = (cfg.FIREBASE_PRIVATE_KEY or "").strip()
    cred_path = (
        getattr(cfg, "FIREBASE_SERVICE_ACCOUNT_PATH", None)
        or cfg.FIREBASE_CREDENTIALS_PATH
        or cfg.GOOGLE_APPLICATION_CREDENTIALS
        or ""
    ).strip()

    if client_email or private_key:
        if not (client_email and private_key):
            errors.append("Both FIREBASE_CLIENT_EMAIL and FIREBASE_PRIVATE_KEY must be set when using inline Firebase credentials.")
        elif _contains_placeholder(client_email) or _contains_placeholder(private_key):
            errors.append("Inline Firebase credentials still contain placeholder markers.")
    elif cred_path:
        if _contains_placeholder(cred_path):
            errors.append("Firebase credentials path contains a placeholder marker.")
        if check_file_exists and not Path(cred_path).is_file():
            errors.append(f"Configured Firebase service account JSON does not exist on host/container path: '{cred_path}'.")
    else:
        errors.append(
            "Staging Firebase Admin credentials missing: configure mounted JSON path "
            "(GOOGLE_APPLICATION_CREDENTIALS/FIREBASE_CREDENTIALS_PATH) or inline FIREBASE_CLIENT_EMAIL + FIREBASE_PRIVATE_KEY."
        )

    if raw_env is not None:
        pub_project = (raw_env.get("NEXT_PUBLIC_FIREBASE_PROJECT_ID") or "").strip()
        if pub_project and not _contains_placeholder(pub_project) and project_id and pub_project != project_id:
            errors.append(
                f"NEXT_PUBLIC_FIREBASE_PROJECT_ID ('{pub_project}') must match FIREBASE_PROJECT_ID ('{project_id}')."
            )

    return errors, warnings


def validate_staging_settings(
    cfg: Settings,
    *,
    prod_cfg: Optional[Settings] = None,
    require_partner_payout_key: bool = True,
    require_firebase_credentials: bool = False,
    check_firebase_file_exists: bool = False,
    raw_env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Evaluates staging isolation, partner key readiness, Firebase delivery, OG revalidation safety, and cross-env separation."""
    errors: List[str] = []
    warnings: List[str] = []

    env_norm = (cfg.ENVIRONMENT or "").strip().lower()
    if env_norm not in ("staging", "stage"):
        errors.append(f"ENVIRONMENT must be 'staging' or 'stage' (found: {cfg.ENVIRONMENT!r}).")

    try:
        staging_warnings = cfg.validate_staging_configuration()
        warnings.extend(staging_warnings)
    except ValueError as exc:
        for line in str(exc).splitlines():
            stripped = line.strip()
            if stripped.startswith("- "):
                errors.append(stripped[2:])
            elif stripped and not stripped.startswith("CRITICAL STAGING"):
                errors.append(stripped)

    for sec_field in ("SECRET_KEY", "DATABASE_URL", "DATABASE_URL_SYNC", "BLOG_REVALIDATE_SECRET", "EMAIL_HASH_SECRET"):
        if _contains_placeholder(getattr(cfg, sec_field, None)):
            errors.append(f"{sec_field} still contains a placeholder marker and must be replaced for staging.")

    reval_url = (getattr(cfg, "NEXT_REVALIDATE_URL", None) or "").strip()
    reval_secret = (getattr(cfg, "BLOG_REVALIDATE_SECRET", None) or "").strip()
    if reval_url:
        from urllib.parse import urlparse
        parsed_rev = urlparse(reval_url)
        rev_host = (parsed_rev.hostname or "").lower()
        if parsed_rev.scheme not in ("http", "https") or not rev_host:
            errors.append("NEXT_REVALIDATE_URL must be a valid http(s) URL.")
        elif rev_host in _PROD_HOSTS:
            errors.append(f"NEXT_REVALIDATE_URL cannot target production host '{rev_host}' in staging.")
        if not reval_secret or len(reval_secret) < 16:
            errors.append("BLOG_REVALIDATE_SECRET must be at least 16 chars when NEXT_REVALIDATE_URL is configured.")

    for redis_field in ("REDIS_URL", "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND"):
        rval = (getattr(cfg, redis_field, None) or "").strip()
        if rval:
            from urllib.parse import urlparse
            rhost = (urlparse(rval).hostname or "").lower()
            if rhost in _PROD_HOSTS:
                errors.append(f"{redis_field} cannot target production host '{rhost}' in staging.")

    if raw_env is not None:
        from urllib.parse import urlparse
        site_url = raw_env.get("NEXT_PUBLIC_SITE_URL", "").strip()
        if not site_url:
            errors.append("NEXT_PUBLIC_SITE_URL must be configured in staging env file.")
        else:
            s_parsed = urlparse(site_url)
            s_host = (s_parsed.hostname or "").lower()
            if s_parsed.scheme != "https" or not s_host:
                errors.append("NEXT_PUBLIC_SITE_URL must use https:// in staging.")
            elif s_host in _PROD_HOSTS:
                errors.append(f"NEXT_PUBLIC_SITE_URL cannot target production host '{s_host}' in staging.")
        for raw_key in ("POSTGRES_PASSWORD", "NEXT_PUBLIC_FIREBASE_API_KEY", "NEXT_PUBLIC_FIREBASE_APP_ID"):
            if raw_key in raw_env and _contains_placeholder(raw_env[raw_key]):
                errors.append(f"{raw_key} still contains a placeholder marker in staging env file.")

    payout_key = (cfg.PARTNER_PAYOUT_ENCRYPTION_KEY or "").strip()
    if require_partner_payout_key and not payout_key:
        errors.append("PARTNER_PAYOUT_ENCRYPTION_KEY must be configured in staging for payout tests.")
    elif payout_key:
        try:
            Fernet(payout_key.encode("ascii"))
        except Exception:
            errors.append("PARTNER_PAYOUT_ENCRYPTION_KEY is not a valid Fernet key.")

    if raw_env is not None:
        pub_project = (raw_env.get("NEXT_PUBLIC_FIREBASE_PROJECT_ID") or "").strip()
        cfg_project = (cfg.FIREBASE_PROJECT_ID or "").strip()
        if pub_project and not _contains_placeholder(pub_project) and cfg_project and pub_project != cfg_project:
            errors.append(
                f"NEXT_PUBLIC_FIREBASE_PROJECT_ID ('{pub_project}') must match FIREBASE_PROJECT_ID ('{cfg_project}')."
            )

    if require_firebase_credentials:
        fb_errors, fb_warnings = validate_staging_firebase_credentials(
            cfg,
            raw_env=raw_env,
            check_file_exists=check_firebase_file_exists,
        )
        errors.extend(fb_errors)
        warnings.extend(fb_warnings)

    if prod_cfg is not None:
        for field in ISOLATED_COMPARISON_FIELDS:
            stg_digest = _digest_or_none(getattr(cfg, field, None))
            prd_digest = _digest_or_none(getattr(prod_cfg, field, None))
            if stg_digest is not None and prd_digest is not None and stg_digest == prd_digest:
                errors.append(f"{field} in staging matches the production configuration value (must be distinct).")

    return {
        "ok": len(errors) == 0,
        "environment": cfg.ENVIRONMENT,
        "errors": errors,
        "warnings": warnings,
        "unresolved_policy_flags": {
            "PARTNER_COMMISSION_HOLD_DAYS": cfg.PARTNER_COMMISSION_HOLD_DAYS,
            "PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE": cfg.PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE,
            "PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS": cfg.PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS,
            "PARTNER_PAYOUT_REQUIRE_VERIFIED_PROFILE": cfg.PARTNER_PAYOUT_REQUIRE_VERIFIED_PROFILE,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate SiteSecura staging configuration without exposing secrets.")
    parser.add_argument("--env-file", type=Path, help="Explicit staging .env file path")
    parser.add_argument("--prod-env-file", type=Path, help="Optional production .env file for hash-only separation checks")
    parser.add_argument("--allow-missing-payout-key", action="store_true", help="Treat missing PARTNER_PAYOUT_ENCRYPTION_KEY as warning")
    parser.add_argument("--require-firebase-credentials", action="store_true", help="Enforce configured staging Firebase Admin credentials")
    parser.add_argument("--check-firebase-file-exists", action="store_true", help="Verify mounted/host Firebase JSON file exists on disk")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report")
    args = parser.parse_args()

    if args.env_file and not args.env_file.is_file():
        print(f"Staging env file not found: {args.env_file}", file=sys.stderr)
        return 2
    if args.prod_env_file and not args.prod_env_file.is_file():
        print(f"Production env file not found: {args.prod_env_file}", file=sys.stderr)
        return 2

    cfg = Settings(_env_file=args.env_file, _env_file_encoding="utf-8") if args.env_file else Settings()
    prod_cfg = Settings(_env_file=args.prod_env_file, _env_file_encoding="utf-8") if args.prod_env_file else None
    raw_env = _parse_env_keys(args.env_file) if args.env_file else None
    report = validate_staging_settings(
        cfg,
        prod_cfg=prod_cfg,
        require_partner_payout_key=not args.allow_missing_payout_key,
        require_firebase_credentials=args.require_firebase_credentials,
        check_firebase_file_exists=args.check_firebase_file_exists,
        raw_env=raw_env,
    )

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status_label = "PASS" if report["ok"] else "FAIL"
        print(f"Staging Configuration Validation: {status_label} (ENVIRONMENT={report['environment']})")
        for err in report["errors"]:
            print(f"  [ERROR] {err}")
        for warn in report["warnings"]:
            print(f"  [WARN]  {warn}")

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
