"""
Scanly API - AI Provider Abstraction & Data Models
Defines the base provider interface, normalized responses, and error categories.
"""
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List


_PROVIDER_SECRET_PATTERNS = [
    (re.compile(r"([?&](?:key|api_key|apikey|token|access_token|secret|auth|signature|sig)=)[^&\s'\"]+", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"(Bearer\s+)[A-Za-z0-9_\-\.=]{8,}", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"(x-goog-api-key['\"]?\s*[:=]\s*['\"]?)[^'\"\s,}]+", re.IGNORECASE), r"\1[REDACTED]"),
    (re.compile(r"(https?://)[^:/@\s]+:[^/@\s]+@", re.IGNORECASE), r"\1[REDACTED]@"),
    (re.compile(r"\b(?:AIza[0-9A-Za-z\-_]{12,}|gsk_[0-9A-Za-z\-_]{12,}|sk-[0-9A-Za-z\-_]{12,})\b"), "[REDACTED_KEY]"),
]


def sanitize_provider_error(raw: Any, default: str = "AI provider request failed", max_length: int = 300) -> str:
    """Scrubs URL query credentials, bearer tokens, API keys, and URL userinfo from provider errors."""
    if raw is None:
        return default
    text = str(raw).strip()
    if not text:
        return default
    for pattern, repl in _PROVIDER_SECRET_PATTERNS:
        text = pattern.sub(repl, text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_length:
        text = text[:max_length].rstrip() + "..."
    return text or default


class AIProviderException(Exception):
    """Base exception for all AI provider errors."""
    def __init__(
        self,
        message: str,
        provider: str,
        status_code: Optional[int] = None,
        *,
        retryable: bool = False,
        error_category: str = "provider_error",
        retry_after_seconds: Optional[float] = None,
    ):
        super().__init__(message)
        self.message = message
        self.provider = provider
        self.status_code = status_code
        self.retryable = retryable
        self.error_category = error_category
        self.retry_after_seconds = retry_after_seconds


class AITimeoutException(AIProviderException):
    """Raised when an AI provider request times out."""
    def __init__(
        self,
        message: str,
        provider: str,
        status_code: Optional[int] = None,
        *,
        retryable: bool = True,
        error_category: str = "timeout",
        retry_after_seconds: Optional[float] = None,
    ):
        super().__init__(
            message,
            provider,
            status_code=status_code,
            retryable=retryable,
            error_category=error_category,
            retry_after_seconds=retry_after_seconds,
        )


class AIRateLimitException(AIProviderException):
    """Raised when an AI provider rate limits the request (HTTP 429)."""
    def __init__(
        self,
        message: str,
        provider: str,
        status_code: Optional[int] = 429,
        *,
        retryable: bool = True,
        error_category: str = "rate_limit",
        retry_after_seconds: Optional[float] = None,
    ):
        super().__init__(
            message,
            provider,
            status_code=status_code,
            retryable=retryable,
            error_category=error_category,
            retry_after_seconds=retry_after_seconds,
        )


class AIUnavailableException(AIProviderException):
    """Raised when an AI provider is unreachable, unconfigured, or returns 5xx."""
    def __init__(
        self,
        message: str,
        provider: str,
        status_code: Optional[int] = None,
        *,
        retryable: bool = True,
        error_category: str = "service_unavailable",
        retry_after_seconds: Optional[float] = None,
    ):
        super().__init__(
            message,
            provider,
            status_code=status_code,
            retryable=retryable,
            error_category=error_category,
            retry_after_seconds=retry_after_seconds,
        )


class AIPermanentClientException(AIProviderException):
    """Raised for non-retryable 4xx provider errors (400, 401, 403, 404)."""
    def __init__(
        self,
        message: str,
        provider: str,
        status_code: Optional[int] = None,
        *,
        error_category: str = "client_error",
    ):
        super().__init__(
            message,
            provider,
            status_code=status_code,
            retryable=False,
            error_category=error_category,
            retry_after_seconds=None,
        )


class AIValidationException(AIProviderException):
    """Raised when an AI provider returns empty, malformed, ungrounded, or schema-invalid output."""
    def __init__(
        self,
        message: str,
        provider: str,
        status_code: Optional[int] = None,
        *,
        error_category: str = "validation_error",
    ):
        super().__init__(
            message,
            provider,
            status_code=status_code,
            retryable=False,
            error_category=error_category,
            retry_after_seconds=None,
        )


def parse_retry_after_seconds(headers: Any, max_seconds: float = 10.0) -> Optional[float]:
    """Safely parses a bounded positive numeric Retry-After header value in seconds."""
    if not headers:
        return None
    raw_val = None
    try:
        raw_val = headers.get("retry-after") or headers.get("Retry-After")
    except Exception:
        return None
    if raw_val is None:
        return None
    try:
        parsed = float(str(raw_val).strip())
        if parsed <= 0:
            return None
        return min(parsed, max(0.0, float(max_seconds)))
    except (TypeError, ValueError):
        return None


def _is_model_not_found_detail(safe_detail: str) -> bool:
    lowered = safe_detail.lower()
    return (
        "model_not_found" in lowered
        or "model_decommissioned" in lowered
        or ("does not exist" in lowered and "model" in lowered)
        or ("not found" in lowered and "model" in lowered)
    )


def classify_http_status_error(
    provider_name: str,
    provider_label: str,
    status_code: int,
    raw_body: Any,
    headers: Any = None,
    max_retry_after: float = 10.0,
) -> AIProviderException:
    """Maps upstream HTTP status codes onto explicit retryable vs permanent AI exceptions."""
    safe_detail = sanitize_provider_error(raw_body)
    if status_code == 429:
        retry_after = parse_retry_after_seconds(headers, max_seconds=max_retry_after)
        return AIRateLimitException(
            f"{provider_label} rate limit exceeded (HTTP 429): {safe_detail}",
            provider=provider_name,
            status_code=429,
            retry_after_seconds=retry_after,
        )
    if status_code == 408:
        return AITimeoutException(
            f"{provider_label} request timeout (HTTP 408): {safe_detail}",
            provider=provider_name,
            status_code=408,
            retryable=True,
        )
    if status_code >= 500:
        return AIUnavailableException(
            f"{provider_label} service unavailable (HTTP {status_code}): {safe_detail}",
            provider=provider_name,
            status_code=status_code,
            retryable=True,
            error_category="service_unavailable",
        )
    if status_code == 401:
        return AIPermanentClientException(
            f"{provider_label} authentication failed (HTTP 401): {safe_detail}",
            provider=provider_name,
            status_code=401,
            error_category="auth_error",
        )
    if status_code == 403:
        return AIPermanentClientException(
            f"{provider_label} permission denied (HTTP 403): {safe_detail}",
            provider=provider_name,
            status_code=403,
            error_category="permission_denied",
        )
    if status_code == 404:
        category = "model_not_found" if _is_model_not_found_detail(safe_detail) else "not_found"
        return AIPermanentClientException(
            f"{provider_label} endpoint or model not found (HTTP 404): {safe_detail}",
            provider=provider_name,
            status_code=404,
            error_category=category,
        )
    if status_code == 400 and _is_model_not_found_detail(safe_detail):
        return AIPermanentClientException(
            f"{provider_label} configured model unavailable (HTTP 400): {safe_detail}",
            provider=provider_name,
            status_code=400,
            error_category="model_not_found",
        )
    return AIPermanentClientException(
        f"{provider_label} client error (HTTP {status_code}): {safe_detail}",
        provider=provider_name,
        status_code=status_code,
        error_category="invalid_request",
    )


class AllProvidersFailedException(Exception):
    """Raised by the orchestrator when all providers in the fallback chain fail."""
    def __init__(self, message: str = "Security Advisor is temporarily unavailable. Your scan results remain accessible.", provider_errors: Optional[Dict[str, str]] = None):
        super().__init__(message)
        self.message = message
        self.provider_errors = provider_errors or {}


@dataclass
class AIResponse:
    """Normalized response container produced by any LLM provider."""
    content: str
    structured_data: Optional[Dict[str, Any]] = None
    provider_used: str = ""
    model_used: str = ""
    fallback_used: bool = False
    latency_ms: int = 0
    tokens_input: Optional[int] = None
    tokens_output: Optional[int] = None
    cached: bool = False


class AIProvider(ABC):
    """Abstract interface that all LLM provider adapters must implement."""

    def __init__(self, name: str, model: str, api_key: Optional[str] = None, timeout_seconds: float = 30.0):
        self.name = name
        self.model = model
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    def validate_ready(self, provider_label: Optional[str] = None) -> None:
        """Fail explicitly before HTTP dispatch when API key or model identifier is invalid."""
        label = provider_label or self.name
        if not (self.api_key and self.api_key.strip()):
            raise AIUnavailableException(
                f"{label} API key not configured for provider '{self.name}'",
                provider=self.name,
                retryable=False,
                error_category="unconfigured",
            )
        from app.core.config import is_valid_model_name

        if not is_valid_model_name(self.model):
            raise AIPermanentClientException(
                f"{label} configured model for provider '{self.name}' is empty or invalid.",
                provider=self.name,
                error_category="model_not_found",
            )

    @abstractmethod
    async def generate(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 2000,
        response_format_json: bool = True,
    ) -> AIResponse:
        """Executes a single generation request against the provider."""
        pass

    @abstractmethod
    async def health_check(self) -> bool:
        """Quick connectivity probe."""
        pass

    async def aclose(self) -> None:
        """Releases any pooled HTTP resources held by this provider."""
        return None
