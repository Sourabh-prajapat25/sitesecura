import os
import sys
import pytest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath("apps/api"))

from app.core.config import (
    _API_ROOT_DIR,
    _REPO_ROOT_DIR,
    DEPRECATED_OR_UNAVAILABLE_GROQ_MODELS,
    Settings,
    is_valid_model_name,
    settings,
)
from app.services.ai.base import (
    AIPermanentClientException,
    AIProvider,
    AIResponse,
    classify_http_status_error,
)
from app.services.ai.gemini_provider import GeminiProvider
from app.services.ai.groq_provider import GroqProvider
from app.services.ai.orchestrator import AIOrchestrator
from app.services.ai.resilience import AICooldownManager

# Import Alembic helper directly without connecting to a DB
import importlib.util
from pathlib import Path

_ALEMBIC_ENV_PATH = Path("apps/api/alembic/env.py").resolve()


def test_config_verified_model_defaults_and_validation_rules():
    """Verify A8-02/A8-04 Settings defaults, env_file anchors, and validate_ai_configuration."""
    clean = Settings(_env_file=None)
    assert clean.GROQ1_MODEL == "openai/gpt-oss-120b"
    assert clean.GROQ2_MODEL == "openai/gpt-oss-20b"
    assert clean.GEMINI_MODEL == "gemini-3.6-flash"
    assert clean.GROQ1_MODEL not in DEPRECATED_OR_UNAVAILABLE_GROQ_MODELS
    assert clean.GROQ2_MODEL not in DEPRECATED_OR_UNAVAILABLE_GROQ_MODELS

    # Explicit deterministic env_file ordering: repo root .env -> apps/api/.env
    env_files = Settings.model_config["env_file"]
    assert env_files == (str(_REPO_ROOT_DIR / ".env"), str(_API_ROOT_DIR / ".env"))

    # Empty or placeholder models with a configured API key must fail loudly (never leak key)
    secret_sample = "gsk_super_secret_should_never_leak_99999"
    bad_empty = Settings(
        _env_file=None,
        AI_ENABLED=True,
        GROQ1_API_KEY=secret_sample,
        GROQ1_MODEL="   ",
    )
    with pytest.raises(ValueError) as exc_info:
        bad_empty.validate_ai_configuration(strict=False)
    assert "GROQ1_MODEL" in str(exc_info.value)
    assert secret_sample not in str(exc_info.value)

    bad_placeholder = Settings(
        _env_file=None,
        AI_ENABLED=True,
        GROQ2_API_KEY=secret_sample,
        GROQ2_MODEL="your-model-placeholder",
    )
    with pytest.raises(ValueError):
        bad_placeholder.validate_ai_configuration(strict=False)

    # Known unavailable Groq model emits warning in non-strict mode and ValueError in strict mode
    stale = Settings(
        _env_file=None,
        AI_ENABLED=True,
        GROQ1_API_KEY=secret_sample,
        GROQ1_MODEL="llama-3.3-70b-versatile",
    )
    warnings = stale.validate_ai_configuration(strict=False)
    assert any("llama-3.3-70b-versatile" in w for w in warnings)
    assert secret_sample not in " ".join(warnings)
    with pytest.raises(ValueError):
        stale.validate_ai_configuration(strict=True)


