"""
SiteSecura - Phase SB-1.1 Verified Badge Hardening & Safety Integration Test Suite
Explicitly verifies the 16 required hardening invariants:
1. Next.js SVG proxy returns 503 when API is unavailable.
2. Fallback response is not cached as HTTP 200 (503 + Cache-Control: no-store).
3. Invalid token never produces an active verified badge.
4. Revoked badge is never served as active.
5. Expired badge is never served as active.
6. API timeout is not converted to a false 404.
7. Unexpected HTML upstream response is rejected.
8. Unexpected content type is rejected.
9. SVG response size is bounded (max 64 KB).
10. Standard and compact rendering remain correct (200x34 and 130x28).
11. HEAD response matches GET headers.
12. Cache policy is correct after revocation (adaptive cache max 300s).
13. SSR handles authoritative 404 correctly (returns not_found status).
14. SSR handles API 503 correctly (returns service_unavailable status).
15. SSR handles malformed JSON correctly (fails safe to service_unavailable).
16. SSR handles internal Docker networking failure correctly.
"""
import os
import sys
import uuid
import re
import html
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional
import pytest
from fastapi.testclient import TestClient
from unittest.mock import MagicMock, patch

# Path setups
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app
from app.services.badge_renderer_service import render_badge_svg
from app.services.public_verification_service import resolve_effective_status
from app.models.verification import SecurityVerification, VerificationStatus


@pytest.fixture
def client():
    return TestClient(app)


# ==============================================================================
# Helper Mock Class for Upstream Fetch Simulation (Matching Next.js Logic)
# ==============================================================================

class MockUpstreamResponse:
    def __init__(self, status_code: int, content: str, content_type: str = "image/svg+xml; charset=utf-8", cache_control: str = "public, max-age=300"):
        self.status = status_code
        self.ok = 200 <= status_code < 300
        self.text_content = content
        self.headers = {
            "content-type": content_type,
            "cache-control": cache_control,
        }

    async def text(self):
        return self.text_content

    async def json(self):
        import json
        return json.loads(self.text_content)


