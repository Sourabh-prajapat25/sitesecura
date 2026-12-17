"""
SiteSecura - Configurable Email Service Provider Interface & Models
Defines normalized email messages, delivery results, and the EmailProvider protocol.
"""
import json
import re
from abc import ABC, abstractmethod
from email.utils import parseaddr
from typing import Optional, Dict, Any, List
from email_validator import validate_email, EmailNotValidError
from pydantic import BaseModel, Field, field_validator


_CRLF_OR_NULL_RE = re.compile(r"[\r\n\x00]")
_HEADER_NAME_RE = re.compile(r"^[A-Za-z0-9-]+$")
_TAG_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{1,256}$")
_EMAIL_IN_TEXT_RE = re.compile(r"[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9-.]+")

MAX_EMAIL_ADDRESS_LENGTH = 254
MAX_DISPLAY_NAME_LENGTH = 128
MAX_SUBJECT_LENGTH = 255
MAX_IDEMPOTENCY_KEY_LENGTH = 256
MAX_HEADERS_COUNT = 20
MAX_HEADER_NAME_LENGTH = 128
MAX_HEADER_VALUE_LENGTH = 1000
MAX_TAGS_COUNT = 10
MAX_TEXT_BODY_CHARS = 1_000_000
MAX_HTML_BODY_CHARS = 2_000_000
MAX_METADATA_KEYS = 50
MAX_METADATA_JSON_BYTES = 65_536
MAX_TEMPLATE_ID_LENGTH = 64


def redact_email_address(email: Optional[str]) -> str:
    """Masks an email address for safe structured logging (no full PII leakage)."""
    clean = (email or "").strip()
    if "@" not in clean:
        return "[REDACTED_EMAIL]"
    local, domain = clean.split("@", 1)
    if len(local) <= 1:
        masked_local = "*"
    else:
        masked_local = f"{local[0]}***"
    return f"{masked_local}@{domain.lower()}"


def _ensure_no_crlf(value: str, label: str) -> None:
    if _CRLF_OR_NULL_RE.search(value):
        raise ValueError(
            f"{label} contains prohibited newline or carriage return characters."
        )


def _validate_single_address(raw: str, label: str) -> str:
    clean = (raw or "").strip()
    _ensure_no_crlf(clean, label)
    if len(clean) > MAX_EMAIL_ADDRESS_LENGTH:
        raise ValueError(f"Invalid {label.lower()} format: exceeds {MAX_EMAIL_ADDRESS_LENGTH} characters.")
    try:
        info = validate_email(clean, check_deliverability=False)
        return info.normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError(f"Invalid {label.lower()} format: '{clean}'") from exc


