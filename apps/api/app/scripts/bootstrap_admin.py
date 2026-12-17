"""
SiteSecura Local Admin Bootstrap CLI (Phase 1K)
Safely promotes an existing, verified local/development user to User.role='admin'
after checking environment isolation, Firebase UID alignment, duplicate-free DB state,
and recording an immutable AuditLog entry inside a transaction.

Usage (from apps/api or with PYTHONPATH set):
    python -m app.scripts.bootstrap_admin --email prajapatsourabh2525@gmail.com --environment development --yes
"""
import argparse
from dataclasses import dataclass
import sys
from typing import Callable, Optional
from urllib.parse import urlparse
from firebase_admin import auth as fb_auth
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SyncSessionLocal
from app.models.alert import AuditLog
from app.models.user import User
from app.services.firebase_admin import get_firebase_app

ALLOWED_BOOTSTRAP_ENVIRONMENTS = frozenset({"development", "dev", "local", "test", "testing"})
ALLOWED_LOCAL_DB_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "scanly-postgres", "postgres", ""})


class AdminBootstrapError(RuntimeError):
    """Raised when admin promotion preconditions fail safely."""


@dataclass
class AdminPromotionResult:
    user_id: str
    email: str
    firebase_uid: str
    previous_role: str
    new_role: str
    changed: bool
    database_target: str
    rollback_sql: str


def _default_firebase_lookup(email: str) -> tuple[str, bool, bool]:
    """Returns (uid, email_verified, disabled) for a Firebase Auth user by email."""
    fb_app = get_firebase_app()
    record = fb_auth.get_user_by_email(email, app=fb_app)
    return record.uid, bool(record.email_verified), bool(record.disabled)


def validate_local_bootstrap_environment(environment_arg: str, db_url: str) -> str:
    """Rejects production/staging targets and remote database hosts before touching any DB row."""
    arg_env = (environment_arg or "").strip().lower()
    cfg_env = (settings.ENVIRONMENT or "").strip().lower()

    if arg_env not in ALLOWED_BOOTSTRAP_ENVIRONMENTS:
        raise AdminBootstrapError(
            f"Refusing admin bootstrap for environment '{environment_arg}'. "
            f"Only local environments {sorted(ALLOWED_BOOTSTRAP_ENVIRONMENTS)} are permitted."
        )
    if cfg_env in ("production", "prod", "staging"):
        raise AdminBootstrapError(
            f"Refusing admin bootstrap because configured settings.ENVIRONMENT is '{settings.ENVIRONMENT}'."
        )

    parsed = urlparse(db_url)
    host = (parsed.hostname or "").strip().lower()
    if parsed.scheme.startswith("sqlite"):
        return f"sqlite://{parsed.path}"

    if host not in ALLOWED_LOCAL_DB_HOSTS:
        raise AdminBootstrapError(
            f"Refusing admin bootstrap against non-local database host '{host}'. "
            "Only isolated local PostgreSQL/SQLite instances are allowed."
        )
    db_name = (parsed.path or "").lstrip("/") or "<default>"
    return f"{parsed.scheme}://{host}:{parsed.port or 5432}/{db_name}"


