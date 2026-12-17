"""
Scanly API - AI Advisory Resilience, Concurrency, Cooldowns, Pooling & Telemetry
Provides distributed deduplication locks, Redis-shared provider cooldowns,
bounded exponential backoff, pooled HTTP client management, and isolated telemetry.
"""
import asyncio
import hashlib
import json
import logging
import math
import random
import time
import uuid
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, Optional, Tuple
import httpx

from app.core.config import parse_bool_flag, settings
from app.core.rate_limit import get_redis_client
from app.models.ai import AIGeneration
from app.services.ai.base import (
    AIPermanentClientException,
    AIRateLimitException,
    AITimeoutException,
    AIUnavailableException,
    AIValidationException,
    sanitize_provider_error,
)

logger = logging.getLogger(__name__)

_COOLDOWN_KEY_PREFIX = "sitesecura:ai:cooldown:"
_FAILCOUNT_KEY_PREFIX = "sitesecura:ai:failcount:"
_LOCK_KEY_PREFIX = "sitesecura:ai:lock:"

_RELEASE_LOCK_LUA = """
if redis.call("get", KEYS[1]) == ARGV[1] then
    return redis.call("del", KEYS[1])
else
    return 0
end
"""


def default_jitter(delay: float) -> float:
    """Computes bounded additive jitter (0% to 25% of current backoff delay)."""
    if delay <= 0:
        return 0.0
    return random.uniform(0.0, delay * 0.25)


def compute_retry_delay(
    attempt: int,
    *,
    base_delay: Optional[float] = None,
    max_delay: Optional[float] = None,
    retry_after: Optional[float] = None,
    remaining_budget: Optional[float] = None,
    jitter_fn: Optional[Callable[[float], float]] = None,
) -> Optional[float]:
    """
    Computes bounded exponential backoff + jitter clipped cleanly inside remaining_budget.
    Returns None if remaining_budget leaves no safe window for another attempt.
    """
    base = max(0.0, float(base_delay if base_delay is not None else getattr(settings, "AI_RETRY_BACKOFF_BASE_SECONDS", 0.5)))
    cap = max(base, float(max_delay if max_delay is not None else getattr(settings, "AI_RETRY_BACKOFF_MAX_SECONDS", 4.0)))
    retry_after_cap = max(cap, float(getattr(settings, "AI_RETRY_AFTER_MAX_SECONDS", 10.0)))

    exp_delay = min(cap, base * (2 ** max(0, attempt - 1)))
    delay = exp_delay
    if retry_after is not None and retry_after > 0:
        bounded_retry_after = min(float(retry_after), retry_after_cap)
        delay = max(delay, bounded_retry_after)

    jitter = (jitter_fn or default_jitter)(delay)
    total_delay = max(0.0, min(retry_after_cap, delay + max(0.0, float(jitter))))

    if remaining_budget is not None:
        # Leave at least 0.05s execution headroom before overall timeout expires
        if remaining_budget <= 0.05:
            return None
        if total_delay >= remaining_budget:
            return None

    return total_delay


