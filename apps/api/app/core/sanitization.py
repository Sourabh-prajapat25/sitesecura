"""
Shared sanitization helpers for application logs, worker diagnostics, and stored scan errors.
Ensures URLs, query parameters, fragments, credentials, tokens, emails, and secrets
are never written cleanly into persistent logs or monitoring error fields.
"""
import re
from typing import Optional

_CREDENTIAL_URL_RE = re.compile(r"://[^:@/\s]+:[^@/\s]+@")
_HTTP_URL_RE = re.compile(r"https?://[^\s\"'<>]+", re.IGNORECASE)
_SERVICE_URI_RE = re.compile(
    r"(?:postgres(?:ql)?|rediss?|amqps?|ftp)://[^\s\"'<>]+",
    re.IGNORECASE,
)
_QUERY_STRING_RE = re.compile(
    r"\?(?:[A-Za-z0-9_.-]+=[^&\s#\"'<>]+)(?:&[A-Za-z0-9_.-]+=[^&\s#\"'<>]+)*"
)
_FRAGMENT_RE = re.compile(r"(/[^\s#\"'<>]*)#[A-Za-z0-9_./=&-]+")
_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9._~+/-]+=*", re.IGNORECASE)
_SECRET_KV_RE = re.compile(
    r"\b(token|api_key|apikey|secret|password|passwd|authorization|cookie|session_id)\s*([:=])\s*[^\s,;\"']+",
    re.IGNORECASE,
)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")


def sanitize_monitoring_error(
    raw: Optional[str],
    default: str = "Scan execution failed",
    max_length: int = 400,
) -> str:
    """
    Redacts full URLs, service URIs, URL credentials, query strings, fragments,
    tokens, secret key/value pairs, and emails, then collapses whitespace and truncates.
    Preserves benign diagnostic phrases intact.
    """
    text = (raw or "").strip()
    if not text:
        return default

    # Strip full HTTP(S) URLs and service URIs BEFORE credential sub-pattern
    text = _HTTP_URL_RE.sub("[REDACTED_URL]", text)
    text = _SERVICE_URI_RE.sub("[REDACTED_URI]", text)
    text = _CREDENTIAL_URL_RE.sub("://[REDACTED]@", text)
    text = _QUERY_STRING_RE.sub("?[REDACTED_QUERY]", text)
    text = _FRAGMENT_RE.sub(r"\1#[REDACTED_FRAGMENT]", text)
    text = _BEARER_RE.sub(r"\1[REDACTED]", text)
    text = _SECRET_KV_RE.sub(r"\1\2[REDACTED]", text)
    text = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    text = " ".join(text.splitlines()).strip()

    if len(text) > max_length:
        return f"{text[:max_length - 3]}..."
    return text
