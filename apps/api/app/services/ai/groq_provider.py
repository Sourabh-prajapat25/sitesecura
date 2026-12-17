"""
Scanly API - Groq AI Provider
Integrates with Groq's high-speed inference API with structured JSON output and error normalization.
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


class GroqProvider(AIProvider):
    """Adapter for Groq Cloud LLM endpoints."""

    def __init__(
        self,
        name: str,
        model: str,
        api_key: Optional[str] = None,
        base_url: str = "https://api.groq.com/openai/v1",
        timeout_seconds: float = 30.0,
        http_client: Optional[httpx.AsyncClient] = None,
    ):
        super().__init__(name=name, model=model, api_key=api_key, timeout_seconds=timeout_seconds)
        self.base_url = base_url.rstrip("/")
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
        self.validate_ready("Groq")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        if response_format_json:
            payload["response_format"] = {"type": "json_object"}

        start_time = time.monotonic()
        endpoint = f"{self.base_url}/chat/completions"

        try:
            client = self._http.get_client()
            res = await client.post(endpoint, json=payload, headers=headers)
            latency_ms = int((time.monotonic() - start_time) * 1000)

            if res.status_code >= 400:
                raise classify_http_status_error(
                    self.name,
                    "Groq",
                    res.status_code,
                    getattr(res, "text", ""),
                    headers=getattr(res, "headers", None),
                    max_retry_after=getattr(settings, "AI_RETRY_AFTER_MAX_SECONDS", 10.0),
                )

            data = res.json()
            choices = data.get("choices", [])
            if not choices:
                raise AIProviderException(
                    "Empty response choices from Groq",
                    provider=self.name,
                    retryable=False,
                    error_category="empty_choices",
                )

            content = choices[0].get("message", {}).get("content", "").strip()
            if not content:
                raise AIValidationException("Empty response content from Groq", provider=self.name)

            usage = data.get("usage", {})
            tokens_in = usage.get("prompt_tokens")
            tokens_out = usage.get("completion_tokens")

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
            logger.warning(f"Groq timeout after {latency_ms}ms ({self.name}, {type(e).__name__})")
            raise AITimeoutException(f"Groq request timed out after {self.timeout_seconds}s", provider=self.name)
        except httpx.RequestError as e:
            safe_err = sanitize_provider_error(f"{type(e).__name__}: {e}")
            logger.warning(f"Groq connection error ({self.name}): {safe_err}")
            raise AIUnavailableException(
                f"Network error contacting Groq: {safe_err}",
                provider=self.name,
                retryable=True,
                error_category="network_error",
            )

    async def health_check(self) -> bool:
        """Simple health ping via model list using pooled HTTP client."""
        if not self.api_key:
            return False
        try:
            import asyncio
            client = self._http.get_client()
            res = await asyncio.wait_for(
                client.get(
                    f"{self.base_url}/models",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                ),
                timeout=5.0,
            )
            return res.status_code == 200
        except Exception:
            return False

    async def aclose(self) -> None:
        await self._http.aclose()
