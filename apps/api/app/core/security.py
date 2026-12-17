"""
Scanly API - Authentication & Security Module
Verifies Firebase ID tokens and provides FastAPI authentication dependencies.
Supports local development and automated testing via dev tokens in non-production environments.
"""
import logging
from typing import Optional, Dict, Any
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from firebase_admin import auth as fb_auth
from app.core.config import settings
from app.services import firebase_admin as firebase_admin_service
from app.services.firebase_admin import FirebaseConfigurationError

logger = logging.getLogger(__name__)

security_scheme = HTTPBearer(auto_error=False, description="Firebase JWT ID Token")


def verify_firebase_id_token(token: str) -> Dict[str, Any]:
    """
    Verifies Firebase JWT ID token using the Firebase Admin SDK.
    In development/testing environments, supports test tokens for automated test suites.
    In production, strictly verifies cryptographic signature against Firebase public keys.
    """
    if not token or not isinstance(token, str) or not token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "AUTHENTICATION_REQUIRED", "message": "Valid authentication is required."}},
            headers={"WWW-Authenticate": "Bearer"},
        )

    clean_token = token.strip()

    # Development / Testing Mock Token Support (Disabled in production and staging)
    if settings.ENVIRONMENT.strip().lower() not in ("production", "prod", "staging") and (clean_token.startswith("dev-token-") or clean_token.startswith("test-token-")):
        parts = clean_token.split("-")
        uid = parts[2] if len(parts) > 2 else "dev_user_123"
        role = parts[3] if len(parts) > 3 else "free"
        email = f"{uid}@example.com"
        return {
            "uid": uid,
            "email": email,
            "name": f"User {uid}",
            "email_verified": True,
            "role": role,
            "auth_time": 1700000000,
        }

    try:
        decoded_token = firebase_admin_service.verify_firebase_token_payload(clean_token)
        # Normalize fields
        uid = decoded_token.get("uid") or decoded_token.get("user_id") or decoded_token.get("sub")
        if not uid:
            raise ValueError("Decoded token is missing uid claim.")

        token_aud = decoded_token.get("aud")
        expected_project = (settings.FIREBASE_PROJECT_ID or "").strip()
        if token_aud and expected_project and str(token_aud).strip() != expected_project:
            raise ValueError(
                f"Token audience '{token_aud}' does not match configured project '{expected_project}'."
            )

        email = decoded_token.get("email") or f"{uid}@scanly.io"
        name = decoded_token.get("name") or decoded_token.get("display_name") or email.split("@")[0]
        email_verified = decoded_token.get("email_verified", False)

        return {
            "uid": uid,
            "email": email,
            "name": name,
            "email_verified": email_verified,
            "firebase_claims": decoded_token,
        }
    except HTTPException:
        raise
    except FirebaseConfigurationError as e:
        logger.error(
            f"Firebase Admin configuration error [configured_project={settings.FIREBASE_PROJECT_ID}]: {type(e).__name__} - {str(e)}"
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": {
                    "code": "FIREBASE_NOT_CONFIGURED",
                    "message": "Authentication verification is temporarily unavailable due to server configuration.",
                }
            },
        )
    except fb_auth.ExpiredIdTokenError as e:
        logger.warning(
            f"Firebase token expired [configured_project={settings.FIREBASE_PROJECT_ID}]: {type(e).__name__}"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "INVALID_AUTH_TOKEN", "message": "Authentication token has expired. Please sign in again."}},
            headers={"WWW-Authenticate": "Bearer"},
        )
    except fb_auth.RevokedIdTokenError as e:
        logger.warning(
            f"Firebase token revoked [configured_project={settings.FIREBASE_PROJECT_ID}]: {type(e).__name__}"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "INVALID_AUTH_TOKEN", "message": "Authentication token has been revoked."}},
            headers={"WWW-Authenticate": "Bearer"},
        )
    except Exception as e:
        # Safe diagnostic logging without exposing token secrets
        error_type = type(e).__name__
        logger.warning(
            f"Firebase token verification failed [configured_project={settings.FIREBASE_PROJECT_ID}]: {error_type} - {str(e)}"
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "INVALID_AUTH_TOKEN", "message": "Invalid or expired authentication token."}},
            headers={"WWW-Authenticate": "Bearer"},
        )


def _extract_bearer_token(
    credentials: Optional[HTTPAuthorizationCredentials],
    authorization: Optional[str],
) -> Optional[str]:
    """
    Extracts a Bearer credential cleanly from HTTPAuthorizationCredentials or raw header.
    Rejects empty Bearer values, whitespace-only tokens, and non-Bearer schemes safely
    while preserving iterative Swagger UI 'Bearer Bearer <token>' stripping.
    """
    if credentials and credentials.credentials:
        token = credentials.credentials.strip()
    elif authorization and isinstance(authorization, str):
        trimmed = authorization.strip()
        if not trimmed:
            return None
        if " " in trimmed or "\t" in trimmed:
            scheme = trimmed.split(None, 1)[0].lower()
            if scheme != "bearer":
                return None
        token = trimmed
    else:
        return None

    while True:
        lowered = token.lower()
        if lowered == "bearer":
            return None
        if lowered.startswith("bearer ") or lowered.startswith("bearer\t"):
            token = token[6:].strip()
            if not token:
                return None
        else:
            break

    return token or None


async def get_current_user_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    authorization: Optional[str] = Header(None, alias="Authorization"),
) -> Dict[str, Any]:
    """
    FastAPI Dependency: extracts and verifies Authorization: Bearer <Firebase ID token>.
    Returns normalized token context { uid, email, name, email_verified, ... }.
    Supports standard Bearer authentication, Swagger UI OpenAPI bearer scheme,
    and cleanly handles redundant/duplicate 'Bearer Bearer' prefixes.
    """
    token = _extract_bearer_token(credentials, authorization)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "AUTHENTICATION_REQUIRED", "message": "Valid authentication is required."}},
            headers={"WWW-Authenticate": "Bearer"},
        )

    return verify_firebase_id_token(token)


async def get_optional_user_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    authorization: Optional[str] = Header(None, alias="Authorization"),
) -> Optional[Dict[str, Any]]:
    """
    FastAPI Dependency: extracts and verifies Bearer token if provided.
    Returns None for anonymous requests without raising 401.
    """
    token = _extract_bearer_token(credentials, authorization)
    if not token:
        return None

    try:
        return verify_firebase_id_token(token)
    except HTTPException:
        return None