def promote_user_to_admin(
    db: Session,
    *,
    email: str,
    expected_firebase_uid: Optional[str] = None,
    environment: str = "development",
    db_url: Optional[str] = None,
    dry_run: bool = False,
    firebase_lookup_fn: Optional[Callable[[str], tuple[str, bool, bool]]] = None,
) -> AdminPromotionResult:
    """Validates ownership, verifies Firebase UID match, and promotes user.role -> 'admin' transactionally."""
    resolved_db_url = db_url if db_url is not None else settings.DATABASE_URL_SYNC
    target_desc = validate_local_bootstrap_environment(environment, resolved_db_url)

    normalized_email = (email or "").strip().lower()
    if not normalized_email or "@" not in normalized_email:
        raise AdminBootstrapError("A valid user email address is required.")

    lookup = firebase_lookup_fn or _default_firebase_lookup
    try:
        fb_uid, fb_verified, fb_disabled = lookup(normalized_email)
    except Exception as exc:
        raise AdminBootstrapError(
            f"Failed to verify email '{normalized_email}' in Firebase Auth: {type(exc).__name__} - {exc}"
        ) from exc

    if not fb_uid:
        raise AdminBootstrapError(f"Firebase user for '{normalized_email}' returned no UID.")
    if fb_disabled:
        raise AdminBootstrapError(f"Firebase account '{normalized_email}' (uid={fb_uid}) is disabled.")
    if not fb_verified:
        raise AdminBootstrapError(f"Firebase account '{normalized_email}' (uid={fb_uid}) is not email-verified.")
    if expected_firebase_uid and fb_uid != expected_firebase_uid.strip():
        raise AdminBootstrapError(
            f"Firebase UID mismatch: expected '{expected_firebase_uid}', got '{fb_uid}'."
        )

    matches = db.execute(
        select(User).where(func.lower(User.email) == normalized_email)
    ).scalars().all()

    if len(matches) == 0:
        raise AdminBootstrapError(
            f"No database user record found for email '{normalized_email}'. Sign in once or run /api/v1/auth/sync first."
        )
    if len(matches) > 1:
        raise AdminBootstrapError(
            f"Found {len(matches)} duplicate database user rows for '{normalized_email}'; resolve duplicates before promoting."
        )

    user = matches[0]
    if not user.is_active:
        raise AdminBootstrapError(f"Database user id={user.id} is inactive (is_active=False).")
    if not user.firebase_uid or user.firebase_uid != fb_uid:
        raise AdminBootstrapError(
            f"Database user firebase_uid mismatch: DB has '{user.firebase_uid}', Firebase has '{fb_uid}'."
        )

    previous_role = user.role
    rollback_sql = f"UPDATE users SET role = '{previous_role}' WHERE id = '{user.id}';"

    if previous_role == "admin":
        return AdminPromotionResult(
            user_id=str(user.id),
            email=user.email,
            firebase_uid=user.firebase_uid,
            previous_role=previous_role,
            new_role="admin",
            changed=False,
            database_target=target_desc,
            rollback_sql=rollback_sql,
        )

    if dry_run:
        return AdminPromotionResult(
            user_id=str(user.id),
            email=user.email,
            firebase_uid=user.firebase_uid,
            previous_role=previous_role,
            new_role="admin",
            changed=True,
            database_target=target_desc,
            rollback_sql=rollback_sql,
        )

    user.role = "admin"
    audit_entry = AuditLog(
        user_id=user.id,
        organization_id=user.organization_id,
        action="ADMIN_ROLE_PROMOTED",
        entity_type="USER",
        entity_id=str(user.id),
        metadata_json={
            "email": user.email,
            "firebase_uid": user.firebase_uid,
            "previous_role": previous_role,
            "new_role": "admin",
            "environment": environment.strip().lower(),
            "source": "cli_bootstrap_admin",
        },
        ip_address="127.0.0.1",
    )
    db.add(audit_entry)
    db.commit()

    return AdminPromotionResult(
        user_id=str(user.id),
        email=user.email,
        firebase_uid=user.firebase_uid,
        previous_role=previous_role,
        new_role="admin",
        changed=True,
        database_target=target_desc,
        rollback_sql=rollback_sql,
    )


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="SiteSecura local-only admin account bootstrap CLI")
    parser.add_argument("--email", required=True, help="Verified Firebase & DB user email to promote")
    parser.add_argument("--firebase-uid", default=None, help="Optional expected Firebase UID to assert exact match")
    parser.add_argument("--environment", default="development", help="Target environment (must be local/development/test)")
    parser.add_argument("--dry-run", action="store_true", help="Inspect and verify without writing changes")
    parser.add_argument("--yes", action="store_true", help="Confirm promotion non-interactively")
    args = parser.parse_args(argv)

    with SyncSessionLocal() as db:
        try:
            # First run dry-run inspection so operator sees exact BEFORE/AFTER details before writing
            preview = promote_user_to_admin(
                db,
                email=args.email,
                expected_firebase_uid=args.firebase_uid,
                environment=args.environment,
                dry_run=True,
            )
        except AdminBootstrapError as exc:
            print(f"[BLOCKED] {exc}", file=sys.stderr)
            return 1

        print(f"Database Target : {preview.database_target}")
        print(f"User ID         : {preview.user_id}")
        print(f"Email           : {preview.email}")
        print(f"Firebase UID    : {preview.firebase_uid}")
        print(f"Role (BEFORE)   : {preview.previous_role}")
        print(f"Role (AFTER)    : {preview.new_role}")
        print(f"Rollback SQL    : {preview.rollback_sql}")

        if not preview.changed:
            print("No change needed: user already holds role='admin'.")
            return 0

        if args.dry_run:
            print("Dry-run complete: no database changes were committed.")
            return 0

        if not args.yes:
            if not sys.stdin.isatty():
                print("[BLOCKED] Re-run with --yes or type CONFIRM interactively.", file=sys.stderr)
                return 2
            reply = input("Type CONFIRM to promote this local user to admin: ").strip()
            if reply != "CONFIRM":
                print("Cancelled.")
                return 2

        try:
            result = promote_user_to_admin(
                db,
                email=args.email,
                expected_firebase_uid=args.firebase_uid,
                environment=args.environment,
                dry_run=False,
            )
            print(f"PROMOTED: {result.email} role '{result.previous_role}' -> '{result.new_role}' (audit logged).")
            return 0
        except Exception as exc:
            db.rollback()
            print(f"[ERROR] Failed to commit admin promotion: {exc}", file=sys.stderr)
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
