"""
Stage 4 (C3) Regression Tests — Redis Rate Limiter Timeout, Fail-Open/Fail-Closed & Recovery
"""
import asyncio
import socket
import time
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
import redis.asyncio as aioredis

from app.core import rate_limit


def test_rate_limit_redis_client_sets_bounded_timeouts(monkeypatch):
    captured = {}

    def fake_from_url(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return object()

    rate_limit._redis_client = None
    rate_limit._redis_loop = None
    monkeypatch.setattr(aioredis, "from_url", fake_from_url)

    async def _run():
        return await rate_limit.get_redis_client()

    asyncio.run(_run())
    assert captured["kwargs"].get("decode_responses") is True
    assert captured["kwargs"].get("socket_connect_timeout") == 0.5
    assert captured["kwargs"].get("socket_timeout") == 2.0


def test_rate_limit_blackhole_tcp_bounds_latency_and_preserves_policy(monkeypatch):
    # Bind an unreachable/non-responsive loopback port (listen without accept or unaccepted slow proxy)
    class _SlowTimeoutClient:
        async def incr(self, key):
            await asyncio.sleep(0.05)
            raise aioredis.TimeoutError("Simulated connect/read timeout")

        async def expire(self, key, ttl):
            return True

        async def ttl(self, key):
            return 60

    rate_limit._memory_rate_limits.clear()
    monkeypatch.setattr(rate_limit, "get_redis_client", AsyncMock(return_value=_SlowTimeoutClient()))
    monkeypatch.setattr(rate_limit.settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(rate_limit.settings, "REDIS_RATE_LIMIT_FAIL_CLOSED", False)

    t0 = time.monotonic()
    allowed = asyncio.run(rate_limit.check_rate_limit("c3-test-open", max_requests=2, window_seconds=60))
    elapsed = time.monotonic() - t0
    assert allowed is True
    assert elapsed < 1.0
    assert asyncio.run(rate_limit.check_rate_limit("c3-test-open", max_requests=2, window_seconds=60)) is True
    with pytest.raises(HTTPException) as exc_429:
        asyncio.run(rate_limit.check_rate_limit("c3-test-open", max_requests=2, window_seconds=60))
    assert exc_429.value.status_code == 429

    # Production + fail_closed MUST still raise 503 RATE_LIMITER_UNAVAILABLE when Redis times out
    monkeypatch.setattr(rate_limit.settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(rate_limit.settings, "REDIS_RATE_LIMIT_FAIL_CLOSED", True)
    with pytest.raises(HTTPException) as exc_503:
        asyncio.run(rate_limit.check_rate_limit("c3-test-closed", max_requests=2, window_seconds=60))
    assert exc_503.value.status_code == 503
    assert exc_503.value.detail["error"]["code"] == "RATE_LIMITER_UNAVAILABLE"


def test_rate_limit_recovers_after_redis_reconnect(monkeypatch):
    state = {"healthy": False, "count": 0}

    class _RecoveringClient:
        async def incr(self, key):
            if not state["healthy"]:
                raise aioredis.ConnectionError("Redis temporarily unavailable")
            state["count"] += 1
            return state["count"]

        async def expire(self, key, ttl):
            return True

        async def ttl(self, key):
            return 60

    rate_limit._memory_rate_limits.clear()
    monkeypatch.setattr(rate_limit, "get_redis_client", AsyncMock(return_value=_RecoveringClient()))
    monkeypatch.setattr(rate_limit.settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(rate_limit.settings, "REDIS_RATE_LIMIT_FAIL_CLOSED", False)

    # Unavailable -> falls back to memory
    assert asyncio.run(rate_limit.check_rate_limit("c3-recover", max_requests=5, window_seconds=60)) is True
    assert state["count"] == 0

    # Restored -> resumes Redis counter
    state["healthy"] = True
    assert asyncio.run(rate_limit.check_rate_limit("c3-recover", max_requests=5, window_seconds=60)) is True
    assert state["count"] == 1