class ManagedHTTPClient:
    """
    Loop-aware pooled httpx.AsyncClient wrapper with safe test mock injection
    and deterministic shutdown cleanup.
    """

    def __init__(
        self,
        *,
        client_factory: Callable[..., Any],
        timeout_seconds: float,
        connect_timeout: Optional[float] = None,
        read_timeout: Optional[float] = None,
        max_connections: Optional[int] = None,
        max_keepalive_connections: Optional[int] = None,
        injected_client: Optional[Any] = None,
    ):
        self._client_factory_provider = client_factory
        self._injected_client = injected_client
        self._timeout_seconds = float(timeout_seconds)
        self._connect_timeout = float(
            connect_timeout if connect_timeout is not None else getattr(settings, "AI_CONNECT_TIMEOUT_SECONDS", 5.0)
        )
        self._read_timeout = float(
            read_timeout if read_timeout is not None else getattr(settings, "AI_READ_TIMEOUT_SECONDS", self._timeout_seconds)
        )
        self._max_connections = int(
            max_connections if max_connections is not None else getattr(settings, "AI_HTTP_MAX_CONNECTIONS", 50)
        )
        self._max_keepalive = int(
            max_keepalive_connections
            if max_keepalive_connections is not None
            else getattr(settings, "AI_HTTP_MAX_KEEPALIVE_CONNECTIONS", 20)
        )
        self._pool_client: Optional[Any] = None
        self._pool_loop: Optional[asyncio.AbstractEventLoop] = None
        self._last_factory_ref: Optional[Any] = None

    def _build_timeout(self) -> httpx.Timeout:
        total = max(0.1, float(self._timeout_seconds))
        connect = min(total, max(0.1, float(self._connect_timeout)))
        read = min(total, max(0.1, float(self._read_timeout)))
        return httpx.Timeout(timeout=total, connect=connect, read=read)

    def _build_limits(self) -> httpx.Limits:
        return httpx.Limits(
            max_connections=max(1, self._max_connections),
            max_keepalive_connections=max(0, min(self._max_keepalive, self._max_connections)),
        )

    def get_client(self) -> Any:
        if self._injected_client is not None:
            if getattr(self._injected_client, "is_closed", False) is not True:
                return self._injected_client

        try:
            current_loop = asyncio.get_running_loop()
        except RuntimeError:
            current_loop = None

        current_factory = self._client_factory_provider()
        if (
            self._pool_client is not None
            and self._pool_loop is current_loop
            and self._last_factory_ref is current_factory
            and getattr(self._pool_client, "is_closed", False) is not True
        ):
            return self._pool_client

        self._pool_client = current_factory(
            timeout=self._build_timeout(),
            limits=self._build_limits(),
        )
        self._pool_loop = current_loop
        self._last_factory_ref = current_factory
        return self._pool_client

    async def aclose(self) -> None:
        client = self._pool_client
        loop = self._pool_loop
        self._pool_client = None
        self._pool_loop = None
        self._last_factory_ref = None
        if client is None:
            return
        if getattr(client, "is_closed", False) is True:
            return
        close_fn = getattr(client, "aclose", None)
        if not callable(close_fn):
            return
        if loop is not None and loop.is_closed():
            return
        try:
            await close_fn()
        except RuntimeError:
            # Event loop already closing/closed during teardown
            pass
        except Exception as err:
            logger.debug(f"Non-fatal HTTP pool close error: {sanitize_provider_error(err)}")


