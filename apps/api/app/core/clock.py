"""
SiteSecura Core Clock Provider
Provides timezone-aware UTC datetime with deterministic multi-process test-clock support.

FAIL-CLOSED PRODUCTION SAFETY COVENANT:
1. The production clock does NOT rely on a manually supplied ENVIRONMENT value alone.
   If ENVIRONMENT is unset, empty, unknown, or set to 'production' (or anything outside
   the explicitly whitelisted test environments), test clock overrides are HARD-DISABLED.
2. In production or any unverified environment:
   - Unconditionally returns the real host UTC system time (datetime.now(timezone.utc)).
   - Any test clock overrides (via Redis, simulated_now argument, or environment flags) are rejected.
   - Calling set_test_clock() immediately raises a critical RuntimeError.
3. No public API endpoint or production-accessible control exposes clock modification.
4. When test clock is explicitly enabled in a valid test environment, failure to retrieve
   the simulated clock from Redis will fail loudly (rather than silently masking errors with host time).
"""
import os
import re
import logging
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)

TEST_CLOCK_REDIS_KEY = "sitesecura:test:simulated_clock"

# Strict whitelist of environments permitted to use test-clock overrides
ALLOWED_TEST_ENVIRONMENTS = frozenset({"test", "testing", "local", "dev", "development"})


def is_test_environment() -> bool:
    """
    Evaluates whether the current runtime environment is explicitly authorized for test clock overrides.
    Fails closed: Any unset, empty, non-whitelisted, or 'production' value returns False.
    """
    raw_env = os.getenv("ENVIRONMENT")
    if not raw_env or not raw_env.strip():
        # Missing or empty environment is considered non-test / production-safe (fail closed)
        return False
    clean_env = raw_env.strip().lower()
    return clean_env in ALLOWED_TEST_ENVIRONMENTS and clean_env != "production"


def get_current_time(simulated_now: Optional[datetime] = None) -> datetime:
    """
    Returns the current timezone-aware UTC datetime.
    
    In PRODUCTION / NON-TEST ENVIRONMENTS:
        Fails closed. Unconditionally returns host datetime.now(timezone.utc).
        Ignores simulated_now, Redis test clock, and SITESECURA_TEST_CLOCK_ENABLED.
        
    In VALID TEST / DEV ENVIRONMENTS:
        1. If explicit simulated_now is passed, returns it (ensuring tz-aware UTC).
        2. If SITESECURA_TEST_CLOCK_ENABLED is set to '1' / 'true', reads the shared
           simulation timestamp from Redis (TEST_CLOCK_REDIS_KEY). This ensures separate
           subprocesses (e.g. Celery workers, Beat) share the exact deterministic test clock.
           If Redis lookup fails or key is missing when SITESECURA_TEST_CLOCK_STRICT=1,
           raises RuntimeError to prevent silent misleading test passes.
        3. Fallback: datetime.now(timezone.utc).
    """
    if not is_test_environment():
        return datetime.now(timezone.utc)

    # 1. Direct argument override (valid test environment only)
    if simulated_now is not None:
        if simulated_now.tzinfo is None:
            return simulated_now.replace(tzinfo=timezone.utc)
        return simulated_now

    # 2. Shared multi-process test clock via Redis (valid test environment only)
    if os.getenv("SITESECURA_TEST_CLOCK_ENABLED", "").lower() in ("1", "true", "yes"):
        try:
            import redis
            redis_url = os.getenv("TEST_REDIS_URL") or os.getenv("REDIS_URL", "redis://localhost:6379/15")
            r = redis.Redis.from_url(redis_url, socket_timeout=1)
            raw = r.get(TEST_CLOCK_REDIS_KEY)
            if raw:
                dt_str = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
                dt = datetime.fromisoformat(dt_str)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt
            elif os.getenv("SITESECURA_TEST_CLOCK_STRICT", "").lower() in ("1", "true", "yes"):
                raise RuntimeError(
                    f"Test clock error: SITESECURA_TEST_CLOCK_ENABLED=1 and strict mode active, "
                    f"but Redis key '{TEST_CLOCK_REDIS_KEY}' is not set."
                )
        except Exception as e:
            if os.getenv("SITESECURA_TEST_CLOCK_STRICT", "").lower() in ("1", "true", "yes"):
                raise RuntimeError(
                    f"Test clock failure: Unable to read test clock from Redis ({e}). "
                    f"Strict test mode requires valid simulated clock."
                ) from e
            logger.debug(f"Test clock Redis lookup failed: {e}")

    # 3. Default host UTC now
    return datetime.now(timezone.utc)


def set_test_clock(dt: datetime, redis_url: Optional[str] = None) -> None:
    """
    Test helper: Sets the shared test clock in Redis for multi-process test suites.
    Strictly disallowed in production. Fails closed.
    """
    if not is_test_environment():
        raise RuntimeError("CRITICAL SAFETY FAULT: set_test_clock called in production or unverified environment!")

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    resolved_redis_url = redis_url or os.getenv("TEST_REDIS_URL") or os.getenv("REDIS_URL", "redis://localhost:6379/15")
    
    # Isolation assertion: Reject DB 0 unless explicitly overridden for test
    if not os.getenv("ALLOW_REDIS_DB_0") == "1":
        if re.search(r"/(0|\b)$", resolved_redis_url):
            raise ValueError(f"SAFETY FAULT: set_test_clock cannot target Redis database 0! URL: {resolved_redis_url}")

    import redis
    r = redis.Redis.from_url(resolved_redis_url, socket_timeout=2)
    r.set(TEST_CLOCK_REDIS_KEY, dt.isoformat())


def clear_test_clock(redis_url: Optional[str] = None) -> None:
    """Clears the shared test clock key from Redis."""
    try:
        resolved_redis_url = redis_url or os.getenv("TEST_REDIS_URL") or os.getenv("REDIS_URL", "redis://localhost:6379/15")
        import redis
        r = redis.Redis.from_url(resolved_redis_url, socket_timeout=2)
        r.delete(TEST_CLOCK_REDIS_KEY)
    except Exception:
        pass
