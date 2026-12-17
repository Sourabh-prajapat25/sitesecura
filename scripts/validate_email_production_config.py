#!/usr/bin/env python3
"""
SiteSecura — Read-Only Production Email Configuration Validator (EMAIL-17)

Safely loads production settings (via Settings(_env_file=...) or process environment) and validates
all required Resend, sender identity, webhook secret, privacy HMAC, queue/DB/Redis URL, and domain
constraints WITHOUT ever printing secrets, sending emails, making network calls, or modifying files.

Exit codes:
  0 — All blocking production email & infrastructure settings are valid.
  1 — Missing, placeholder, insecure, or malformed critical configuration detected.
  2 — Invalid CLI invocation or missing explicit --env-file.
"""
from __future__ import annotations

import argparse
from email.utils import parseaddr
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

from email_validator import EmailNotValidError, validate_email

_SCRIPT_PATH = Path(__file__).resolve()
_REPO_ROOT = _SCRIPT_PATH.parents[1]
_API_ROOT = _REPO_ROOT / "apps" / "api"
for _p in (str(_REPO_ROOT), str(_API_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app.core.config import (  # noqa: E402
    Settings,
    is_placeholder_or_invalid_resend_key,
    is_placeholder_or_invalid_resend_webhook_secret,
    validate_email_app_base_url,
)
from app.repositories.email_ledger import _is_usable_secret  # noqa: E402


_LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1", "0.0.0.0")

SERVICE_SCOPE_MAP: Dict[str, List[str]] = {
    "ENVIRONMENT": ["api", "worker", "email_worker", "beat"],
    "SECRET_KEY": ["api", "worker", "email_worker", "beat"],
    "DATABASE_URL": ["api", "worker", "email_worker", "beat"],
    "DATABASE_URL_SYNC": ["api", "worker", "email_worker", "beat"],
    "REDIS_URL": ["api", "worker", "email_worker", "beat"],
    "CELERY_BROKER_URL": ["api", "worker", "email_worker", "beat"],
    "CELERY_RESULT_BACKEND": ["api", "worker", "email_worker", "beat"],
    "NEXT_PUBLIC_APP_URL": ["api", "web (build/runtime)"],
    "EMAIL_PROVIDER": ["api", "worker", "email_worker", "beat"],
    "RESEND_API_KEY": ["api", "email_worker"],
    "RESEND_API_BASE_URL": ["api", "email_worker"],
    "RESEND_WEBHOOK_SECRET": ["api"],
    "EMAIL_HASH_SECRET": ["api", "worker", "email_worker", "beat"],
    "EMAIL_APP_URL": ["api", "worker", "email_worker", "beat"],
    "EMAIL_FROM": ["api", "email_worker"],
    "EMAIL_FROM_NAME": ["api", "email_worker"],
    "EMAIL_REPLY_TO": ["api", "worker", "email_worker", "beat"],
    "EMAIL_SUPPORT_INBOX": ["api", "worker", "email_worker"],
    "EMAIL_TIMEOUT_SECONDS": ["api", "email_worker"],
    "EMAIL_MAX_RETRIES": ["email_worker"],
    "EMAIL_RETRY_BACKOFF_SECONDS": ["email_worker"],
}


def _secret_status(raw: Optional[str], *, valid_fn) -> str:
    if not raw or not str(raw).strip():
        return "MISSING"
    return "SET_VALID" if valid_fn(str(raw).strip()) else "PLACEHOLDER_OR_INVALID"


def _has_local_host(raw_url: Optional[str]) -> bool:
    if not raw_url:
        return False
    lowered = str(raw_url).strip().lower()
    return any(h in lowered for h in _LOCAL_HOSTS)


def load_isolated_settings(env_file: Optional[Path]) -> Settings:
    """
    Loads Settings strictly from `env_file` (when provided) or defaults + process env,
    never leaking local development `.env` files during explicit `--env-file` checks.
    """
    if env_file is not None:
        return Settings(_env_file=env_file, _env_file_encoding="utf-8")
    return Settings()


def validate_email_production_settings(cfg: Settings) -> Dict[str, Any]:
    """
    Evaluates production readiness of email and core runtime settings without returning secrets.
    Returns a structured report dict containing `ok`, `errors`, `warnings`, and `checks`.
    """
    errors: List[str] = []
    warnings: List[str] = []
    checks: List[Dict[str, Any]] = []

    def add_check(
        name: str,
        status: str,
        required: bool,
        detail: str,
        *,
        is_secret: bool = False,
        value_preview: Optional[str] = None,
    ) -> None:
        checks.append(
            {
                "name": name,
                "status": status,
                "required": required,
                "services": SERVICE_SCOPE_MAP.get(name, []),
                "value": "[MASKED]" if is_secret else (value_preview or ""),
                "detail": detail,
            }
        )

    env_val = (cfg.ENVIRONMENT or "").strip().lower()
    if env_val != "production":
        errors.append(f"ENVIRONMENT must be 'production' (found: {cfg.ENVIRONMENT!r}).")
        add_check("ENVIRONMENT", "FAIL", True, f"Expected 'production', got {cfg.ENVIRONMENT!r}", value_preview=cfg.ENVIRONMENT)
    else:
        add_check("ENVIRONMENT", "PASS", True, "Production mode enabled", value_preview=cfg.ENVIRONMENT)

    # 1. Core shared secrets and URLs required by API, Celery email worker, and Beat
    sk_ok = _is_usable_secret(cfg.SECRET_KEY, min_len=32)
    if not sk_ok:
        errors.append("SECRET_KEY must be a unique non-placeholder secret of at least 32 characters.")
        add_check("SECRET_KEY", "FAIL", True, _secret_status(cfg.SECRET_KEY, valid_fn=lambda s: _is_usable_secret(s, min_len=32)), is_secret=True)
    else:
        add_check("SECRET_KEY", "PASS", True, "SET_VALID (>=32 chars)", is_secret=True)

    for db_key in ("DATABASE_URL", "DATABASE_URL_SYNC"):
        db_val = getattr(cfg, db_key, "") or ""
        db_lower = db_val.lower()
        has_db_placeholder = any(
            m in db_lower for m in ("scanly_dev_password", "replace_with", "changeme", "placeholder")
        )
        if has_db_placeholder or db_lower.startswith("sqlite") or _has_local_host(db_val) or not db_val.strip():
            errors.append(f"{db_key} must point to non-local PostgreSQL without placeholder or dev credentials.")
            add_check(db_key, "FAIL", True, "Missing, SQLite, localhost, or placeholder/dev password detected", is_secret=True)
        else:
            add_check(db_key, "PASS", True, "Non-local PostgreSQL DSN configured", is_secret=True)

    for r_key in ("REDIS_URL", "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND"):
        r_val = getattr(cfg, r_key, "") or ""
        if not r_val.strip() or _has_local_host(r_val):
            errors.append(f"{r_key} must point to a non-local Redis endpoint in production.")
            add_check(r_key, "FAIL", True, "Missing or points to localhost/loopback", is_secret=True)
        else:
            add_check(r_key, "PASS", True, "Non-local Redis endpoint configured", is_secret=True)

    if (cfg.CELERY_BROKER_URL or "").strip() != (cfg.REDIS_URL or "").strip():
        warnings.append("CELERY_BROKER_URL differs from REDIS_URL; confirm intentional Redis DB/host split.")

    next_app = (cfg.NEXT_PUBLIC_APP_URL or "").strip()
    if not next_app.startswith("https://") or _has_local_host(next_app):
        errors.append(f"NEXT_PUBLIC_APP_URL must be a non-local HTTPS origin (found: {next_app!r}).")
        add_check("NEXT_PUBLIC_APP_URL", "FAIL", True, "Must be HTTPS without localhost", value_preview=next_app)
    else:
        add_check("NEXT_PUBLIC_APP_URL", "PASS", True, "Valid HTTPS origin", value_preview=next_app)

    # 2. Email provider & Resend credentials
    if (cfg.EMAIL_PROVIDER or "").strip().lower() != "resend":
        errors.append(f"EMAIL_PROVIDER must be 'resend' in production (found: {cfg.EMAIL_PROVIDER!r}).")
        add_check("EMAIL_PROVIDER", "FAIL", True, "Only 'resend' is permitted in production", value_preview=cfg.EMAIL_PROVIDER)
    else:
        add_check("EMAIL_PROVIDER", "PASS", True, "Resend provider active", value_preview=cfg.EMAIL_PROVIDER)

    api_key_state = _secret_status(cfg.RESEND_API_KEY, valid_fn=lambda s: not is_placeholder_or_invalid_resend_key(s))
    if api_key_state != "SET_VALID":
        errors.append(f"RESEND_API_KEY is {api_key_state}; configure a valid live 're_...' Resend API key.")
        add_check("RESEND_API_KEY", "FAIL", True, api_key_state, is_secret=True)
    else:
        add_check("RESEND_API_KEY", "PASS", True, "SET_VALID ('re_' prefix, non-placeholder)", is_secret=True)

    wh_state = _secret_status(
        cfg.RESEND_WEBHOOK_SECRET,
        valid_fn=lambda s: not is_placeholder_or_invalid_resend_webhook_secret(s),
    )
    if wh_state != "SET_VALID":
        errors.append(f"RESEND_WEBHOOK_SECRET is {wh_state}; webhook endpoint requires valid 'whsec_...' Svix secret.")
        add_check("RESEND_WEBHOOK_SECRET", "FAIL", True, wh_state, is_secret=True)
    else:
        add_check("RESEND_WEBHOOK_SECRET", "PASS", True, "SET_VALID ('whsec_' base64 Svix secret)", is_secret=True)

    hash_state = _secret_status(cfg.EMAIL_HASH_SECRET, valid_fn=lambda s: _is_usable_secret(s, min_len=16))
    if hash_state != "SET_VALID":
        errors.append(
            f"EMAIL_HASH_SECRET is {hash_state}; set a dedicated unique random secret (>=16 chars, >=32 recommended) for privacy HMAC hashes."
        )
        add_check("EMAIL_HASH_SECRET", "FAIL", True, hash_state, is_secret=True)
    else:
        add_check("EMAIL_HASH_SECRET", "PASS", True, "SET_VALID (dedicated HMAC key)", is_secret=True)

    # 3. Canonical URLs & sender identity configuration
    try:
        normalized_email_url = validate_email_app_base_url(cfg.EMAIL_APP_URL)
        add_check("EMAIL_APP_URL", "PASS", True, "Canonical HTTPS SiteSecura origin", value_preview=normalized_email_url)
    except ValueError as exc:
        errors.append(f"EMAIL_APP_URL invalid: {exc}")
        add_check("EMAIL_APP_URL", "FAIL", True, str(exc), value_preview=cfg.EMAIL_APP_URL)

    raw_base_url = (cfg.RESEND_API_BASE_URL or "").strip()
    parsed_resend = urlparse(raw_base_url)
    if parsed_resend.scheme != "https" or not parsed_resend.hostname:
        errors.append(f"RESEND_API_BASE_URL must be a valid HTTPS URL (found: {raw_base_url!r}).")
        add_check("RESEND_API_BASE_URL", "FAIL", False, "Must be HTTPS URL", value_preview=raw_base_url)
    else:
        add_check("RESEND_API_BASE_URL", "PASS", False, "HTTPS Resend API URL", value_preview=raw_base_url)

    email_from_raw = (cfg.EMAIL_FROM or "").strip()
    _, parsed_from = parseaddr(email_from_raw)
    from_addr = (parsed_from or email_from_raw).strip().lower()
    try:
        if not from_addr or "@" not in from_addr:
            raise ValueError("Missing sender address")
        if any(bad in from_addr for bad in ("example.com", "localhost", "resend.dev")):
            raise ValueError(f"Disallowed sender domain in EMAIL_FROM ({from_addr})")
        validate_email(from_addr, check_deliverability=False)
        add_check("EMAIL_FROM", "PASS", True, "Valid sender format and non-sandbox domain", value_preview=email_from_raw)
    except (EmailNotValidError, ValueError) as exc:
        errors.append(f"EMAIL_FROM invalid: {exc}")
        add_check("EMAIL_FROM", "FAIL", True, str(exc), value_preview=email_from_raw)

    from_name = (cfg.EMAIL_FROM_NAME or "").strip()
    if not from_name:
        errors.append("EMAIL_FROM_NAME cannot be empty.")
        add_check("EMAIL_FROM_NAME", "FAIL", False, "Empty display name", value_preview=from_name)
    else:
        add_check("EMAIL_FROM_NAME", "PASS", False, "Valid display name", value_preview=from_name)

    reply_raw = (cfg.EMAIL_REPLY_TO or "").strip()
    try:
        if not reply_raw:
            raise ValueError("EMAIL_REPLY_TO must be configured in production (recommended: support@sitesecura.com)")
        _, parsed_reply = parseaddr(reply_raw)
        reply_addr = (parsed_reply or reply_raw).strip().lower()
        if any(bad in reply_addr for bad in ("example.com", "localhost", "resend.dev")):
            raise ValueError(f"Disallowed domain in EMAIL_REPLY_TO ({reply_addr})")
        validate_email(reply_addr, check_deliverability=False)
        add_check("EMAIL_REPLY_TO", "PASS", True, "Valid Reply-To address", value_preview=reply_addr)
    except (EmailNotValidError, ValueError) as exc:
        errors.append(f"EMAIL_REPLY_TO invalid: {exc}")
        add_check("EMAIL_REPLY_TO", "FAIL", True, str(exc), value_preview=reply_raw)

    inbox_raw = (cfg.EMAIL_SUPPORT_INBOX or "").strip()
    if not inbox_raw:
        warnings.append("EMAIL_SUPPORT_INBOX is unset; internal support/contact alerts will route to EMAIL_REPLY_TO.")
        add_check("EMAIL_SUPPORT_INBOX", "WARN", False, "Unset — falls back to EMAIL_REPLY_TO", value_preview="(fallback)")
    else:
        try:
            _, parsed_inbox = parseaddr(inbox_raw)
            inbox_addr = (parsed_inbox or inbox_raw).strip().lower()
            if any(bad in inbox_addr for bad in ("example.com", "localhost", "resend.dev")):
                raise ValueError(f"Disallowed domain in EMAIL_SUPPORT_INBOX ({inbox_addr})")
            validate_email(inbox_addr, check_deliverability=False)
            add_check("EMAIL_SUPPORT_INBOX", "PASS", False, "Valid dedicated internal support inbox", value_preview=inbox_addr)
        except (EmailNotValidError, ValueError) as exc:
            errors.append(f"EMAIL_SUPPORT_INBOX invalid: {exc}")
            add_check("EMAIL_SUPPORT_INBOX", "FAIL", False, str(exc), value_preview=inbox_raw)

    # 4. Retry and timeout bounds
    if float(cfg.EMAIL_TIMEOUT_SECONDS) <= 0:
        errors.append("EMAIL_TIMEOUT_SECONDS must be > 0.")
        add_check("EMAIL_TIMEOUT_SECONDS", "FAIL", False, "Must be > 0", value_preview=str(cfg.EMAIL_TIMEOUT_SECONDS))
    else:
        add_check("EMAIL_TIMEOUT_SECONDS", "PASS", False, "Positive timeout", value_preview=str(cfg.EMAIL_TIMEOUT_SECONDS))

    if int(cfg.EMAIL_MAX_RETRIES) < 0:
        errors.append("EMAIL_MAX_RETRIES cannot be negative.")
        add_check("EMAIL_MAX_RETRIES", "FAIL", False, "Cannot be negative", value_preview=str(cfg.EMAIL_MAX_RETRIES))
    else:
        add_check("EMAIL_MAX_RETRIES", "PASS", False, f"Max {int(cfg.EMAIL_MAX_RETRIES) + 1} total attempts", value_preview=str(cfg.EMAIL_MAX_RETRIES))

    if float(cfg.EMAIL_RETRY_BACKOFF_SECONDS) < 0:
        errors.append("EMAIL_RETRY_BACKOFF_SECONDS cannot be negative.")
        add_check("EMAIL_RETRY_BACKOFF_SECONDS", "FAIL", False, "Cannot be negative", value_preview=str(cfg.EMAIL_RETRY_BACKOFF_SECONDS))
    else:
        add_check("EMAIL_RETRY_BACKOFF_SECONDS", "PASS", False, "Exponential backoff base", value_preview=str(cfg.EMAIL_RETRY_BACKOFF_SECONDS))

    # Also invoke core production validator (surfacing only additional non-email/core findings without duplicates)
    try:
        core_warnings = cfg.validate_production_configuration()
        for w in core_warnings:
            if w not in warnings and not w.startswith("RESEND_WEBHOOK_SECRET is not configured") and not w.startswith("EMAIL_HASH_SECRET is not set"):
                warnings.append(w)
    except ValueError as exc:
        for line in str(exc).splitlines():
            clean = line.lstrip("- ").strip()
            if not clean or clean.startswith("CRITICAL"):
                continue
            prefix = clean.split(" ", 1)[0]
            already_covered = any(existing.startswith(prefix) for existing in errors)
            if not already_covered:
                errors.append(clean)

    return {
        "ok": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only production transactional email configuration validator for SiteSecura."
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=None,
        help="Optional path to an environment file to validate (e.g. .env.production).",
    )
    parser.add_argument(
        "--format",
        choices=("text", "json"),
        default="text",
        help="Output format (default: text).",
    )
    args = parser.parse_args(argv)

    env_path: Optional[Path] = args.env_file
    if env_path is not None and not env_path.is_file():
        print(f"[ERROR] Environment file not found: {env_path}", file=sys.stderr)
        return 2

    cfg = load_isolated_settings(env_path)
    report = validate_email_production_settings(cfg)

    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        source_label = str(env_path) if env_path is not None else "active Settings/environment"
        print(f"=== SiteSecura Production Email Configuration Check ({source_label}) ===")
        for chk in report["checks"]:
            services = ", ".join(chk["services"])
            val_display = chk["value"] or "-"
            print(f"[{chk['status']:4s}] {chk['name']:28s} | {val_display:34s} | services=[{services}] | {chk['detail']}")
        if report["warnings"]:
            print("\nWarnings:")
            for w in report["warnings"]:
                print(f"  - {w}")
        if report["errors"]:
            print("\nBlocking Errors:")
            for e in report["errors"]:
                print(f"  - {e}")
        verdict = "PASS" if report["ok"] else "FAIL"
        print(f"\nVERDICT: {verdict} (errors={report['error_count']}, warnings={report['warning_count']})")

    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