def build_generation_lock_key(
    *,
    organization_id: uuid.UUID,
    scan_id: uuid.UUID,
    feature_type: str,
    prompt_version: str,
    website_id: Optional[uuid.UUID] = None,
    finding_id: Optional[uuid.UUID] = None,
    user_id: Optional[uuid.UUID] = None,
    extra_inputs: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Constructs a deterministic, bounded Redis lock key matching the exact logical identity
    of a cached AI generation without leaking secrets or raw prompts.
    """
    canonical = {
        "org": str(organization_id),
        "user": str(user_id) if user_id else "",
        "website": str(website_id) if website_id else "",
        "scan": str(scan_id),
        "finding": str(finding_id) if finding_id else "",
        "feature": feature_type,
        "prompt_version": prompt_version,
        "extra": extra_inputs or {},
    }
    digest = hashlib.sha256(json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:32]
    return f"{_LOCK_KEY_PREFIX}{digest}"


@dataclass
class AILockLease:
    """Represents an acquisition attempt for a distributed AI generation lock."""
    lock_key: str
    token: str
    acquired: bool
    distributed: bool
    _manager: Optional["AIDistributedLockManager"] = None
    _released: bool = False

    async def release(self) -> None:
        if not self.acquired or self._released or self._manager is None:
            return
        self._released = True
        await self._manager.release(lock_key=self.lock_key, token=self.token, distributed=self.distributed)


class AIDistributedLockManager:
    """
    Coordinates concurrent identical AI generation requests across API workers via Redis,
    with bounded local-process fallback when Redis is unreachable.
    """

    def __init__(self, redis_getter: Callable[[], Awaitable[Any]] = get_redis_client):
        self._redis_getter = redis_getter
        self._local_locks: Dict[str, Tuple[str, float]] = {}

    async def _try_redis(self) -> Optional[Any]:
        try:
            client = await self._redis_getter()
            return client
        except asyncio.CancelledError:
            raise
        except Exception as err:
            self._log_redis_outage("lock", err)
            return None

    def _log_redis_outage(self, scope: str, err: Exception) -> None:
        safe_msg = sanitize_provider_error(f"{type(err).__name__}: {err}")
        if (getattr(settings, "ENVIRONMENT", "") or "").lower() in ("production", "prod"):
            logger.critical(f"Redis AI {scope} unavailable in PRODUCTION ({safe_msg}); falling back to process-local coordination.")
        else:
            logger.warning(f"Redis AI {scope} unavailable ({safe_msg}); falling back to process-local coordination.")

    async def try_acquire(self, lock_key: str, ttl_seconds: Optional[float] = None) -> AILockLease:
        ttl = max(1, int(math.ceil(float(ttl_seconds or getattr(settings, "AI_DEDUP_LOCK_TTL_SECONDS", 45.0)))))
        token = uuid.uuid4().hex
        redis_client = await self._try_redis()

        if redis_client is not None:
            try:
                acquired = bool(await redis_client.set(lock_key, token, nx=True, ex=ttl))
                return AILockLease(
                    lock_key=lock_key,
                    token=token,
                    acquired=acquired,
                    distributed=True,
                    _manager=self,
                )
            except asyncio.CancelledError:
                raise
            except Exception as err:
                self._log_redis_outage("lock acquire", err)

        # Bounded local fallback lock with finite TTL
        now = time.monotonic()
        existing = self._local_locks.get(lock_key)
        if existing and existing[1] > now:
            return AILockLease(lock_key=lock_key, token=token, acquired=False, distributed=False, _manager=self)

        self._local_locks[lock_key] = (token, now + float(ttl))
        return AILockLease(lock_key=lock_key, token=token, acquired=True, distributed=False, _manager=self)

    async def release(self, *, lock_key: str, token: str, distributed: bool) -> bool:
        if distributed:
            redis_client = await self._try_redis()
            if redis_client is not None:
                try:
                    if hasattr(redis_client, "eval"):
                        res = await redis_client.eval(_RELEASE_LOCK_LUA, 1, lock_key, token)
                        return bool(res)
                    current_val = await redis_client.get(lock_key)
                    if current_val == token:
                        await redis_client.delete(lock_key)
                        return True
                    return False
                except asyncio.CancelledError:
                    raise
                except Exception as err:
                    self._log_redis_outage("lock release", err)
                    return False
            return False

        existing = self._local_locks.get(lock_key)
        if existing and existing[0] == token:
            self._local_locks.pop(lock_key, None)
            return True
        return False

    def clear_local(self) -> None:
        self._local_locks.clear()


class _LocalCooldownMap(dict):
    """
    Dict shim preserving test compatibility with orchestrator._provider_failure_cooldown.clear()
    while propagating clears into the distributed cooldown manager.
    """

    def __init__(self, on_clear: Optional[Callable[[], None]] = None):
        super().__init__()
        self._on_clear = on_clear

    def clear(self) -> None:
        super().clear()
        if self._on_clear:
            self._on_clear()


@dataclass
class CooldownDecision:
    apply_cooldown: bool
    cooldown_seconds: float
    failure_threshold: int
    category: str


class AICooldownManager:
    """
    Tracks transient/permanent provider health cooldowns in Redis with bounded TTLs
    and automatic process-local fallback when Redis is unavailable.
    Never stores API keys, raw URLs, prompts, or response bodies.
    """

    def __init__(self, redis_getter: Callable[[], Awaitable[Any]] = get_redis_client):
        self._redis_getter = redis_getter
        # local fallback stores: provider -> {"until": monotonic_ts, "category": str, "failures": int}
        self._local_cooldowns: Dict[str, Dict[str, Any]] = {}
        self._local_fail_counts: Dict[str, int] = {}
        self._pending_redis_reset: bool = False
        self._known_providers: set[str] = {"groq1", "groq2", "gemini"}

    def mark_local_reset(self) -> None:
        self._local_cooldowns.clear()
        self._local_fail_counts.clear()
        self._pending_redis_reset = True

    def classify_error(self, err: Exception) -> CooldownDecision:
        rate_limit_cd = max(1.0, float(getattr(settings, "AI_COOLDOWN_RATE_LIMIT_SECONDS", 60.0)))
        unavailable_cd = max(1.0, float(getattr(settings, "AI_COOLDOWN_UNAVAILABLE_SECONDS", 30.0)))
        auth_cd = max(1.0, float(getattr(settings, "AI_COOLDOWN_AUTH_SECONDS", 120.0)))
        validation_cd = max(1.0, float(getattr(settings, "AI_COOLDOWN_VALIDATION_SECONDS", 15.0)))
        threshold = max(1, int(getattr(settings, "AI_COOLDOWN_FAILURE_THRESHOLD", 2)))

        if isinstance(err, AIRateLimitException):
            retry_after = getattr(err, "retry_after_seconds", None) or 0.0
            bounded = min(
                max(rate_limit_cd, float(retry_after)),
                max(rate_limit_cd, float(getattr(settings, "AI_RETRY_AFTER_MAX_SECONDS", 10.0))),
            )
            return CooldownDecision(apply_cooldown=True, cooldown_seconds=bounded, failure_threshold=1, category="rate_limit")

        if isinstance(err, AIPermanentClientException):
            cat = getattr(err, "error_category", "client_error")
            if cat in ("auth_error", "permission_denied", "not_found", "model_not_found"):
                return CooldownDecision(apply_cooldown=True, cooldown_seconds=auth_cd, failure_threshold=1, category=cat)
            # HTTP 400 / 422 payload errors must NOT globally disable a healthy provider
            return CooldownDecision(apply_cooldown=False, cooldown_seconds=0.0, failure_threshold=0, category=cat)

        if isinstance(err, AIUnavailableException):
            cat = getattr(err, "error_category", "service_unavailable")
            if cat == "unconfigured":
                return CooldownDecision(apply_cooldown=True, cooldown_seconds=auth_cd, failure_threshold=1, category=cat)
            return CooldownDecision(apply_cooldown=True, cooldown_seconds=unavailable_cd, failure_threshold=threshold, category=cat)

        if isinstance(err, AITimeoutException):
            return CooldownDecision(apply_cooldown=True, cooldown_seconds=unavailable_cd, failure_threshold=threshold, category="timeout")

        if isinstance(err, AIValidationException):
            return CooldownDecision(apply_cooldown=True, cooldown_seconds=validation_cd, failure_threshold=threshold, category="validation_error")

        return CooldownDecision(apply_cooldown=True, cooldown_seconds=unavailable_cd, failure_threshold=threshold, category="provider_error")

    async def _flush_pending_reset_if_needed(self, redis_client: Optional[Any]) -> None:
        if not self._pending_redis_reset or redis_client is None:
            return
        self._pending_redis_reset = False
        keys = [f"{_COOLDOWN_KEY_PREFIX}{p}" for p in self._known_providers] + [
            f"{_FAILCOUNT_KEY_PREFIX}{p}" for p in self._known_providers
        ]
        if not keys:
            return
        try:
            await redis_client.delete(*keys)
        except asyncio.CancelledError:
            raise
        except Exception:
            pass

    async def _get_redis_safe(self) -> Optional[Any]:
        try:
            client = await self._redis_getter()
            await self._flush_pending_reset_if_needed(client)
            return client
        except asyncio.CancelledError:
            raise
        except Exception as err:
            logger.warning(f"Redis AI cooldown store unavailable ({sanitize_provider_error(err)}); using process-local state.")
            return None

    async def get_cooldown_remaining(self, provider_name: str) -> float:
        self._known_providers.add(provider_name)
        redis_client = await self._get_redis_safe()
        if redis_client is not None:
            try:
                raw = await redis_client.get(f"{_COOLDOWN_KEY_PREFIX}{provider_name}")
                if raw:
                    data = json.loads(raw) if isinstance(raw, str) else raw
                    until_epoch = float(data.get("until", 0.0))
                    remaining = until_epoch - time.time()
                    if remaining > 0:
                        return remaining
            except asyncio.CancelledError:
                raise
            except Exception as err:
                logger.warning(f"Redis cooldown lookup failed ({sanitize_provider_error(err)}); checking local fallback.")

        entry = self._local_cooldowns.get(provider_name)
        if not entry:
            return 0.0
        remaining = float(entry["until"]) - time.monotonic()
        if remaining <= 0:
            self._local_cooldowns.pop(provider_name, None)
            return 0.0
        return remaining

    async def record_failure(self, provider_name: str, err: Exception) -> Tuple[bool, float, str]:
        """
        Records a sanitized failure event and conditionally activates bounded cooldown.
        Returns (cooldown_applied, cooldown_seconds, error_category).
        """
        self._known_providers.add(provider_name)
        decision = self.classify_error(err)
        if not decision.apply_cooldown or decision.cooldown_seconds <= 0:
            return False, 0.0, decision.category

        redis_client = await self._get_redis_safe()
        fail_count = 1

        if decision.failure_threshold > 1:
            if redis_client is not None:
                try:
                    fc_key = f"{_FAILCOUNT_KEY_PREFIX}{provider_name}"
                    fail_count = int(await redis_client.incr(fc_key))
                    if fail_count == 1:
                        await redis_client.expire(fc_key, max(60, int(math.ceil(decision.cooldown_seconds * 2))))
                except asyncio.CancelledError:
                    raise
                except Exception:
                    fail_count = self._local_fail_counts.get(provider_name, 0) + 1
            else:
                fail_count = self._local_fail_counts.get(provider_name, 0) + 1
            self._local_fail_counts[provider_name] = fail_count

            if fail_count < decision.failure_threshold:
                return False, 0.0, decision.category

        # Apply sanitized cooldown with automatic TTL expiration
        ttl_sec = max(1, int(math.ceil(decision.cooldown_seconds)))
        metadata = {
            "provider": provider_name,
            "category": decision.category,
            "until": round(time.time() + float(decision.cooldown_seconds), 3),
            "failures": fail_count,
        }
        self._local_cooldowns[provider_name] = {
            "until": time.monotonic() + float(decision.cooldown_seconds),
            "category": decision.category,
            "failures": fail_count,
        }

        if redis_client is not None:
            try:
                await redis_client.set(
                    f"{_COOLDOWN_KEY_PREFIX}{provider_name}",
                    json.dumps(metadata, separators=(",", ":")),
                    ex=ttl_sec,
                )
            except asyncio.CancelledError:
                raise
            except Exception as r_err:
                logger.warning(f"Redis cooldown write failed ({sanitize_provider_error(r_err)}); retained local cooldown.")

        return True, decision.cooldown_seconds, decision.category

    async def clear_provider(self, provider_name: str) -> None:
        self._local_cooldowns.pop(provider_name, None)
        self._local_fail_counts.pop(provider_name, None)
        redis_client = await self._get_redis_safe()
        if redis_client is not None:
            try:
                await redis_client.delete(
                    f"{_COOLDOWN_KEY_PREFIX}{provider_name}",
                    f"{_FAILCOUNT_KEY_PREFIX}{provider_name}",
                )
            except asyncio.CancelledError:
                raise
            except Exception:
                pass


async def record_sanitized_failure_telemetry(
    *,
    provider_name: str,
    model_name: str,
    feature_type: str,
    error_category: str,
    status_code: Optional[int],
    retry_count: int,
    fallback_attempted: bool,
    latency_ms: int,
    cooldown_applied: bool,
    validation_failure_category: Optional[str],
    request_id: Optional[str],
    err_msg: str,
    db: Optional[Any] = None,
    organization_id: Optional[uuid.UUID] = None,
    user_id: Optional[uuid.UUID] = None,
    website_id: Optional[uuid.UUID] = None,
    scan_id: Optional[uuid.UUID] = None,
    finding_id: Optional[uuid.UUID] = None,
    prompt_version: str = "v1",
    telemetry_sink: Optional[Callable[[Dict[str, Any]], Awaitable[None]]] = None,
) -> None:
    """
    Records sanitized AI failure telemetry cleanly isolated via SAVEPOINT and bounded timeout.
    Never blocks user responses indefinitely, never hides original failures, and never swallows cancellations.
    """
    safe_err = sanitize_provider_error(err_msg)
    event_payload: Dict[str, Any] = {
        "provider": provider_name,
        "error_category": error_category,
        "status_code": status_code,
        "retry_count": retry_count,
        "fallback_attempted": fallback_attempted,
        "latency_ms": max(0, int(latency_ms)),
        "cooldown_applied": cooldown_applied,
        "validation_failure_category": validation_failure_category,
        "request_id": request_id,
    }

    try:
        logger.warning(
            f"AI Provider '{provider_name}' failure telemetry "
            f"[category={error_category}, status={status_code}, retries={retry_count}, "
            f"fallback={fallback_attempted}, latency_ms={latency_ms}, cooldown={cooldown_applied}, "
            f"request_id={request_id or 'none'}]: {safe_err}",
            extra={"ai_telemetry": event_payload},
        )
    except Exception:
        pass

    async def _persist_telemetry() -> None:
        if telemetry_sink is not None:
            await telemetry_sink(event_payload)
        if db and organization_id and user_id and scan_id:
            async with db.begin_nested():
                summary_line = (
                    f"Error [{error_category}] "
                    f"(status={status_code if status_code is not None else 'none'}, "
                    f"retries={retry_count}, cooldown={cooldown_applied}): {safe_err}"
                )
                failed_rec = AIGeneration(
                    id=uuid.uuid4(),
                    organization_id=organization_id,
                    user_id=user_id,
                    website_id=website_id,
                    scan_id=scan_id,
                    finding_id=finding_id,
                    feature_type=feature_type,
                    provider=provider_name,
                    model=model_name,
                    prompt_version=prompt_version,
                    request_status="failed",
                    response_content=summary_line[:1000],
                    latency_ms=max(0, int(latency_ms)),
                    fallback_used=fallback_attempted,
                )
                db.add(failed_rec)
                await db.flush()

    try:
        await asyncio.wait_for(_persist_telemetry(), timeout=2.0)
    except asyncio.CancelledError:
        raise
    except Exception as tel_err:
        # Isolated telemetry failures must never mask provider errors or break valid responses
        logger.debug(f"Isolated AI telemetry write skipped: {sanitize_provider_error(tel_err)}")
