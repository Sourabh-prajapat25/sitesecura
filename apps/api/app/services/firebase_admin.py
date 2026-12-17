"""
Scanly API - Firebase Admin SDK Service
Centralized singleton initialization for Firebase Admin SDK.
Supports explicit service account JSON/file credentials, inline service account credentials,
Google Application Default Credentials (when actually present), and strict project verification.
"""
import json
import logging
import os
from pathlib import Path
import threading
from typing import Optional, Dict, Any
import firebase_admin
from firebase_admin import auth as firebase_auth, credentials
import google.auth
from google.auth.exceptions import DefaultCredentialsError
from app.core.config import _API_ROOT_DIR, _REPO_ROOT_DIR, settings

logger = logging.getLogger(__name__)

_init_lock = threading.Lock()
_firebase_app: Optional[firebase_admin.App] = None


class FirebaseConfigurationError(RuntimeError):
    """Raised when Firebase Admin SDK credentials or project configuration are missing or invalid."""


def reset_firebase_app_state() -> None:
    """Resets cached Firebase Admin singleton state cleanly (used in tests and config reloads)."""
    global _firebase_app
    with _init_lock:
        _firebase_app = None
        for app_name in list(firebase_admin._apps.keys()):
            try:
                firebase_admin.delete_app(firebase_admin._apps[app_name])
            except Exception:
                firebase_admin._apps.pop(app_name, None)


def _resolve_credentials_file_path(raw_path: str) -> Optional[Path]:
    """Resolves absolute or relative Firebase credential paths against CWD, API root, and repo root."""
    cleaned = raw_path.strip()
    if not cleaned:
        return None
    candidate = Path(cleaned)
    if candidate.is_absolute():
        return candidate if candidate.is_file() else None

    for base_dir in (Path.cwd(), _API_ROOT_DIR, _REPO_ROOT_DIR):
        resolved = (base_dir / candidate).resolve()
        if resolved.is_file():
            return resolved
    return None


def _load_and_validate_service_account_json(file_path: Path, expected_project_id: str) -> Dict[str, Any]:
    """Loads and validates a Firebase service account JSON file against the configured project ID."""
    try:
        raw_text = file_path.read_text(encoding="utf-8")
        cert_data = json.loads(raw_text)
    except Exception as exc:
        raise FirebaseConfigurationError(
            f"Unable to read or parse Firebase service account file at '{file_path}': {type(exc).__name__}"
        ) from exc

    if not isinstance(cert_data, dict):
        raise FirebaseConfigurationError("Firebase service account file must contain a JSON object.")

    if cert_data.get("type") != "service_account":
        raise FirebaseConfigurationError("Firebase credentials file must be a Google 'service_account' key.")

    for required_key in ("private_key", "client_email"):
        val = cert_data.get(required_key)
        if not isinstance(val, str) or not val.strip():
            raise FirebaseConfigurationError(
                f"Firebase service account JSON is missing required non-empty field '{required_key}'."
            )

    file_project_id = str(cert_data.get("project_id") or "").strip()
    if expected_project_id and file_project_id and file_project_id != expected_project_id:
        raise FirebaseConfigurationError(
            f"Firebase project_id mismatch: service account belongs to '{file_project_id}', "
            f"but FIREBASE_PROJECT_ID is '{expected_project_id}'."
        )
    return cert_data


def _get_configured_credential_path() -> Optional[str]:
    for candidate in (
        getattr(settings, "FIREBASE_SERVICE_ACCOUNT_PATH", None),
        settings.FIREBASE_CREDENTIALS_PATH,
        settings.GOOGLE_APPLICATION_CREDENTIALS,
        os.environ.get("FIREBASE_SERVICE_ACCOUNT_PATH"),
        os.environ.get("FIREBASE_CREDENTIALS_PATH"),
        os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"),
    ):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()
    return None


