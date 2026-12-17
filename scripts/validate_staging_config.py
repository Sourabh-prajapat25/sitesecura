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
)


def _digest_or_none(value: Optional[str]) -> Optional[str]:
    clean = (value or "").strip()
    if not clean:
        return None
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()


def validate_staging_settings(
    cfg: Settings,
    *,
    prod_cfg: Optional[Settings] = None,
    require_partner_payout_key: bool = True,
) -> Dict[str, Any]:
    """Evaluates staging isolation, partner key readiness, and optional cross-env separation."""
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

    payout_key = (cfg.PARTNER_PAYOUT_ENCRYPTION_KEY or "").strip()
    if require_partner_payout_key and not payout_key:
        errors.append("PARTNER_PAYOUT_ENCRYPTION_KEY must be configured in staging for payout tests.")
    elif payout_key:
        try:
            Fernet(payout_key.encode("ascii"))
        except Exception:
            errors.append("PARTNER_PAYOUT_ENCRYPTION_KEY is not a valid Fernet key.")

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
    report = validate_staging_settings(
        cfg,
        prod_cfg=prod_cfg,
        require_partner_payout_key=not args.allow_missing_payout_key,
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