@pytest.mark.asyncio
async def test_provider_validate_ready_rejects_empty_and_placeholder_models_without_http():
    """Providers must reject empty/invalid model strings before making upstream HTTP calls."""
    assert is_valid_model_name("openai/gpt-oss-120b") is True
    assert is_valid_model_name("gemini-3.6-flash") is True
    assert is_valid_model_name("") is False
    assert is_valid_model_name("   ") is False
    assert is_valid_model_name("your-model-id") is False
    assert is_valid_model_name("model with spaces") is False

    secret_groq = "gsk_fake_test_secret_12345"
    g = GroqProvider(name="groq1", model="", api_key=secret_groq)
    try:
        with pytest.raises(AIPermanentClientException) as g_exc:
            await g.generate(prompt="hello", system_prompt="sys")
        assert g_exc.value.error_category == "model_not_found"
        assert secret_groq not in str(g_exc.value)
    finally:
        await g.aclose()

    secret_gem = "AIzaSyFakeSecretValue123456"
    gem = GeminiProvider(name="gemini", model="   ", api_key=secret_gem)
    assert gem.model == ""
    try:
        with pytest.raises(AIPermanentClientException) as gem_exc:
            await gem.generate(prompt="hello", system_prompt="sys")
        assert gem_exc.value.error_category == "model_not_found"
        assert secret_gem not in str(gem_exc.value)
    finally:
        await gem.aclose()

    gem_default = GeminiProvider(api_key="test-key")
    try:
        assert gem_default.model == settings.GEMINI_MODEL
    finally:
        await gem_default.aclose()


def test_classify_http_status_error_model_not_found_on_404_and_400_with_cooldown():
    """Both HTTP 404 model_not_found and HTTP 400 model_decommissioned classify cleanly and cool down."""
    err_404 = classify_http_status_error(
        "groq1",
        "Groq",
        404,
        '{"error":{"message":"The model `llama-3.3-70b-versatile` does not exist","code":"model_not_found","key":"gsk_leak_1234567890"}}',
    )
    assert isinstance(err_404, AIPermanentClientException)
    assert err_404.error_category == "model_not_found"
    assert err_404.retryable is False
    assert "gsk_leak_1234567890" not in err_404.message

    err_400 = classify_http_status_error(
        "groq1",
        "Groq",
        400,
        '{"error":{"message":"The model has been decommissioned","code":"model_decommissioned"}}',
    )
    assert isinstance(err_400, AIPermanentClientException)
    assert err_400.error_category == "model_not_found"
    assert err_400.retryable is False

    err_400_payload = classify_http_status_error(
        "groq1",
        "Groq",
        400,
        '{"error":{"message":"Invalid temperature range","code":"invalid_request_error"}}',
    )
    assert err_400_payload.error_category == "invalid_request"

    err_404_generic = classify_http_status_error(
        "groq1",
        "Groq",
        404,
        '{"error":{"message":"Route not found","code":"not_found"}}',
    )
    assert err_404_generic.error_category == "not_found"

    cd = AICooldownManager()
    decision_mnf = cd.classify_error(err_404)
    assert decision_mnf.apply_cooldown is True
    assert decision_mnf.failure_threshold == 1
    assert decision_mnf.category == "model_not_found"

    decision_bad_req = cd.classify_error(err_400_payload)
    assert decision_bad_req.apply_cooldown is False


class _ScriptedAIProvider(AIProvider):
    def __init__(self, name: str, model: str, outcome):
        super().__init__(name=name, model=model, api_key=f"sk_test_{name}")
        self.outcome = outcome
        self.calls = 0

    async def generate(self, prompt: str, system_prompt: str, temperature: float = 0.2, max_tokens: int = 2000, response_format_json: bool = True) -> AIResponse:
        self.calls += 1
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome

    async def health_check(self) -> bool:
        return True