def get_firebase_app() -> firebase_admin.App:
    """
    Returns the initialized Firebase Admin App singleton, initializing it once if needed.
    Fails closed with FirebaseConfigurationError when credentials or project settings are invalid.
    """
    global _firebase_app
    if _firebase_app is not None:
        return _firebase_app

    with _init_lock:
        if _firebase_app is not None:
            return _firebase_app

        # Check if default app is already registered in firebase_admin
        if firebase_admin._apps and "[DEFAULT]" in firebase_admin._apps:
            _firebase_app = firebase_admin.get_app()
            return _firebase_app

        project_id = (settings.FIREBASE_PROJECT_ID or "").strip()
        if not project_id:
            raise FirebaseConfigurationError("FIREBASE_PROJECT_ID must be configured.")

        # 1. Explicit Inline Service Account Credentials (from env variables)
        has_email = bool(settings.FIREBASE_CLIENT_EMAIL and settings.FIREBASE_CLIENT_EMAIL.strip())
        has_key = bool(settings.FIREBASE_PRIVATE_KEY and settings.FIREBASE_PRIVATE_KEY.strip())
        if has_email or has_key:
            if not (has_email and has_key):
                raise FirebaseConfigurationError(
                    "Incomplete Firebase inline credentials: both FIREBASE_CLIENT_EMAIL and FIREBASE_PRIVATE_KEY are required."
                )
            private_key = settings.FIREBASE_PRIVATE_KEY.replace("\\n", "\n")
            try:
                cred = credentials.Certificate({
                    "type": "service_account",
                    "project_id": project_id,
                    "private_key": private_key,
                    "client_email": settings.FIREBASE_CLIENT_EMAIL.strip(),
                    "token_uri": "https://oauth2.googleapis.com/token",
                })
                _firebase_app = firebase_admin.initialize_app(cred, {"projectId": project_id})
                logger.info(f"Firebase Admin initialized with inline service account for project '{project_id}'.")
                return _firebase_app
            except Exception as exc:
                raise FirebaseConfigurationError(
                    f"Failed to initialize Firebase Admin from inline credentials: {type(exc).__name__}"
                ) from exc

        # 2. Explicit Service Account JSON File Path
        configured_path = _get_configured_credential_path()
        if configured_path:
            resolved_path = _resolve_credentials_file_path(configured_path)
            if resolved_path is None:
                raise FirebaseConfigurationError(
                    f"Configured Firebase service account file was not found: '{configured_path}'. "
                    "Set FIREBASE_SERVICE_ACCOUNT_PATH, FIREBASE_CREDENTIALS_PATH, or GOOGLE_APPLICATION_CREDENTIALS to a valid JSON key."
                )
            cert_data = _load_and_validate_service_account_json(resolved_path, project_id)
            try:
                cred = credentials.Certificate(cert_data)
                _firebase_app = firebase_admin.initialize_app(cred, {"projectId": project_id})
                logger.info(
                    f"Firebase Admin initialized with credentials file '{resolved_path.name}' for project '{project_id}'."
                )
                return _firebase_app
            except FirebaseConfigurationError:
                raise
            except Exception as exc:
                raise FirebaseConfigurationError(
                    f"Failed to initialize Firebase Admin with credentials file '{resolved_path.name}': {type(exc).__name__}"
                ) from exc

        # 3. Application Default Credentials (only when actually available on host/runtime)
        try:
            google.auth.default()
        except DefaultCredentialsError as exc:
            raise FirebaseConfigurationError(
                "Firebase Admin credentials are not configured: no inline service account, "
                "credential file path, or Application Default Credentials were found."
            ) from exc

        try:
            _firebase_app = firebase_admin.initialize_app(options={"projectId": project_id})
            logger.info(f"Firebase Admin initialized via Application Default Credentials for project '{project_id}'.")
            return _firebase_app
        except Exception as exc:
            raise FirebaseConfigurationError(
                f"Failed to initialize Firebase Admin with Application Default Credentials: {type(exc).__name__}"
            ) from exc


def verify_firebase_token_payload(token: str) -> Dict[str, Any]:
    """Verifies a Firebase ID token against the configured Firebase project."""
    app = get_firebase_app()
    try:
        return firebase_auth.verify_id_token(token, app=app, check_revoked=False)
    except DefaultCredentialsError as exc:
        raise FirebaseConfigurationError(
            "Firebase Admin runtime failed due to missing Google Application Default Credentials."
        ) from exc
