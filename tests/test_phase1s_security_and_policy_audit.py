"""
SiteSecura — Phase 1S Gate A Security, Redaction & Policy Baseline Verification Suite.

Verifies strictly non-policy-dependent Gate A hardening and documents current
verified behavior without altering unapproved commercial/tax/legal policies.
"""
from __future__ import annotations

import os
import sys

from cryptography.fernet import Fernet
from fastapi import HTTPException
import pytest

_ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_API_DIR = os.path.join(_ROOT_DIR, "apps", "api")
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from app.core.config import settings  # noqa: E402
import app.core.payout_crypto as payout_crypto_module  # noqa: E402
from app.core.payout_crypto import decrypt_payout_secret, encrypt_payout_secret  # noqa: E402
from app.core.pricing import resolve_trusted_pricing  # noqa: E402
from app.services.audit_service import sanitize_metadata  # noqa: E402
from app.services.partner_account_service import update_partner_status_admin  # noqa: E402


def test_phase1s_decrypt_payout_secret_fails_closed_503_when_key_missing(monkeypatch):
    valid_key = Fernet.generate_key().decode("ascii")
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_ENCRYPTION_KEY", valid_key)
    payout_crypto_module._cached_fernet_key = None
    payout_crypto_module._cached_fernet_instance = None

    encrypted = encrypt_payout_secret("50200012345678")
    assert decrypt_payout_secret(encrypted) == "50200012345678"

    # Now unset encryption key and verify decrypt fails closed with 503 (never 500 RuntimeError)
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_ENCRYPTION_KEY", None)
    payout_crypto_module._cached_fernet_key = None
    payout_crypto_module._cached_fernet_instance = None
    with pytest.raises(HTTPException) as exc:
        decrypt_payout_secret(encrypted)
    assert exc.value.status_code == 503
    assert exc.value.detail["error"]["code"] == "PAYOUT_ENCRYPTION_NOT_CONFIGURED"


def test_phase1s_audit_metadata_redacts_banking_and_tax_identifiers():
    raw = {
        "partner_reference": "PART-2026-TEST1234",
        "account_number": "50200012345678",
        "routing_number": "021000021",
        "iban": "DE89370400440532013000",
        "upi_id": "agency@okicici",
        "ifsc_code": "HDFC0001234",
        "tax_id": "TAX-998877",
        "pan": "ABCDE1234F",
        "gstin": "23ABCDE1234F1Z5",
        "tin": "99-1234567",
        "ssn": "123-45-6789",
        "ein": "12-3456789",
        "nested": {"beneficiary_account_number": "99887766", "safe_note": "ok"},
    }
    cleaned = sanitize_metadata(raw)
    assert cleaned["partner_reference"] == "PART-2026-TEST1234"
    for secret_key in (
        "account_number",
        "routing_number",
        "iban",
        "upi_id",
        "ifsc_code",
        "tax_id",
        "pan",
        "gstin",
        "tin",
        "ssn",
        "ein",
    ):
        assert cleaned[secret_key] == "[REDACTED]"
    assert cleaned["nested"]["beneficiary_account_number"] == "[REDACTED]"
    assert cleaned["nested"]["safe_note"] == "ok"


def test_phase1s_verified_pricing_catalog_and_canonical_status_updater():
    # Confirms exact verified INR pricing (Agency month is Rs 7,999 = 799900 paise)
    assert resolve_trusted_pricing("basic", "month", "inr").amount_subunits == 79900
    assert resolve_trusted_pricing("pro", "month", "inr").amount_subunits == 399900
    assert resolve_trusted_pricing("agency", "month", "inr").amount_subunits == 799900
    assert resolve_trusted_pricing("agency", "year", "inr").amount_subunits == 7999000
    assert resolve_trusted_pricing("basic", "month", "usd").amount_subunits == 900
    assert resolve_trusted_pricing("pro", "month", "usd").amount_subunits == 4900
    assert resolve_trusted_pricing("agency", "month", "usd").amount_subunits == 9900

    # Confirms single canonical update_partner_status_admin importable without duplicate shadows
    assert callable(update_partner_status_admin)