@pytest.mark.asyncio
async def test_orchestrator_model_not_found_cools_primary_and_falls_back_to_groq2():
    """Primary model_not_found triggers immediate primary cooldown and clean fallback without retries."""
    from app.services.ai.base import AllProvidersFailedException

    async def no_redis():
        return None

    orch = AIOrchestrator()
    orch.cooldowns = AICooldownManager(redis_getter=no_redis)
    mnf_err = classify_http_status_error(
        "groq1",
        "Groq",
        404,
        '{"error":{"message":"The model `llama-3.3-70b-versatile` does not exist","code":"model_not_found"}}',
    )
    p1 = _ScriptedAIProvider("groq1", "llama-3.3-70b-versatile", mnf_err)
    p2 = _ScriptedAIProvider(
        "groq2",
        "openai/gpt-oss-20b",
        AIResponse(content='{"summary": "fallback ok", "what_we_found": "missing"}', provider_used="groq2", model_used="openai/gpt-oss-20b"),
    )
    orch.providers = {"groq1": p1, "groq2": p2}

    with patch("app.services.ai.orchestrator.settings.AI_PROVIDER_ORDER", "groq1,groq2"), \
         patch("app.services.ai.orchestrator.settings.AI_ENABLE_FALLBACK", True), \
         patch("app.services.ai.orchestrator.settings.AI_MAX_RETRIES", 2):
        resp = await orch.generate_with_fallback(prompt="p", system_prompt="s", check_cache=False)
        assert resp.provider_used == "groq2"
        assert resp.model_used == "openai/gpt-oss-20b"
        assert resp.fallback_used is True
        assert p1.calls == 1  # Never retried on model_not_found
        assert p2.calls == 1
        assert await orch.cooldowns.get_cooldown_remaining("groq1") > 0

        # Second call skips cooled-down groq1 immediately
        resp2 = await orch.generate_with_fallback(prompt="p2", system_prompt="s", check_cache=False)
        assert resp2.provider_used == "groq2"
        assert p1.calls == 1
        assert p2.calls == 2

    # When fallback is disabled, model_not_found on primary fails without invoking secondary
    orch_no_fb = AIOrchestrator()
    orch_no_fb.cooldowns = AICooldownManager(redis_getter=no_redis)
    p1_nf = _ScriptedAIProvider("groq1", "llama-3.3-70b-versatile", mnf_err)
    p2_nf = _ScriptedAIProvider(
        "groq2",
        "openai/gpt-oss-20b",
        AIResponse(content='{"ok": true}', provider_used="groq2", model_used="openai/gpt-oss-20b"),
    )
    orch_no_fb.providers = {"groq1": p1_nf, "groq2": p2_nf}
    with patch("app.services.ai.orchestrator.settings.AI_PROVIDER_ORDER", "groq1,groq2"), \
         patch("app.services.ai.orchestrator.settings.AI_ENABLE_FALLBACK", False), \
         patch("app.services.ai.orchestrator.settings.AI_MAX_RETRIES", 2):
        with pytest.raises(AllProvidersFailedException):
            await orch_no_fb.generate_with_fallback(prompt="p", system_prompt="s", check_cache=False)
        assert p1_nf.calls == 1
        assert p2_nf.calls == 0


def test_alembic_version_width_helper_dialect_behavior():
    """_ensure_postgresql_alembic_version_width executes DDL only on PostgreSQL and commits cleanly."""
    from types import SimpleNamespace
    from sqlalchemy import create_engine

    # Extract function directly from alembic/env.py AST/module source without triggering context.is_offline_mode()
    source = _ALEMBIC_ENV_PATH.read_text(encoding="utf-8")
    ns: dict = {}
    from sqlalchemy import text as sa_text
    from sqlalchemy.engine import Connection

    exec("from typing import Any\n", ns)
    ns["text"] = sa_text
    ns["Connection"] = Connection
    start = source.index("def _ensure_postgresql_alembic_version_width")
    end = source.index("def do_run_migrations")
    exec(source[start:end], ns)
    helper = ns["_ensure_postgresql_alembic_version_width"]

    # Non-PostgreSQL (e.g. SQLite) is a no-op
    sqlite_engine = create_engine("sqlite:///:memory:")
    with sqlite_engine.connect() as conn:
        helper(conn)
    sqlite_engine.dispose()

    # Fake PostgreSQL connection outside tx executes DO $$ block and commits
    executed = []
    committed = []

    class FakePgConn:
        dialect = SimpleNamespace(name="postgresql")

        def in_transaction(self):
            return False

        def execute(self, stmt):
            executed.append(str(stmt))

        def commit(self):
            committed.append(True)

    helper(FakePgConn())
    assert len(executed) == 1
    assert "VARCHAR(128)" in executed[0]
    assert "ALTER COLUMN version_num TYPE VARCHAR(128)" in executed[0]
    assert committed == [True]
