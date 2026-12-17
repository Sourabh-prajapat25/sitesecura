"""
Scanly API - Gemini AI Provider
Integrates with Google Gemini REST API as a robust final fallback with JSON mode and normalized error handling.
"""
import time
import json
import logging
from typing import Optional, Dict, Any
import httpx
from app.core.config import settings
from app.services.ai.base import (
    AIProvider,
    AIResponse,
    AIProviderException,
    AITimeoutException,
    AIUnavailableException,
    AIValidationException,
    classify_http_status_error,
    sanitize_provider_error,
)
from app.services.ai.resilience import ManagedHTTPClient
from app.services.ai.validator import extract_json_object

logger = logging.getLogger(__name__)


class GeminiProvider(AIProvider):
    """Adapter for Google Gemini API."""

    def __init__(
        self,
        name: str = "gemini",
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout_seconds: float = 30.0,
        http_client: Optional[httpx.AsyncClient] = None,
    ):
        resolved_model = (settings.GEMINI_MODEL if model is None else model).strip()
        resolved_base = (base_url or settings.GEMINI_BASE_URL).rstrip("/")
        super().__init__(name=name, model=resolved_model, api_key=api_key, timeout_seconds=timeout_seconds)
        self.base_url = resolved_base
        self._http = ManagedHTTPClient(
            client_factory=lambda: httpx.AsyncClient,
            timeout_seconds=timeout_seconds,
            injected_client=http_client,
        )

    async def generate(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 2000,
        response_format_json: bool = True,
    ) -> AIResponse:
        self.validate_ready("Gemini")

        endpoint = f"{self.base_url}/models/{self.model}:generateContent"
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }

        payload: Dict[str, Any] = {
            "system_instruction": {
                "parts": [{"text": system_prompt}]
            },
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": prompt}],
                }
            ],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }

        if response_format_json:
            payload["generationConfig"]["responseMimeType"] = "application/json"

        start_time = time.monotonic()

        try:
            client = self._http.get_client()
            res = await client.post(endpoint, json=payload, headers=headers)
            latency_ms = int((time.monotonic() - start_time) * 1000)

            if res.status_code >= 400:
                raise classify_http_status_error(
                    self.name,
                    "Gemini",
                    res.status_code,
                    getattr(res, "text", ""),
                    headers=getattr(res, "headers", None),
                    max_retry_after=getattr(settings, "AI_RETRY_AFTER_MAX_SECONDS", 10.0),
                )

            data = res.json()
            candidates = data.get("candidates", [])
            if not candidates:
                raise AIProviderException(
                    "No generation candidates returned by Gemini",
                    provider=self.name,
                    retryable=False,
                    error_category="empty_candidates",
                )

            parts = candidates[0].get("content", {}).get("parts", [])
            if not parts:
                raise AIProviderException(
                    "Empty response parts from Gemini",
                    provider=self.name,
                    retryable=False,
                    error_category="empty_parts",
                )

            content = parts[0].get("text", "").strip()
            if not content:
                raise AIValidationException("Empty response text from Gemini", provider=self.name)

            usage = data.get("usageMetadata", {})
            tokens_in = usage.get("promptTokenCount")
            tokens_out = usage.get("candidatesTokenCount")

            structured = None
            if response_format_json:
                structured = extract_json_object(content, provider=self.name)

            return AIResponse(
                content=content,
                structured_data=structured,
                provider_used=self.name,
                model_used=self.model,
                fallback_used=False,
                latency_ms=latency_ms,
                tokens_input=tokens_in,
                tokens_output=tokens_out,
            )

        except httpx.TimeoutException as e:
            latency_ms = int((time.monotonic() - start_time) * 1000)
            logger.warning(f"Gemini timeout after {latency_ms}ms ({type(e).__name__})")
            raise AITimeoutException(f"Gemini request timed out after {self.timeout_seconds}s", provider=self.name)
        except httpx.RequestError as e:
            safe_err = sanitize_provider_error(f"{type(e).__name__}: {e}")
            logger.warning(f"Gemini connection error ({self.name}): {safe_err}")
            raise AIUnavailableException(
                f"Network error contacting Gemini: {safe_err}",
                provider=self.name,
                retryable=True,
                error_category="network_error",
            )

    async def health_check(self) -> bool:
        """Ping Gemini models endpoint using header authentication via pooled HTTP client."""
        if not self.api_key:
            return False
        try:
            import asyncio
            client = self._http.get_client()
            res = await asyncio.wait_for(
                client.get(
                    f"{self.base_url}/models/{self.model}",
                    headers={"x-goog-api-key": self.api_key},
                ),
                timeout=5.0,
            )
            return res.status_code == 200
        except Exception:
            return False

    async def aclose(self) -> None:
        await self._http.aclose()
