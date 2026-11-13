"""
Test Suite: Clock Provider Production Safety & Multi-Process Synchronization
Tests fail-closed behavior, production immunity to overrides, multi-process synchronization,
strict error reporting, and isolation.

Test Cases:
1. Production mode with SITESECURA_TEST_CLOCK_ENABLED=1 and populated Redis key -> Unconditionally returns host UTC.
2. Production mode direct argument override -> Ignored; returns host UTC.
3. Unset/missing ENVIRONMENT variable -> Fails closed (treated as production/secure); overrides rejected.
4. Unexpected / typo ENVIRONMENT value (e.g. 'staging', 'qa', 'prod') -> Fails closed; overrides rejected.
5. set_test_clock() called in production or unverified environment -> Raises RuntimeError.
6. Test mode with SITESECURA_TEST_CLOCK_ENABLED=1 -> Reads simulation clock from Redis.
7. Test mode with Redis unavailable when strict mode is active -> Raises RuntimeError (does not silently hide failure).
8. Test mode with Redis unavailable when strict mode is off -> Falls back to host time with debug log.
9. Verify no HTTP endpoint in API routes exposes clock manipulation.
"""
import os
import sys
import uuid
import time
import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from app.core.clock import (
    get_current_time,
    set_test_clock,
    clear_test_clock,
    is_test_environment,
    TEST_CLOCK_REDIS_KEY,
    ALLOWED_TEST_ENVIRONMENTS,
)

TEST_REDIS_URL = "redis://127.0.0.1:6379/15"


@pytest.fixture(autouse=True)
def clean_clock_env(monkeypatch):
    """Ensures test environment variables are cleaned up between tests."""
    monkeypatch.setenv("TEST_REDIS_URL", TEST_REDIS_URL)
    # Clear test clock in Redis before and after each test
    clear_test_clock(redis_url=TEST_REDIS_URL)
    yield
    clear_test_clock(redis_url=TEST_REDIS_URL)


def test_production_mode_ignores_test_clock_enabled_and_redis(monkeypatch):
    """Confirm production mode ALWAYS returns host UTC even if SITESECURA_TEST_CLOCK_ENABLED=1 and Redis is populated."""
    # Temporarily allow test clock setting to seed Redis
    monkeypatch.setenv("ENVIRONMENT", "test")
    simulated = datetime(2035, 1, 1, 12, 0, tzinfo=timezone.utc)
    set_test_clock(simulated, redis_url=TEST_REDIS_URL)

    # Now switch to production environment
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("SITESECURA_TEST_CLOCK_ENABLED", "1")

    host_before = datetime.now(timezone.utc)
    clock_time = get_current_time()
    host_after = datetime.now(timezone.utc)

    # Must be close to real host time, NOT 2035!
    assert host_before <= clock_time <= host_after
    assert clock_time.year == host_before.year
    assert clock_time.year != 2035


def test_production_mode_ignores_direct_argument(monkeypatch):
    """Confirm production mode ignores direct simulated_now argument."""
    monkeypatch.setenv("ENVIRONMENT", "production")
    simulated = datetime(2040, 5, 5, 10, 0, tzinfo=timezone.utc)
    
    clock_time = get_current_time(simulated_now=simulated)
    assert clock_time.year != 2040
    assert abs((clock_time - datetime.now(timezone.utc)).total_seconds()) < 2.0


def test_unset_environment_fails_closed(monkeypatch):
    """A missing/unset ENVIRONMENT variable must fail closed (treated as production/secure)."""
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.setenv("SITESECURA_TEST_CLOCK_ENABLED", "1")

    assert is_test_environment() is False

    simulated = datetime(2050, 1, 1, 0, 0, tzinfo=timezone.utc)
    clock_time = get_current_time(simulated_now=simulated)
    
    # Overrides must be rejected
    assert clock_time.year != 2050
    assert abs((clock_time - datetime.now(timezone.utc)).total_seconds()) < 2.0


def test_unexpected_environment_fails_closed(monkeypatch):
    """An unexpected environment value (e.g. 'staging', 'qa', 'prod') must fail closed."""
    for invalid_env in ["staging", "qa", "prod", "uat", "preview", "unknown", ""]:
        monkeypatch.setenv("ENVIRONMENT", invalid_env)
        assert is_test_environment() is False
        simulated = datetime(2050, 1, 1, 0, 0, tzinfo=timezone.utc)
        clock_time = get_current_time(simulated_now=simulated)
        assert clock_time.year != 2050


def test_set_test_clock_raises_in_production(monkeypatch):
    """set_test_clock must raise a hard RuntimeError when called in production or unverified env."""
    monkeypatch.setenv("ENVIRONMENT", "production")
    simulated = datetime(2026, 11, 20, 12, 0, tzinfo=timezone.utc)
    with pytest.raises(RuntimeError, match="CRITICAL SAFETY FAULT"):
        set_test_clock(simulated, redis_url=TEST_REDIS_URL)

    monkeypatch.delenv("ENVIRONMENT", raising=False)
    with pytest.raises(RuntimeError, match="CRITICAL SAFETY FAULT"):
        set_test_clock(simulated, redis_url=TEST_REDIS_URL)


def test_test_environment_sync_via_redis(monkeypatch):
    """In valid test environment, clock retrieves shared timestamp from Redis."""
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("SITESECURA_TEST_CLOCK_ENABLED", "1")

    simulated = datetime(2027, 6, 15, 14, 30, tzinfo=timezone.utc)
    set_test_clock(simulated, redis_url=TEST_REDIS_URL)

    retrieved = get_current_time()
    assert retrieved == simulated


def test_test_clock_strict_mode_raises_on_missing_key(monkeypatch):
    """In test mode with SITESECURA_TEST_CLOCK_STRICT=1, missing Redis key raises RuntimeError."""
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("SITESECURA_TEST_CLOCK_ENABLED", "1")
    monkeypatch.setenv("SITESECURA_TEST_CLOCK_STRICT", "1")
    clear_test_clock(redis_url=TEST_REDIS_URL)

    with pytest.raises(RuntimeError, match="Test clock error"):
        get_current_time()


def test_test_clock_strict_mode_raises_on_redis_error(monkeypatch):
    """In test mode with strict active, connection failures raise RuntimeError instead of silent pass."""
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setenv("SITESECURA_TEST_CLOCK_ENABLED", "1")
    monkeypatch.setenv("SITESECURA_TEST_CLOCK_STRICT", "1")
    # Point to an unreachable Redis port to simulate crash
    monkeypatch.setenv("TEST_REDIS_URL", "redis://127.0.0.1:59999/15")

    with pytest.raises(RuntimeError, match="Test clock failure"):
        get_current_time()


def test_no_public_clock_endpoint():
    """Verify that no FastAPI router exposes any endpoint for setting or retrieving clock overrides."""
    from main import app
    for route in app.routes:
        path = getattr(route, "path", "")
        assert "clock" not in path.lower(), f"Forbidden clock route detected: {path}"
        assert "simulate_time" not in path.lower(), f"Forbidden time simulation route detected: {path}"
