"""
SiteSecura - Partner Payout At-Rest Encryption & Masking Utilities (Phase 1G)

Security Guarantees:
- Uses vetted authenticated encryption (`cryptography.fernet.Fernet`: AES-128-CBC + HMAC-SHA256)
- Keyed strictly from dedicated `settings.PARTNER_PAYOUT_ENCRYPTION_KEY` (never SECRET_KEY)
- Fails closed (`PayoutEncryptionConfigError`) when key is missing, placeholder, or invalid
- Never stores or falls back to plaintext
- Deterministic masking helpers for UI/API/audit displays
"""
from __future__ import annotations

from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, status

from app.core.config import settings

_CIPHER_PREFIX = "v1:"
_PLACEHOLDER_MARKERS = ("placeholder", "changeme", "replace", "example", "your_", "your-")


class PayoutEncryptionConfigError(RuntimeError):
    """Raised when PARTNER_PAYOUT_ENCRYPTION_KEY is absent, invalid, or misconfigured."""


def _get_fernet() -> Fernet:
    raw_key = getattr(settings, "PARTNER_PAYOUT_ENCRYPTION_KEY", None)
    cleaned = str(raw_key).strip() if raw_key is not None else ""
    if not cleaned:
        raise PayoutEncryptionConfigError(
            "Partner payout encryption key is not configured. Sensitive payout details cannot be saved safely."
        )
    lowered = cleaned.lower()
    if any(marker in lowered for marker in _PLACEHOLDER_MARKERS):
        raise PayoutEncryptionConfigError(
            "Partner payout encryption key cannot use a placeholder value."
        )
    try:
        return Fernet(cleaned.encode("ascii"))
    except Exception as exc:
        raise PayoutEncryptionConfigError(
            "Partner payout encryption key is malformed (expected valid Fernet key)."
        ) from exc


def is_payout_encryption_configured() -> bool:
    try:
        _get_fernet()
        return True
    except PayoutEncryptionConfigError:
        return False


def _get_fernet_or_503() -> Fernet:
    """Returns configured Fernet cipher or fails closed with HTTP 503."""
    try:
        return _get_fernet()
    except PayoutEncryptionConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": {
                    "code": "PAYOUT_ENCRYPTION_NOT_CONFIGURED",
                    "message": str(exc),
                }
            },
        ) from exc


def encrypt_payout_secret(plaintext: str) -> str:
    """Encrypts a sensitive payout identifier with Fernet and prefixes with `v1:`."""
    cleaned = (plaintext or "").replace("\x00", "").strip()
    if not cleaned:
        raise ValueError("Cannot encrypt empty payout credential.")
    fernet = _get_fernet_or_503()
    token = fernet.encrypt(cleaned.encode("utf-8")).decode("ascii")
    return f"{_CIPHER_PREFIX}{token}"


def decrypt_payout_secret(ciphertext: Optional[str]) -> Optional[str]:
    """Decrypts `v1:` Fernet-encrypted payout identifier cleanly when authorized."""
    if not ciphertext:
        return None
    raw = str(ciphertext).strip()
    if not raw.startswith(_CIPHER_PREFIX):
        raise ValueError("Invalid encrypted payout payload format.")
    token = raw[len(_CIPHER_PREFIX):]
    fernet = _get_fernet_or_503()
    try:
        return fernet.decrypt(token.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to authenticate/decrypt payout payload with active key.") from exc


def mask_tail_identifier(raw: Optional[str], *, visible_tail: int = 4, bullet: str = "•") -> str:
    """Masks an account/routing/IBAN string showing only the final characters."""
    cleaned = "".join(ch for ch in (raw or "").strip() if not ch.isspace())
    if not cleaned:
        return ""
    if len(cleaned) <= visible_tail:
        return (bullet * 4) + cleaned
    prefix_len = min(10, max(4, len(cleaned) - visible_tail))
    return f"{bullet * prefix_len}{cleaned[-visible_tail:]}"


def mask_iban(raw: Optional[str]) -> str:
    """Masks an IBAN preserving country/check prefix and trailing 4 chars."""
    cleaned = "".join(ch for ch in (raw or "").strip().upper() if not ch.isspace())
    if not cleaned:
        return ""
    if len(cleaned) <= 8:
        return mask_tail_identifier(cleaned, visible_tail=4)
    return f"{cleaned[:4]}{'•' * min(12, len(cleaned) - 8)}{cleaned[-4:]}"


def mask_upi_id(raw: Optional[str]) -> str:
    """Masks a UPI ID (`s••••@bank`) preserving first character and bank handle."""
    cleaned = (raw or "").strip().lower()
    if "@" not in cleaned:
        return mask_tail_identifier(cleaned, visible_tail=4)
    local, domain = cleaned.split("@", 1)
    if not local:
        return f"••••@{domain}"
    return f"{local[0]}••••@{domain}"