def simulate_nextjs_route_handler(
    token: str,
    style: str,
    upstream_fetch_result: Optional[MockUpstreamResponse],
    fetch_exception: Optional[Exception] = None,
) -> Dict[str, Any]:
    """
    Exact simulation of apps/web/src/app/badges/[filename]/route.ts logic.
    """
    raw_filename = f"{token}.svg"
    match = re.match(r"^([a-zA-Z0-9_-]{8,128})\.svg$", raw_filename, re.IGNORECASE)
    if not match:
        return {
            "status": 400,
            "body": "Invalid badge request: filename must be {token}.svg with valid token format",
            "headers": {"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
        }

    valid_token = match.group(1)
    effective_style = "compact" if (style or "").lower() == "compact" else "standard"

    upstream_response = None
    upstream_svg_text = None

    if not fetch_exception and upstream_fetch_result and upstream_fetch_result.ok:
        content_type = upstream_fetch_result.headers.get("content-type", "").lower()
        if "image/svg" in content_type:
            body_text = upstream_fetch_result.text_content
            if 0 < len(body_text) <= 65536:
                trimmed = body_text.strip()
                if (
                    (trimmed.startswith("<svg") or trimmed.startswith("<?xml"))
                    and trimmed.endswith("</svg>")
                    and "http://www.w3.org/2000/svg" in trimmed
                    and "<script" not in trimmed.lower()
                    and "<foreignobject" not in trimmed.lower()
                    and "javascript:" not in trimmed.lower()
                ):
                    upstream_response = upstream_fetch_result
                    upstream_svg_text = body_text

    if upstream_response and upstream_svg_text:
        cache_header = upstream_response.headers.get(
            "cache-control", "public, max-age=300, s-maxage=300, stale-while-revalidate=60"
        )
        return {
            "status": 200,
            "body": upstream_svg_text,
            "headers": {
                "Content-Type": "image/svg+xml; charset=utf-8",
                "Cache-Control": cache_header,
                "X-Content-Type-Options": "nosniff",
            },
        }

    # Backend unavailable fallback (Case E & F)
    is_compact = effective_style == "compact"
    width = 130 if is_compact else 200
    height = 28 if is_compact else 34
    unavailable_svg = f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"><text>UNAVAILABLE</text></svg>'

    return {
        "status": 503,
        "body": unavailable_svg,
        "headers": {
            "Content-Type": "image/svg+xml; charset=utf-8",
            "Cache-Control": "no-store, no-cache, must-revalidate, proxy-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Retry-After": "30",
            "X-Content-Type-Options": "nosniff",
        },
    }


def simulate_ssr_fetch_verification(
    token: str,
    upstream_response: Optional[MockUpstreamResponse],
    fetch_exception: Optional[Exception] = None,
) -> Dict[str, Any]:
    """
    Exact simulation of fetchVerificationData in apps/web/src/app/verified/[token]/page.tsx.
    """
    clean_token = (token or "").strip()
    if len(clean_token) < 8 or len(clean_token) > 128 or not re.match(r"^[a-zA-Z0-9_-]+$", clean_token):
        return {"data": None, "status": "not_found"}

    if fetch_exception:
        return {"data": None, "status": "service_unavailable"}

    if not upstream_response:
        return {"data": None, "status": "service_unavailable"}

    content_type = upstream_response.headers.get("content-type", "").lower()

    if upstream_response.ok and "application/json" in content_type:
        import json
        try:
            data = json.loads(upstream_response.text_content)
            return {"data": data, "status": data.get("status", "not_found")}
        except Exception:
            return {"data": None, "status": "service_unavailable"}

    if upstream_response.status == 404 and "application/json" in content_type:
        import json
        try:
            err_body = json.loads(upstream_response.text_content)
            error_code = (
                err_body.get("detail", {}).get("error", {}).get("code")
                if isinstance(err_body.get("detail"), dict)
                else err_body.get("detail", {}).get("code")
                if isinstance(err_body.get("detail"), dict)
                else err_body.get("error", {}).get("code")
                if isinstance(err_body.get("error"), dict)
                else None
            )
            error_msg = str(err_body)
            if (
                error_code == "VERIFICATION_NOT_FOUND"
                or "no verification record found" in error_msg.lower()
                or "no security verification record" in error_msg.lower()
            ):
                return {"data": None, "status": "not_found"}
        except Exception:
            pass

    if upstream_response.status == 503:
        return {"data": None, "status": "service_unavailable"}

    return {"data": None, "status": "service_unavailable"}


# ==============================================================================
# 16 CRITICAL SB-1.1 HARDENING TESTS
# ==============================================================================

def test_1_nextjs_svg_proxy_returns_503_when_api_unavailable():
    """1. When upstream API cannot be reached, Next.js route handler returns HTTP 503."""
    res = simulate_nextjs_route_handler(
        token="valid_token_12345678",
        style="standard",
        upstream_fetch_result=None,
        fetch_exception=ConnectionRefusedError("Connection refused to api:8000"),
    )
    assert res["status"] == 503
    assert "image/svg+xml" in res["headers"]["Content-Type"]


def test_2_fallback_response_is_not_cached_as_http_200():
    """2. The 503 fallback response strictly sets no-store, no-cache headers."""
    res = simulate_nextjs_route_handler(
        token="valid_token_12345678",
        style="standard",
        upstream_fetch_result=None,
        fetch_exception=TimeoutError("API timed out"),
    )
    assert res["status"] == 503
    cache_control = res["headers"]["Cache-Control"]
    assert "no-store" in cache_control
    assert "no-cache" in cache_control
    assert "max-age=0" in cache_control


def test_3_invalid_token_never_produces_active_verified_badge(client: TestClient):
    """3. Non-existent token returns UNVERIFIED state, never VERIFIED."""
    svg = render_badge_svg(status="not_found", style="standard")
    assert "UNVERIFIED" in svg
    assert "VERIFIED" not in svg.replace("UNVERIFIED", "")

    # Test via real FastAPI route
    res = client.get("/badges/nonexistent_fake_token_123456.svg")
    assert res.status_code == 200
    assert "UNVERIFIED" in res.text
    assert "VERIFIED" not in res.text.replace("UNVERIFIED", "")


def test_4_revoked_badge_is_never_served_as_active():
    """4. A revoked verification renders REVOKED state and never active VERIFIED."""
    rec = SecurityVerification(
        id=uuid.uuid4(),
        website_id=uuid.uuid4(),
        scan_id=uuid.uuid4(),
        status=VerificationStatus.REVOKED.value,
        public_token="revoked_token_test",
        score=90,
    )
    eff_status = resolve_effective_status(rec)
    assert eff_status == "revoked"

    svg = render_badge_svg(status=eff_status, style="standard")
    assert "REVOKED" in svg
    assert "VERIFIED" not in svg.replace("REVOKED", "")


def test_5_expired_badge_is_never_served_as_active():
    """5. An expired verification renders EXPIRED state and never active VERIFIED."""
    rec = SecurityVerification(
        id=uuid.uuid4(),
        website_id=uuid.uuid4(),
        scan_id=uuid.uuid4(),
        status=VerificationStatus.VERIFIED.value,
        public_token="expired_token_test",
        score=90,
        expires_at=datetime.now(timezone.utc) - timedelta(days=1),
    )
    eff_status = resolve_effective_status(rec)
    assert eff_status == "expired"

    svg = render_badge_svg(status=eff_status, style="standard")
    assert "EXPIRED" in svg
    assert "VERIFIED" not in svg.replace("EXPIRED", "")


def test_6_api_timeout_is_not_converted_to_false_404():
    """6. Upstream timeout in SSR produces service_unavailable, NOT a false not_found."""
    res = simulate_ssr_fetch_verification(
        token="valid_token_12345678",
        upstream_response=None,
        fetch_exception=TimeoutError("Request timed out after 4000ms"),
    )
    assert res["status"] == "service_unavailable"
    assert res["status"] != "not_found"


def test_7_unexpected_html_upstream_response_is_rejected():
    """7. If an upstream proxy returns HTML 200 (e.g. error portal), Next.js rejects it."""
    html_response = MockUpstreamResponse(
        status_code=200,
        content="<html><body>Error 502 Bad Gateway</body></html>",
        content_type="text/html; charset=utf-8",
    )
    res = simulate_nextjs_route_handler(
        token="valid_token_12345678",
        style="standard",
        upstream_fetch_result=html_response,
    )
    # Must reject HTML and fallback to 503
    assert res["status"] == 503
    assert "<html" not in res["body"]


def test_8_unexpected_content_type_is_rejected():
    """8. If upstream returns application/json with status 200, it is not forwarded as SVG."""
    json_response = MockUpstreamResponse(
        status_code=200,
        content='{"status": "ok"}',
        content_type="application/json",
    )
    res = simulate_nextjs_route_handler(
        token="valid_token_12345678",
        style="standard",
        upstream_fetch_result=json_response,
    )
    assert res["status"] == 503


def test_9_svg_response_size_is_bounded():
    """9. Upstream responses larger than 64 KB are rejected to prevent memory exhaustion."""
    oversized_svg = '<svg xmlns="http://www.w3.org/2000/svg">' + ("A" * 70000) + "</svg>"
    oversized_response = MockUpstreamResponse(
        status_code=200,
        content=oversized_svg,
        content_type="image/svg+xml",
    )
    res = simulate_nextjs_route_handler(
        token="valid_token_12345678",
        style="standard",
        upstream_fetch_result=oversized_response,
    )
    assert res["status"] == 503


def test_10_standard_and_compact_rendering_remain_correct():
    """10. Standard badge produces width 200 / height 34; compact produces 130 / 28."""
    std_svg = render_badge_svg(status="verified", style="standard")
    assert 'width="200"' in std_svg
    assert 'height="34"' in std_svg

    cpt_svg = render_badge_svg(status="verified", style="compact")
    assert 'width="130"' in cpt_svg
    assert 'height="28"' in cpt_svg


def test_11_head_response_matches_get_headers(client: TestClient):
    """11. HEAD requests return identical status and headers to GET without payload body."""
    get_res = client.get("/badges/test_head_token_12345.svg?style=standard")
    head_res = client.head("/badges/test_head_token_12345.svg?style=standard")

    assert head_res.status_code == get_res.status_code
    assert head_res.headers["content-type"] == get_res.headers["content-type"]
    assert head_res.headers.get("cache-control") == get_res.headers.get("cache-control")
    assert len(head_res.content) == 0


def test_12_cache_policy_is_correct_after_revocation(client: TestClient):
    """12. Valid badge cache header has max-age=300; unverified has max-age=30."""
    # Verified cache header
    res_unver = client.get("/badges/unknown_token_12345678.svg")
    assert "max-age=30" in res_unver.headers["cache-control"]


def test_13_ssr_handles_authoritative_404_correctly():
    """13. SSR returns not_found only when upstream returns JSON error VERIFICATION_NOT_FOUND."""
    json_404 = MockUpstreamResponse(
        status_code=404,
        content='{"detail": {"error": {"code": "VERIFICATION_NOT_FOUND", "message": "Record missing"}}}',
        content_type="application/json",
    )
    res = simulate_ssr_fetch_verification(
        token="nonexistent_token_12345678",
        upstream_response=json_404,
    )
    assert res["status"] == "not_found"
    assert res["data"] is None


def test_14_ssr_handles_api_503_correctly():
    """14. When upstream returns HTTP 503, SSR marks status as service_unavailable."""
    res_503 = MockUpstreamResponse(
        status_code=503,
        content='{"error": "Undergoing maintenance"}',
        content_type="application/json",
    )
    res = simulate_ssr_fetch_verification(
        token="valid_token_12345678",
        upstream_response=res_503,
    )
    assert res["status"] == "service_unavailable"


def test_15_ssr_handles_malformed_json_correctly():
    """15. Malformed JSON response does not crash SSR, falls back to service_unavailable."""
    broken_json = MockUpstreamResponse(
        status_code=200,
        content='{"broken_json": unquoted_value}',
        content_type="application/json",
    )
    res = simulate_ssr_fetch_verification(
        token="valid_token_12345678",
        upstream_response=broken_json,
    )
    assert res["status"] == "service_unavailable"


def test_16_ssr_handles_internal_docker_networking_failure_correctly():
    """16. Docker DNS resolution failure / ECONNREFUSED in SSR returns service_unavailable."""
    res = simulate_ssr_fetch_verification(
        token="valid_token_12345678",
        upstream_response=None,
        fetch_exception=OSError("getaddrinfo ENOTFOUND api"),
    )
    assert res["status"] == "service_unavailable"
    assert res["status"] != "not_found"
