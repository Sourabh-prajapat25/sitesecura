"""
Scanly API - Multi-Provider AI Orchestrator
Coordinates dynamic LLM provider execution, configurable failover (Groq1 -> Groq2 -> Gemini),
Redis-shared cooldowns, bounded retries with backoff/jitter, deterministic caching, and telemetry.
"""
import asyncio
import time
import uuid
import logging
from typing import Optional, Dict, Any, List, Callable, Awaitable
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import parse_bool_flag, settings
from app.models.ai import AIGeneration
from app.models.scan import Scan, ScanCheck
from app.services.ai.base import (
    AIProvider,
    AIResponse,
    AIProviderException,
    AITimeoutException,
    AIValidationException,
    AllProvidersFailedException,
    sanitize_provider_error,
)
from app.services.ai.groq_provider import GroqProvider
from app.services.ai.gemini_provider import GeminiProvider
from app.services.ai.prompts import BASE_SYSTEM_PROMPT, SYSTEM_PROMPT_VERSION
from app.services.ai.resilience import (
    AICooldownManager,
    AIDistributedLockManager,
    _LocalCooldownMap,
    compute_retry_delay,
    record_sanitized_failure_telemetry,
)
from app.services.ai.validator import validate_and_ground_ai_response

logger = logging.getLogger(__name__)