class EmailMessage(BaseModel):
    """Normalized email message payload accepted by all delivery providers."""
    to: str
    subject: str
    text_body: str
    html_body: Optional[str] = None
    from_email: Optional[str] = None
    from_name: Optional[str] = None
    reply_to: Optional[str] = None
    headers: Optional[Dict[str, str]] = None
    tags: Optional[List[Dict[str, str]]] = None
    metadata: Optional[Dict[str, Any]] = None
    idempotency_key: Optional[str] = None
    template_id: Optional[str] = None

    @field_validator("to")
    @classmethod
    def validate_recipient(cls, v: str) -> str:
        raw = (v or "").strip()
        if not raw:
            raise ValueError("Recipient email address cannot be empty.")
        _ensure_no_crlf(raw, "Recipient email")
        if len(raw) > MAX_EMAIL_ADDRESS_LENGTH:
            raise ValueError(f"Invalid recipient email format: '{raw[:64]}...'")
        try:
            info = validate_email(raw, check_deliverability=False)
            return info.normalized.lower()
        except EmailNotValidError as exc:
            raise ValueError(f"Invalid recipient email format: '{raw.lower()}'") from exc

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, v: str) -> str:
        raw = (v or "").strip()
        if not raw:
            raise ValueError("Email subject cannot be empty.")
        _ensure_no_crlf(raw, "Email subject")
        if len(raw) > MAX_SUBJECT_LENGTH:
            raise ValueError(f"Email subject exceeds maximum length of {MAX_SUBJECT_LENGTH} characters.")
        return raw

    @field_validator("reply_to")
    @classmethod
    def validate_reply_to(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip()
        if not clean:
            return None
        return _validate_single_address(clean, "Reply-to email")

    @field_validator("from_email")
    @classmethod
    def validate_from_email(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip()
        if not clean:
            return None
        _ensure_no_crlf(clean, "Sender email")
        if len(clean) > MAX_EMAIL_ADDRESS_LENGTH + MAX_DISPLAY_NAME_LENGTH + 4:
            raise ValueError("Sender email exceeds maximum allowed length.")
        if "<" in clean or ">" in clean:
            display_name, parsed_addr = parseaddr(clean)
            if not parsed_addr:
                raise ValueError(f"Invalid sender email format: '{clean}'")
            _validate_single_address(parsed_addr, "Sender email")
            if display_name:
                _ensure_no_crlf(display_name, "Sender name")
            return clean
        return _validate_single_address(clean, "Sender email")

    @field_validator("from_name")
    @classmethod
    def validate_from_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip()
        if not clean:
            return None
        _ensure_no_crlf(clean, "Sender name")
        if len(clean) > MAX_DISPLAY_NAME_LENGTH:
            raise ValueError(f"Sender name exceeds maximum length of {MAX_DISPLAY_NAME_LENGTH} characters.")
        return clean

    @field_validator("headers")
    @classmethod
    def validate_headers(cls, v: Optional[Dict[str, str]]) -> Optional[Dict[str, str]]:
        if v is None:
            return None
        if len(v) > MAX_HEADERS_COUNT:
            raise ValueError(f"Too many custom headers (max {MAX_HEADERS_COUNT}).")
        sanitized: Dict[str, str] = {}
        for k, val in v.items():
            if not isinstance(k, str) or not isinstance(val, str):
                raise ValueError("Custom header names and values must be strings.")
            _ensure_no_crlf(k, "Header name")
            _ensure_no_crlf(val, "Header value")
            key_clean = k.strip()
            val_clean = val.strip()
            if not key_clean or len(key_clean) > MAX_HEADER_NAME_LENGTH or not _HEADER_NAME_RE.match(key_clean):
                raise ValueError(f"Invalid custom header name: '{key_clean[:32]}'")
            if len(val_clean) > MAX_HEADER_VALUE_LENGTH:
                raise ValueError(f"Custom header '{key_clean}' exceeds maximum length of {MAX_HEADER_VALUE_LENGTH}.")
            sanitized[key_clean] = val_clean
        return sanitized

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, v: Optional[List[Dict[str, str]]]) -> Optional[List[Dict[str, str]]]:
        if v is None:
            return None
        if len(v) > MAX_TAGS_COUNT:
            raise ValueError(f"Too many email tags (max {MAX_TAGS_COUNT}).")
        sanitized: List[Dict[str, str]] = []
        for item in v:
            if not isinstance(item, dict) or "name" not in item:
                raise ValueError("Each tag must be a dict containing a 'name' field.")
            raw_name = str(item.get("name") or "").strip()
            if not _TAG_TOKEN_RE.match(raw_name):
                raise ValueError(
                    "Tag name must contain only ASCII letters, numbers, underscores, or dashes (1-256 chars)."
                )
            tag_entry: Dict[str, str] = {"name": raw_name}
            if "value" in item and item["value"] is not None:
                raw_val = str(item["value"]).strip()
                if _EMAIL_IN_TEXT_RE.search(raw_val):
                    raise ValueError("Email tags must not contain email PII.")
                if not _TAG_TOKEN_RE.match(raw_val):
                    raise ValueError(
                        "Tag value must contain only ASCII letters, numbers, underscores, or dashes (1-256 chars)."
                    )
                tag_entry["value"] = raw_val
            sanitized.append(tag_entry)
        return sanitized

    @field_validator("idempotency_key")
    @classmethod
    def validate_idempotency_key(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        _ensure_no_crlf(v, "Idempotency key")
        clean = v.strip()
        if not clean:
            raise ValueError("Idempotency key cannot be empty or whitespace-only when provided.")
        if any(ord(ch) < 32 or ord(ch) == 127 for ch in clean):
            raise ValueError("Idempotency key contains prohibited control characters.")
        if len(clean) > MAX_IDEMPOTENCY_KEY_LENGTH:
            raise ValueError(
                f"Idempotency key exceeds maximum length of {MAX_IDEMPOTENCY_KEY_LENGTH} characters."
            )
        return clean

    @field_validator("text_body")
    @classmethod
    def validate_text_body(cls, v: str) -> str:
        if v is None:
            raise ValueError("Email text_body cannot be None.")
        if len(v) > MAX_TEXT_BODY_CHARS:
            raise ValueError(f"Email text_body exceeds maximum length of {MAX_TEXT_BODY_CHARS} characters.")
        return v

    @field_validator("html_body")
    @classmethod
    def validate_html_body(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if len(v) > MAX_HTML_BODY_CHARS:
            raise ValueError(f"Email html_body exceeds maximum length of {MAX_HTML_BODY_CHARS} characters.")
        return v

    @field_validator("metadata")
    @classmethod
    def validate_metadata(cls, v: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if v is None:
            return None
        if len(v) > MAX_METADATA_KEYS:
            raise ValueError(f"Email metadata exceeds maximum of {MAX_METADATA_KEYS} keys.")
        try:
            serialized = json.dumps(v, default=str)
        except Exception as exc:
            raise ValueError("Email metadata must be JSON-serializable.") from exc
        if len(serialized.encode("utf-8")) > MAX_METADATA_JSON_BYTES:
            raise ValueError(f"Email metadata exceeds maximum serialized size of {MAX_METADATA_JSON_BYTES} bytes.")
        return v

    @field_validator("template_id")
    @classmethod
    def validate_template_id(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        _ensure_no_crlf(v, "Template ID")
        clean = v.strip()
        if len(clean) > MAX_TEMPLATE_ID_LENGTH:
            raise ValueError(f"Template ID exceeds maximum length of {MAX_TEMPLATE_ID_LENGTH} characters.")
        return clean or None


class EmailDeliveryResult(BaseModel):
    """Normalized outcome returned by email providers."""
    success: bool
    provider: str
    provider_message_id: Optional[str] = None
    status: str = Field(..., description="queued | provider_accepted | delivered | bounced | failed | dropped | captured")
    error_message: Optional[str] = None
    error_code: Optional[str] = None
    is_transient: bool = False
    attempts: int = 1
    latency_ms: Optional[int] = None
    idempotency_key: Optional[str] = None


class EmailProvider(ABC):
    """Abstract base protocol for all email delivery adapters."""

    @abstractmethod
    def send(self, message: EmailMessage) -> EmailDeliveryResult:
        """Synchronously deliver, queue, or capture an email message."""
        pass

    @abstractmethod
    def health_check(self) -> Dict[str, Any]:
        """Perform a provider configuration and readiness check."""
        pass
