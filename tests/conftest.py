"""
Global pytest network isolation and email credential hygiene fixtures.
Guarantees automated tests never issue real outbound emails, SMTP connections,
or unintended external HTTP calls — even when developer `.env` files hold live keys.
"""
import os
import sys
import smtplib
from urllib.parse import urlparse
import pytest
import requests
import httpx
import resend

# Ensure repository root and apps/api are always importable
_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT_DIR = os.path.abspath(os.path.join(_TESTS_DIR, ".."))
_API_DIR = os.path.join(_ROOT_DIR, "apps", "api")
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from app.core.config import settings
from app.services.email_providers import set_email_provider


_ORIGINAL_RESEND_EMAILS_SEND = resend.Emails.send
_ALLOWED_LOCAL_TEST_HOSTS = frozenset({"localhost", "127.0.0.1", "::1", "testserver", ""})


def _is_local_test_url(raw_url: str) -> bool:
    if not raw_url:
        return True
    parsed = urlparse(str(raw_url))
    host = (parsed.hostname or "").lower()
    return host in _ALLOWED_LOCAL_TEST_HOSTS


@pytest.fixture(autouse=True)
def _enforce_email_and_network_isolation(monkeypatch):
    """
    Blocks unmocked outbound Resend API calls, external HTTP requests, and SMTP sockets.
    Scrubs developer `.env` email credentials from runtime `settings` for test determinism.
    """
    # 1. Neutralize developer `.env` email secrets in runtime singleton settings
    monkeypatch.setattr(settings, "RESEND_API_KEY", None)
    monkeypatch.setattr(settings, "RESEND_WEBHOOK_SECRET", None)
    monkeypatch.setattr(settings, "EMAIL_HASH_SECRET", "pytest-isolated-hmac-email-secret-32bytes")

    # Reset cached email provider and in-process dedup set cleanly
    set_email_provider(None)
    try:
        from app.tasks.email_tasks import clear_idempotency_cache
        clear_idempotency_cache()
    except Exception:
        pass

    # 2. Block unmocked Resend SDK sends
    def _blocked_resend_send(*args, **kwargs):
        raise RuntimeError(
            "Network isolation guard: unmocked resend.Emails.send() call is prohibited in automated tests."
        )

    monkeypatch.setattr(resend.Emails, "send", _blocked_resend_send)

    # 3. Block all SMTP socket connections
    def _blocked_smtp(*args, **kwargs):
        raise RuntimeError(
            "Network isolation guard: SMTP connections are prohibited in automated tests."
        )

    monkeypatch.setattr(smtplib, "SMTP", _blocked_smtp)
    monkeypatch.setattr(smtplib, "SMTP_SSL", _blocked_smtp)

    # 4. Block unmocked external HTTP requests via `requests`
    orig_requests_request = requests.Session.request

    def _guarded_requests_request(self, method, url, *args, **kwargs):
        if not _is_local_test_url(str(url)):
            raise RuntimeError(
                f"Network isolation guard: unmocked external HTTP request blocked ({method} {url})."
            )
        return orig_requests_request(self, method, url, *args, **kwargs)

    monkeypatch.setattr(requests.Session, "request", _guarded_requests_request)

    # 5. Block unmocked external HTTP requests via `httpx` (preserving TestClient / ASGITransport / MockTransport)
    orig_httpx_sync_send = httpx.Client.send
    orig_httpx_async_send = httpx.AsyncClient.send

    def _guarded_httpx_send(self, request, *args, **kwargs):
        transport_name = type(getattr(self, "_transport", None)).__name__
        if transport_name in ("HTTPTransport",) and not _is_local_test_url(str(request.url)):
            raise RuntimeError(
                f"Network isolation guard: unmocked external httpx request blocked ({request.method} {request.url})."
            )
        return orig_httpx_sync_send(self, request, *args, **kwargs)

    async def _guarded_httpx_async_send(self, request, *args, **kwargs):
        transport_name = type(getattr(self, "_transport", None)).__name__
        if transport_name in ("AsyncHTTPTransport",) and not _is_local_test_url(str(request.url)):
            raise RuntimeError(
                f"Network isolation guard: unmocked external async httpx request blocked ({request.method} {request.url})."
            )
        return await orig_httpx_async_send(self, request, *args, **kwargs)

    monkeypatch.setattr(httpx.Client, "send", _guarded_httpx_send)
    monkeypatch.setattr(httpx.AsyncClient, "send", _guarded_httpx_async_send)

    yield

    set_email_provider(None)