class AIOrchestrator:
    """Manages multi-provider failover, resilience controls, caching, and generation persistence."""

    def __init__(
        self,
        custom_providers: Optional[Dict[str, AIProvider]] = None,
        *,
        cooldown_manager: Optional[AICooldownManager] = None,
        dedup_locks: Optional[AIDistributedLockManager] = None,
    ):
        self.providers: Dict[str, AIProvider] = custom_providers or self._init_default_providers()
        self.cooldowns: AICooldownManager = cooldown_manager or AICooldownManager()
        self.dedup_locks: AIDistributedLockManager = dedup_locks or AIDistributedLockManager()
        # Preserves test reset compatibility while syncing with distributed cooldowns
        self._provider_failure_cooldown: Dict[str, float] = _LocalCooldownMap(
            on_clear=self.cooldowns.mark_local_reset
        )
        self.cooldown_seconds = float(getattr(settings, "AI_COOLDOWN_UNAVAILABLE_SECONDS", 30.0))
        self.jitter_fn: Optional[Callable[[float], float]] = None
        self.telemetry_sink: Optional[Callable[[Dict[str, Any]], Awaitable[None]]] = None

    def _init_default_providers(self) -> Dict[str, AIProvider]:
        providers: Dict[str, AIProvider] = {}
        providers["groq1"] = GroqProvider(
            name="groq1",
            model=settings.GROQ1_MODEL,
            api_key=settings.GROQ1_API_KEY,
            base_url=settings.GROQ1_BASE_URL,
            timeout_seconds=settings.AI_REQUEST_TIMEOUT_SECONDS,
        )
        providers["groq2"] = GroqProvider(
            name="groq2",
            model=settings.GROQ2_MODEL,
            api_key=settings.GROQ2_API_KEY,
            base_url=settings.GROQ2_BASE_URL,
            timeout_seconds=settings.AI_REQUEST_TIMEOUT_SECONDS,
        )
        providers["gemini"] = GeminiProvider(
            name="gemini",
            model=settings.GEMINI_MODEL,
            api_key=settings.GEMINI_API_KEY,
            base_url=settings.GEMINI_BASE_URL,
            timeout_seconds=settings.AI_REQUEST_TIMEOUT_SECONDS,
        )
        return providers

    def is_fallback_enabled(self) -> bool:
        """Strictly resolves boolean AI_ENABLE_FALLBACK flag without string truthiness traps."""
        return parse_bool_flag(getattr(settings, "AI_ENABLE_FALLBACK", True), default=True)

    def get_provider_order(self) -> List[str]:
        """Resolves active provider execution list enforcing AI_ENABLE_FALLBACK."""
        raw_order = getattr(settings, "AI_PROVIDER_ORDER", "groq1,groq2,gemini")
        order = [p.strip() for p in str(raw_order).split(",") if p.strip()]
        if not order:
            order = ["groq1", "groq2", "gemini"]

        if not self.is_fallback_enabled():
            configured_primary = (getattr(settings, "AI_PRIMARY_PROVIDER", "") or "").strip()
            primary = (
                configured_primary
                if (configured_primary and configured_primary in order and configured_primary != "groq1")
                else order[0]
            )
            return [primary]

        return order

    async def close(self) -> None:
        """Closes pooled HTTP resources held by all registered providers."""
        for provider in list(self.providers.values()):
            aclose_fn = getattr(provider, "aclose", None)
            if callable(aclose_fn):
                try:
                    await aclose_fn()
                except asyncio.CancelledError:
                    raise
                except Exception as err:
                    logger.debug(f"Provider '{getattr(provider, 'name', 'unknown')}' close error: {sanitize_provider_error(err)}")

    async def get_cached_generation(
        self,
        db: AsyncSession,
        organization_id: uuid.UUID,
        scan_id: uuid.UUID,
        feature_type: str,
        finding_id: Optional[uuid.UUID] = None,
        prompt_version: str = SYSTEM_PROMPT_VERSION,
    ) -> Optional[AIResponse]:
        """Looks up a previously generated deterministic response from the database."""
        stmt = (
            select(AIGeneration)
            .where(
                AIGeneration.organization_id == organization_id,
                AIGeneration.scan_id == scan_id,
                AIGeneration.finding_id == finding_id,
                AIGeneration.feature_type == feature_type,
                AIGeneration.prompt_version == prompt_version,
                AIGeneration.request_status.in_(("success", "fallback_success")),
            )
            .order_by(AIGeneration.created_at.desc())
            .limit(1)
        )
        res = await db.execute(stmt)
        record = res.scalar_one_or_none()
        if record and isinstance(record.structured_response, dict) and record.structured_response:
            return AIResponse(
                content=record.response_content,
                structured_data=record.structured_response,
                provider_used=record.provider,
                model_used=record.model,
                fallback_used=record.fallback_used,
                latency_ms=0,
                tokens_input=record.tokens_input,
                tokens_output=record.tokens_output,
                cached=True,
            )
        return None

    async def _is_provider_cooled_down(self, provider_name: str) -> float:
        remaining = await self.cooldowns.get_cooldown_remaining(provider_name)
        if remaining > 0:
            return remaining
        # Also honor direct legacy writes into _provider_failure_cooldown if present
        local_ts = self._provider_failure_cooldown.get(provider_name, 0.0)
        if local_ts > 0:
            rem = self.cooldown_seconds - (time.monotonic() - local_ts)
            if rem > 0:
                return rem
            self._provider_failure_cooldown.pop(provider_name, None)
        return 0.0

    async def _execute_provider_attempts(
        self,
        *,
        provider_name: str,
        provider: AIProvider,
        prompt: str,
        sys_prompt: str,
        temp: float,
        max_t: int,
        response_format_json: bool,
        feature_type: str,
        scan: Optional[Scan],
        target_check: Optional[ScanCheck],
        deadline: float,
    ) -> tuple[AIResponse, int]:
        """Executes provider call with bounded transient retries and returns (validated_response, retry_count)."""
        max_retries = max(0, int(getattr(settings, "AI_MAX_RETRIES", 1)))
        attempt = 0
        retries_performed = 0

        while True:
            remaining_budget = deadline - time.monotonic()
            if remaining_budget <= 0:
                raise AITimeoutException(
                    f"Overall AI request deadline exceeded before contacting provider '{provider_name}'.",
                    provider=provider_name,
                    retryable=False,
                    error_category="deadline_exceeded",
                )

            try:
                logger.info(
                    f"Dispatching AI request '{feature_type}' to provider '{provider_name}' "
                    f"(model={provider.model}, attempt={attempt + 1})"
                )
                response = await provider.generate(
                    prompt=prompt,
                    system_prompt=sys_prompt,
                    temperature=temp,
                    max_tokens=max_t,
                    response_format_json=response_format_json,
                )
                if not response.provider_used:
                    response.provider_used = provider_name
                if not response.model_used:
                    response.model_used = provider.model

                response = validate_and_ground_ai_response(
                    response=response,
                    feature_type=feature_type,
                    scan=scan,
                    target_check=target_check,
                )
                return response, retries_performed

            except asyncio.CancelledError:
                raise
            except Exception as err:
                is_retryable = bool(getattr(err, "retryable", False))
                # Do not retry non-retryable client/validation errors on the same provider
                if not is_retryable or attempt >= max_retries:
                    setattr(err, "_retry_count", retries_performed)
                    raise

                remaining_budget = deadline - time.monotonic()
                delay = compute_retry_delay(
                    attempt + 1,
                    retry_after=getattr(err, "retry_after_seconds", None),
                    remaining_budget=remaining_budget,
                    jitter_fn=self.jitter_fn,
                )
                if delay is None:
                    setattr(err, "_retry_count", retries_performed)
                    raise

                attempt += 1
                retries_performed += 1
                logger.info(
                    f"Retrying provider '{provider_name}' (retry {retries_performed}/{max_retries}) "
                    f"in {delay:.2f}s after transient error: {sanitize_provider_error(err)}"
                )
                if delay > 0:
                    await asyncio.sleep(delay)

    async def generate_with_fallback(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        feature_type: str = "general",
        db: Optional[AsyncSession] = None,
        organization_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
        website_id: Optional[uuid.UUID] = None,
        scan_id: Optional[uuid.UUID] = None,
        finding_id: Optional[uuid.UUID] = None,
        check_cache: bool = True,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        response_format_json: bool = True,
        scan: Optional[Scan] = None,
        target_check: Optional[ScanCheck] = None,
        request_id: Optional[str] = None,
    ) -> AIResponse:
        """
        Executes generation through the configured provider chain while enforcing
        AI_ENABLE_FALLBACK, shared cooldowns, bounded retries, validation, and isolated telemetry.
        """
        sys_prompt = system_prompt or BASE_SYSTEM_PROMPT
        temp = temperature if temperature is not None else settings.AI_TEMPERATURE
        max_t = max_tokens or settings.AI_MAX_OUTPUT_TOKENS

        if check_cache and db and organization_id and scan_id:
            cached_resp = await self.get_cached_generation(
                db=db,
                organization_id=organization_id,
                scan_id=scan_id,
                feature_type=feature_type,
                finding_id=finding_id,
                prompt_version=SYSTEM_PROMPT_VERSION,
            )
            if cached_resp:
                logger.info(f"AI cache hit for {feature_type} (scan={scan_id}, finding={finding_id})")
                return cached_resp

        provider_order = self.get_provider_order()
        primary_provider_name = provider_order[0] if provider_order else "groq1"
        deadline = time.monotonic() + max(1.0, float(getattr(settings, "AI_REQUEST_TIMEOUT_SECONDS", 30.0)))

        provider_errors: Dict[str, str] = {}
        had_validation_failure = False
        had_transport_failure = False

        for provider_name in provider_order:
            provider = self.providers.get(provider_name)
            if not provider:
                logger.warning(f"Configured provider '{provider_name}' not found in registered providers")
                continue

            cooldown_rem = await self._is_provider_cooled_down(provider_name)
            if cooldown_rem > 0:
                logger.info(f"Skipping provider '{provider_name}' due to shared cooldown ({cooldown_rem:.1f}s remaining)")
                provider_errors[provider_name] = "Skipped due to active provider cooldown"
                had_transport_failure = True
                continue

            attempt_start = time.monotonic()
            try:
                response, retries_performed = await self._execute_provider_attempts(
                    provider_name=provider_name,
                    provider=provider,
                    prompt=prompt,
                    sys_prompt=sys_prompt,
                    temp=temp,
                    max_t=max_t,
                    response_format_json=response_format_json,
                    feature_type=feature_type,
                    scan=scan,
                    target_check=target_check,
                    deadline=deadline,
                )

                is_fallback = provider_name != primary_provider_name
                response.fallback_used = is_fallback

                if is_fallback:
                    logger.warning(
                        f"AI Fallback succeeded: Used '{provider_name}' instead of primary '{primary_provider_name}'. "
                        f"Latency: {response.latency_ms}ms"
                    )

                await self.cooldowns.clear_provider(provider_name)
                self._provider_failure_cooldown.pop(provider_name, None)

                if db and organization_id and user_id and scan_id:
                    generation_record = AIGeneration(
                        id=uuid.uuid4(),
                        organization_id=organization_id,
                        user_id=user_id,
                        website_id=website_id,
                        scan_id=scan_id,
                        finding_id=finding_id,
                        feature_type=feature_type,
                        provider=provider_name,
                        model=provider.model,
                        prompt_version=SYSTEM_PROMPT_VERSION,
                        request_status="fallback_success" if is_fallback else "success",
                        response_content=response.content,
                        structured_response=response.structured_data,
                        tokens_input=response.tokens_input,
                        tokens_output=response.tokens_output,
                        latency_ms=response.latency_ms,
                        fallback_used=is_fallback,
                    )
                    db.add(generation_record)
                    await db.flush()

                return response

            except asyncio.CancelledError:
                raise
            except Exception as e:
                elapsed_ms = int((time.monotonic() - attempt_start) * 1000)
                retries_performed = int(getattr(e, "_retry_count", 0))
                status_code = getattr(e, "status_code", None)
                is_validation = isinstance(e, AIValidationException)
                if is_validation:
                    had_validation_failure = True
                else:
                    had_transport_failure = True

                cooldown_applied, _, err_cat = await self.cooldowns.record_failure(provider_name, e)

                err_msg = sanitize_provider_error(e)
                provider_errors[provider_name] = err_msg

                await record_sanitized_failure_telemetry(
                    provider_name=provider_name,
                    model_name=provider.model,
                    feature_type=feature_type,
                    error_category=getattr(e, "error_category", err_cat),
                    status_code=status_code,
                    retry_count=retries_performed,
                    fallback_attempted=(provider_name != primary_provider_name),
                    latency_ms=elapsed_ms,
                    cooldown_applied=cooldown_applied,
                    validation_failure_category=err_cat if is_validation else None,
                    request_id=request_id,
                    err_msg=err_msg,
                    db=db,
                    organization_id=organization_id,
                    user_id=user_id,
                    website_id=website_id,
                    scan_id=scan_id,
                    finding_id=finding_id,
                    prompt_version=SYSTEM_PROMPT_VERSION,
                    telemetry_sink=self.telemetry_sink,
                )
                continue

        logger.error(f"All configured AI providers failed for feature '{feature_type}': {provider_errors}")
        safe_msg = (
            "Security Advisor response could not be validated. Your deterministic scan results remain accessible."
            if (had_validation_failure and not had_transport_failure)
            else "Security Advisor is temporarily unavailable. Your scan results remain accessible."
        )
        raise AllProvidersFailedException(
            message=safe_msg,
            provider_errors=provider_errors,
        )


# Global default orchestrator instance
orchestrator = AIOrchestrator()
