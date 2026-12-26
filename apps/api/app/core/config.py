"""
Scanly API - Core Settings & Configuration
Loads environment variables using Pydantic Settings with secure defaults.
"""
from email.utils import parseaddr
import ipaddress
from pathlib import Path
from typing import Any, List, Optional
from urllib.parse import urlparse
from email_validator import validate_email, EmailNotValidError
from pydantic import AnyHttpUrl, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def parse_bool_flag(value: Any, default: bool = False) -> bool:
    """Strictly parses booleans from env/string flags without treating 'false' as truthy."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        norm = value.strip().lower()
        if norm in ("1", "true", "yes", "on"):
            return True
        if norm in ("0", "false", "no", "off", ""):
            return False
        raise ValueError(f"Invalid boolean flag value: {value!r}")
    raise ValueError(f"Invalid boolean flag type: {type(value).__name__}")


_CONFIG_FILE_PATH = Path(__file__).resolve()
_API_ROOT_DIR = (
    _CONFIG_FILE_PATH.parents[2]
    if len(_CONFIG_FILE_PATH.parents) > 2
    else _CONFIG_FILE_PATH.parent
)
_REPO_ROOT_DIR = (
    _CONFIG_FILE_PATH.parents[4]
    if len(_CONFIG_FILE_PATH.parents) > 4
    else _API_ROOT_DIR.parent
)

DEPRECATED_OR_UNAVAILABLE_GROQ_MODELS: tuple[str, ...] = (
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
)
_MODEL_PLACEHOLDER_MARKERS: tuple[str, ...] = (
    "your-",
    "placeholder",
    "changeme",
    "replace-in-production",
    "<model",
)

_RESEND_PLACEHOLDER_MARKERS: tuple[str, ...] = (
    "placeholder",
    "never_use",
    "changeme",
    "your_",
    "your-",
    "example",
    "replace_with",
    "replace-in-production",
    "generate_",
    "generate-",
    "unique_random",
    "xxx",
)

_SENSITIVE_SETTINGS_FIELDS: frozenset[str] = frozenset(
    {
        "SECRET_KEY",
        "DATABASE_URL",
        "DATABASE_URL_SYNC",
        "REDIS_URL",
        "CELERY_BROKER_URL",
        "CELERY_RESULT_BACKEND",
        "FIREBASE_PRIVATE_KEY",
        "STRIPE_SECRET_KEY",
        "STRIPE_WEBHOOK_SECRET",
        "DODO_API_KEY",
        "DODO_WEBHOOK_SECRET",
        "RAZORPAY_KEY_ID",
        "RAZORPAY_KEY_SECRET",
        "RAZORPAY_WEBHOOK_SECRET",
        "RESEND_API_KEY",
        "RESEND_WEBHOOK_SECRET",
        "EMAIL_HASH_SECRET",
        "GROQ1_API_KEY",
        "GROQ2_API_KEY",
        "GEMINI_API_KEY",
        "PARTNER_PAYOUT_ENCRYPTION_KEY",
        "BLOG_REVALIDATE_SECRET",
        "FEATURED_BADGES_REVALIDATE_SECRET",
    }
)


def is_placeholder_or_invalid_resend_key(api_key: Optional[str]) -> bool:
    """
    Returns True if a Resend API key is missing, whitespace-only, malformed,
    or contains placeholder markers (e.g. NEVER_USE / placeholder / your_ / example).
    """
    if not api_key or not isinstance(api_key, str):
        return True
    cleaned = api_key.strip()
    if len(cleaned) < 8 or any(ch.isspace() for ch in cleaned):
        return True
    lowered = cleaned.lower()
    if any(marker in lowered for marker in _RESEND_PLACEHOLDER_MARKERS):
        return True
    if not cleaned.startswith("re_"):
        return True
    return False


def is_placeholder_or_invalid_resend_webhook_secret(webhook_secret: Optional[str]) -> bool:
    """
    Returns True if a Resend Svix webhook signing secret is missing, whitespace-containing,
    contains placeholder markers, lacks the `whsec_` prefix, or fails base64 decoding.
    """
    import base64

    if not webhook_secret or not isinstance(webhook_secret, str):
        return True
    cleaned = webhook_secret.strip()
    if len(cleaned) < 16 or any(ch.isspace() for ch in cleaned):
        return True
    lowered = cleaned.lower()
    if any(marker in lowered for marker in _RESEND_PLACEHOLDER_MARKERS):
        return True
    if not cleaned.startswith("whsec_"):
        return True
    b64_part = cleaned[6:]
    try:
        raw = base64.b64decode(b64_part, validate=True)
    except Exception:
        return True
    return len(raw) < 16


def is_valid_model_name(model_name: Optional[str]) -> bool:
    """Return True when a configured model identifier is non-empty and non-placeholder."""
    candidate = (model_name or "").strip()
    if len(candidate) < 2:
        return False
    if any(ch.isspace() for ch in candidate):
        return False
    lowered = candidate.lower()
    return not any(marker in lowered for marker in _MODEL_PLACEHOLDER_MARKERS)


class Settings(BaseSettings):
    ENVIRONMENT: str = "development"
    APP_NAME: str = "SiteSecura"
    API_URL: str = "http://localhost:8000"
    NEXT_PUBLIC_APP_URL: str = "http://localhost:3000"
    SECRET_KEY: str = Field(
        default="development-secret-key-scanly-replace-in-production",
        repr=False,
    )
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # PostgreSQL Database URL
    DATABASE_URL: str = Field(
        default="postgresql+asyncpg://scanly:scanly_dev_password@localhost:5432/scanly",
        repr=False,
    )
    DATABASE_URL_SYNC: str = Field(
        default="postgresql+psycopg2://scanly:scanly_dev_password@localhost:5432/scanly",
        repr=False,
    )

    # Redis & Background Workers
    REDIS_URL: str = Field(default="redis://localhost:6379/0", repr=False)
    CELERY_BROKER_URL: str = Field(default="redis://localhost:6379/0", repr=False)
    CELERY_RESULT_BACKEND: str = Field(default="redis://localhost:6379/0", repr=False)
    REDIS_RATE_LIMIT_FAIL_CLOSED: bool = False

    # Scanner Settings
    SCANNER_MODE: str = "real"  # "real" or "fixture"
    SCANNER_TIMEOUT_SECONDS: float = 10.0
    SCANNER_CONNECT_TIMEOUT: float = 5.0
    SCANNER_READ_TIMEOUT: float = 5.0
    SCANNER_WRITE_TIMEOUT: float = 5.0
    SCANNER_POOL_TIMEOUT: float = 5.0
    SCANNER_MAX_REDIRECTS: int = 5
    SCANNER_MAX_RESPONSE_BYTES: int = 1048576
    SCANNER_DNS_NAMESERVERS: Optional[str] = None
    SCANNER_DNS_ALLOW_PUBLIC_FALLBACK: bool = True
    SCANNER_DNS_FALLBACK_NAMESERVERS: str = "1.1.1.1,8.8.8.8"
    SCANNER_DNS_PER_SERVER_TIMEOUT: float = 0.7
    SCANNER_DNS_QUERY_TIMEOUT: float = 2.5
    ENABLE_NMAP: bool = False

    # Security Badge Settings
    SECURITY_BADGE_MINIMUM_SCORE: int = 70

    # Monitoring Incident & Team Invitation Policies (EMAIL-6)
    MONITORING_DOWN_CONFIRMATION_THRESHOLD: int = 2
    TEAM_INVITATION_EXPIRY_HOURS: int = 72

    # Agency Partner Account & Invitation Policies (Phase 1D)
    PARTNER_INVITATION_EXPIRY_HOURS: int = 168  # 7 days
    PARTNER_INVITATION_RESEND_COOLDOWN_SECONDS: int = 60

    # Agency Partner Referrals & Customer Confirmation Policies (Phase 1E)
    PARTNER_REFERRAL_EXPIRY_HOURS: int = 168  # 7 days
    PARTNER_REFERRAL_RESEND_COOLDOWN_SECONDS: int = 60

    # Agency Partner Commission Policy (Phase 1R founder-proposed local defaults)
    # Must remain explicitly validated in staging/production before commercial settlement.
    # 14 days hold before promoted eligibility; when explicitly unset (None) in tests, records 'pending'.
    PARTNER_COMMISSION_HOLD_DAYS: Optional[int] = 14

    # Agency Partner Payout Security & Threshold Policy (Phase 1G / Phase 1R)
    # Dedicated Fernet (32-byte urlsafe base64) secret for encrypting bank/UPI details at rest.
    # Never falls back to plaintext or SECRET_KEY; payout submission fails closed if unset/invalid.
    PARTNER_PAYOUT_ENCRYPTION_KEY: Optional[str] = Field(default=None, repr=False)
    # Currency-specific settlement thresholds (minor units).
    # Phase 1R founder-proposed defaults: INR 100000 paise (Rs. 1,000), USD 2500 cents ($25).
    PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE: Optional[int] = 100000
    PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS: Optional[int] = 2500
    PARTNER_PAYOUT_REQUIRE_VERIFIED_PROFILE: bool = True

    @field_validator("PARTNER_COMMISSION_HOLD_DAYS", mode="before")
    @classmethod
    def _validate_partner_commission_hold_days(cls, v: Any) -> Optional[int]:
        if v is None:
            return None
        if isinstance(v, str):
            stripped = v.strip()
            if not stripped:
                return None
            if not (stripped.lstrip("-").isdigit() and stripped.count("-") <= 1):
                raise ValueError("PARTNER_COMMISSION_HOLD_DAYS must be an integer between 1 and 365 days.")
            v = stripped
        if isinstance(v, (bool, float)):
            raise ValueError("PARTNER_COMMISSION_HOLD_DAYS must be an integer between 1 and 365 days.")
        try:
            parsed = int(v)
        except (TypeError, ValueError) as exc:
            raise ValueError("PARTNER_COMMISSION_HOLD_DAYS must be an integer between 1 and 365 days.") from exc
        if parsed < 1 or parsed > 365:
            raise ValueError("PARTNER_COMMISSION_HOLD_DAYS must be between 1 and 365 days.")
        return parsed

    @field_validator("PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE", "PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS", mode="before")
    @classmethod
    def _validate_partner_payout_threshold(cls, v: Any, info: Any) -> Optional[int]:
        if v is None:
            return None
        field_name = getattr(info, "field_name", "PARTNER_PAYOUT_MIN_THRESHOLD")
        if isinstance(v, str):
            stripped = v.strip()
            if not stripped:
                return None
            if not (stripped.lstrip("-").isdigit() and stripped.count("-") <= 1):
                raise ValueError(f"{field_name} must be a positive integer in minor units.")
            v = stripped
        if isinstance(v, (bool, float)):
            raise ValueError(f"{field_name} must be a positive integer in minor units.")
        try:
            parsed = int(v)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{field_name} must be a positive integer in minor units.") from exc
        max_cap = 100_000_000 if field_name == "PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE" else 1_000_000
        if parsed <= 0 or parsed > max_cap:
            raise ValueError(f"{field_name} must be between 1 and {max_cap} minor units.")
        return parsed

    @field_validator(
        "MONITORING_DOWN_CONFIRMATION_THRESHOLD",
        "TEAM_INVITATION_EXPIRY_HOURS",
        "PARTNER_INVITATION_EXPIRY_HOURS",
        "PARTNER_INVITATION_RESEND_COOLDOWN_SECONDS",
        "PARTNER_REFERRAL_EXPIRY_HOURS",
        "PARTNER_REFERRAL_RESEND_COOLDOWN_SECONDS",
    )
    @classmethod
    def _validate_positive_email6_threshold(cls, v: int) -> int:
        if int(v) < 1:
            raise ValueError("Confirmation threshold, expiry hours, and cooldown must be at least 1.")
        return int(v)

    # Firebase Authentication
    FIREBASE_PROJECT_ID: str = "scanly-user"
    FIREBASE_AUTH_DOMAIN: Optional[str] = "scanly-user.firebaseapp.com"
    NEXT_PUBLIC_FIREBASE_PROJECT_ID: Optional[str] = None
    NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN: Optional[str] = None
    GOOGLE_APPLICATION_CREDENTIALS: Optional[str] = None
    FIREBASE_CREDENTIALS_PATH: Optional[str] = None
    FIREBASE_SERVICE_ACCOUNT_PATH: Optional[str] = None
    FIREBASE_CLIENT_EMAIL: Optional[str] = None
    FIREBASE_PRIVATE_KEY: Optional[str] = Field(default=None, repr=False)

    # Stripe Payments
    STRIPE_SECRET_KEY: Optional[str] = Field(default=None, repr=False)
    STRIPE_PUBLISHABLE_KEY: Optional[str] = None
    STRIPE_WEBHOOK_SECRET: Optional[str] = Field(default=None, repr=False)
    STRIPE_BASIC_PRICE_ID: str = "price_basic_monthly"
    STRIPE_PRO_PRICE_ID: str = "price_pro_monthly"
    STRIPE_AGENCY_PRICE_ID: str = "price_agency_monthly"
    STRIPE_BASIC_YEARLY_PRICE_ID: str = "price_basic_yearly"
    STRIPE_PRO_YEARLY_PRICE_ID: str = "price_pro_yearly"
    STRIPE_AGENCY_YEARLY_PRICE_ID: str = "price_agency_yearly"

    # Stripe environment variable overrides
    STRIPE_PRICE_BASIC_MONTHLY: Optional[str] = None
    STRIPE_PRICE_BASIC_YEARLY: Optional[str] = None
    STRIPE_PRICE_PRO_MONTHLY: Optional[str] = None
    STRIPE_PRICE_PRO_YEARLY: Optional[str] = None
    STRIPE_PRICE_AGENCY_MONTHLY: Optional[str] = None
    STRIPE_PRICE_AGENCY_YEARLY: Optional[str] = None

    # Gateway Routing & Multi-Provider Settings
    DEFAULT_PAYMENT_PROVIDER: str = "razorpay"  # "razorpay" (INR), "dodo" (USD); legacy "stripe" disabled
    ENABLE_STRIPE: bool = False
    ENABLE_RAZORPAY: bool = True
    ENABLE_DODO: bool = False

    # Dodo Payments & Billing (USD International)
    DODO_API_KEY: Optional[str] = Field(default=None, repr=False)
    DODO_WEBHOOK_SECRET: Optional[str] = Field(default=None, repr=False)
    DODO_ENVIRONMENT: str = "test_mode"  # "test_mode" or "live_mode"
    DODO_RETURN_URL: Optional[str] = None
    DODO_CANCEL_URL: Optional[str] = None

    # Dodo Product IDs (Managed in Dodo Payments Dashboard)
    DODO_PRODUCT_BASIC_MONTHLY: str = ""
    DODO_PRODUCT_BASIC_YEARLY: str = ""
    DODO_PRODUCT_PRO_MONTHLY: str = ""
    DODO_PRODUCT_PRO_YEARLY: str = ""
    DODO_PRODUCT_AGENCY_MONTHLY: str = ""
    DODO_PRODUCT_AGENCY_YEARLY: str = ""

    @field_validator("ENABLE_STRIPE", "ENABLE_RAZORPAY", "ENABLE_DODO", mode="before")
    @classmethod
    def _coerce_payment_bool_flags(cls, v: Any) -> bool:
        return parse_bool_flag(v, default=False)

    @field_validator("DODO_ENVIRONMENT", mode="before")
    @classmethod
    def _validate_dodo_environment(cls, v: Any) -> str:
        env_val = str(v or "test_mode").strip().lower()
        if env_val not in ("test_mode", "live_mode"):
            raise ValueError("DODO_ENVIRONMENT must be 'test_mode' or 'live_mode'.")
        return env_val

    # Razorpay Payments & Billing
    RAZORPAY_KEY_ID: Optional[str] = Field(default=None, repr=False)
    RAZORPAY_KEY_SECRET: Optional[str] = Field(default=None, repr=False)
    RAZORPAY_WEBHOOK_SECRET: Optional[str] = Field(default=None, repr=False)

    # Billing Request & Webhook Safety Limits (PAY-1G)
    BILLING_REQUEST_MAX_BODY_BYTES: int = 65_536
    PAYMENT_WEBHOOK_MAX_BODY_BYTES: int = 262_144

    # Razorpay Plan IDs (Managed in Razorpay Dashboard)
    RAZORPAY_PLAN_BASIC_MONTHLY: str = "plan_basic_monthly_inr"
    RAZORPAY_PLAN_BASIC_YEARLY: str = "plan_basic_yearly_inr"
    RAZORPAY_PLAN_PRO_MONTHLY: str = "plan_pro_monthly_inr"
    RAZORPAY_PLAN_PRO_YEARLY: str = "plan_pro_yearly_inr"
    RAZORPAY_PLAN_AGENCY_MONTHLY: str = "plan_agency_monthly_inr"
    RAZORPAY_PLAN_AGENCY_YEARLY: str = "plan_agency_yearly_inr"

    # Configurable INR Pricing (stored in paise: ₹1 = 100 paise)
    PRICE_INR_BASIC_MONTHLY: int = 79900
    PRICE_INR_BASIC_YEARLY: int = 799000
    PRICE_INR_PRO_MONTHLY: int = 399900
    PRICE_INR_PRO_YEARLY: int = 3999000
    PRICE_INR_AGENCY_MONTHLY: int = 799900
    PRICE_INR_AGENCY_YEARLY: int = 7999000


    # Transactional Email Service (Resend Only in Production; dev/test console opt-in)
    EMAIL_PROVIDER: str = "resend"  # "resend" (default/production); "console"/"fake" restricted to dev/test
    RESEND_API_KEY: Optional[str] = Field(default=None, repr=False)
    RESEND_API_BASE_URL: str = "https://api.resend.com/emails"
    RESEND_WEBHOOK_SECRET: Optional[str] = Field(default=None, repr=False)  # Reserved for EMAIL-4 webhooks
    EMAIL_HASH_SECRET: Optional[str] = Field(default=None, repr=False)  # Keyed HMAC secret for email suppression/lookup hashes
    EMAIL_FROM: str = "SiteSecura <alerts@sitesecura.com>"
    EMAIL_FROM_NAME: str = "SiteSecura Security"
    EMAIL_REPLY_TO: Optional[str] = "support@sitesecura.com"
    EMAIL_SUPPORT_INBOX: Optional[str] = None  # Internal support/contact inbox override
    EMAIL_APP_URL: str = "https://sitesecura.com"  # Canonical production HTTPS origin for customer-facing email links & assets

    # Reliability, Retries & Timeouts
    EMAIL_TIMEOUT_SECONDS: float = 10.0
    EMAIL_MAX_RETRIES: int = 3
    EMAIL_RETRY_BACKOFF_SECONDS: float = 2.0
    # Deprecated alias retained for backward compatibility; EMAIL_MAX_RETRIES is canonical.
    EMAIL_MAX_ATTEMPTS: int = 3
    EMAIL_WEBHOOK_MAX_BODY_BYTES: int = 262_144
    EMAIL_WEBHOOK_MAX_RETRIES: int = 4
    BILLING_RENEWAL_REMINDER_DAYS: int = 3

    @field_validator("BILLING_RENEWAL_REMINDER_DAYS")
    @classmethod
    def _validate_billing_renewal_reminder_days(cls, v: int) -> int:
        days = int(v)
        if days < 1 or days > 30:
            raise ValueError("BILLING_RENEWAL_REMINDER_DAYS must be between 1 and 30 days.")
        return days

    @field_validator("EMAIL_TIMEOUT_SECONDS")
    @classmethod
    def _validate_email_timeout(cls, v: float) -> float:
        if float(v) <= 0:
            raise ValueError("EMAIL_TIMEOUT_SECONDS must be greater than 0.")
        return float(v)

    @field_validator("EMAIL_MAX_RETRIES", "EMAIL_RETRY_BACKOFF_SECONDS")
    @classmethod
    def _validate_email_retry_bounds(cls, v: float) -> float:
        if float(v) < 0:
            raise ValueError("Email retry and backoff configuration cannot be negative.")
        return v

    @field_validator("EMAIL_PROVIDER", mode="before")
    @classmethod
    def _validate_email_provider_name(cls, v: Any) -> str:
        val = str(v or "resend").strip().lower()
        if val not in ("resend", "console", "fake"):
            raise ValueError("EMAIL_PROVIDER must be one of 'resend', 'console', or 'fake'.")
        return val

    # Storage
    STORAGE_PATH: str = "./storage/reports"
    MEDIA_ROOT: str = "./storage/media"
    MEDIA_PUBLIC_URL_PREFIX: str = "/api/v1/media"
    MAX_IMAGE_SIZE_BYTES: int = 5 * 1024 * 1024  # 5 MB
    MAX_IMAGE_DIMENSION: int = 4096  # Max width/height in pixels
    MAX_IMAGE_PIXELS: int = 16_000_000  # Max pixel count (prevents decompression bombs)

    # Next.js Blog On-Demand Cache Revalidation (Optional)
    NEXT_REVALIDATE_URL: Optional[str] = None
    BLOG_REVALIDATE_SECRET: Optional[str] = Field(default=None, repr=False)
    FEATURED_BADGES_REVALIDATE_URL: Optional[str] = None
    FEATURED_BADGES_REVALIDATE_SECRET: Optional[str] = Field(default=None, repr=False)

    # AI Security Advisor Configuration
    AI_ENABLED: bool = True
    AI_PRIMARY_PROVIDER: str = "groq1"
    AI_PROVIDER_ORDER: str = "groq1,groq2,gemini"
    AI_ENABLE_FALLBACK: bool = True
    AI_LOG_PROVIDER_USAGE: bool = True

    # Groq Provider #1 (Primary)
    GROQ1_API_KEY: Optional[str] = Field(default=None, repr=False)
    GROQ1_MODEL: str = "openai/gpt-oss-120b"
    GROQ1_BASE_URL: str = "https://api.groq.com/openai/v1"

    # Groq Provider #2 (Fallback)
    GROQ2_API_KEY: Optional[str] = Field(default=None, repr=False)
    GROQ2_MODEL: str = "openai/gpt-oss-20b"
    GROQ2_BASE_URL: str = "https://api.groq.com/openai/v1"

    # Gemini Provider (Final Fallback)
    GEMINI_API_KEY: Optional[str] = Field(default=None, repr=False)
    GEMINI_MODEL: str = "gemini-3.6-flash"
    GEMINI_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta"

    # AI Runtime Controls
    AI_REQUEST_TIMEOUT_SECONDS: float = 30.0
    AI_CONNECT_TIMEOUT_SECONDS: float = 5.0
    AI_READ_TIMEOUT_SECONDS: float = 30.0
    AI_HTTP_MAX_CONNECTIONS: int = 50
    AI_HTTP_MAX_KEEPALIVE_CONNECTIONS: int = 20
    AI_MAX_OUTPUT_TOKENS: int = 2000
    AI_TEMPERATURE: float = 0.2
    AI_MAX_RETRIES: int = 1
    AI_RETRY_BACKOFF_BASE_SECONDS: float = 0.5
    AI_RETRY_BACKOFF_MAX_SECONDS: float = 4.0
    AI_RETRY_AFTER_MAX_SECONDS: float = 10.0
    AI_COOLDOWN_RATE_LIMIT_SECONDS: float = 60.0
    AI_COOLDOWN_UNAVAILABLE_SECONDS: float = 30.0
    AI_COOLDOWN_AUTH_SECONDS: float = 120.0
    AI_COOLDOWN_VALIDATION_SECONDS: float = 15.0
    AI_COOLDOWN_FAILURE_THRESHOLD: int = 2
    AI_DEDUP_LOCK_TTL_SECONDS: float = 45.0
    AI_DEDUP_WAIT_TIMEOUT_SECONDS: float = 15.0
    AI_DEDUP_POLL_INTERVAL_SECONDS: float = 0.2
    AI_MAX_CONTEXT_CHARS: int = 16000
    AI_SYSTEM_PROMPT_VERSION: str = "v1"

    @field_validator("AI_ENABLED", "AI_ENABLE_FALLBACK", "AI_LOG_PROVIDER_USAGE", mode="before")
    @classmethod
    def _coerce_ai_bool_flags(cls, v: Any) -> bool:
        return parse_bool_flag(v, default=False)

    # AI Quotas & Rate Limits
    AI_RATE_LIMIT_PER_USER: int = 20  # req/min
    AI_MONTHLY_LIMIT_PRO: int = 100
    AI_MONTHLY_LIMIT_AGENCY: int = 500

    # CORS Allowed Origins
    ALLOWED_ORIGINS: Optional[str] = None
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "https://sitesecura.com",
        "https://app.sitesecura.com",
        "https://scanly.io",
        "https://app.scanly.io",
    ]

    @property
    def cors_origins(self) -> List[str]:
        """
        Returns active CORS origins.
        Merges ALLOWED_ORIGINS if configured.
        In production, strictly strips localhost/loopback origins.
        Appends NEXT_PUBLIC_APP_URL if defined and valid.
        """
        origins = list(self.CORS_ORIGINS)
        if self.ALLOWED_ORIGINS:
            import json
            raw_allowed = self.ALLOWED_ORIGINS.strip()
            parsed_allowed: List[str] = []
            if raw_allowed.startswith("["):
                try:
                    loaded = json.loads(raw_allowed)
                    if isinstance(loaded, list):
                        parsed_allowed = [str(item).strip() for item in loaded if str(item).strip()]
                except Exception:
                    parsed_allowed = []
            if not parsed_allowed:
                parsed_allowed = [item.strip() for item in raw_allowed.split(",") if item.strip()]
            for item in parsed_allowed:
                if item not in origins:
                    origins.append(item)
        if self.NEXT_PUBLIC_APP_URL and self.NEXT_PUBLIC_APP_URL not in origins:
            origins.append(self.NEXT_PUBLIC_APP_URL)
        if self.ENVIRONMENT.lower() in ("production", "prod"):
            origins = [
                o for o in origins
                if not (o.startswith("http://localhost") or o.startswith("http://127.0.0.1"))
            ]
        return origins

    def validate_staging_configuration(self) -> List[str]:
        """
        Validates staging isolation and fail-closed safety settings when ENVIRONMENT is staging.
        Prevents staging from booting with production origins, live payment gateways,
        development default credentials, or reused encryption keys without leaking secret values.
        """
        errors: List[str] = []
        warnings: List[str] = []

        if not self.SECRET_KEY or self.SECRET_KEY == "development-secret-key-scanly-replace-in-production":
            errors.append("SECRET_KEY must not use the development default in staging.")
        elif len(self.SECRET_KEY) < 32:
            errors.append("SECRET_KEY must be at least 32 characters long in staging.")

        if "scanly_dev_password" in self.DATABASE_URL or "scanly_dev_password" in self.DATABASE_URL_SYNC:
            errors.append("DATABASE_URL contains development default password 'scanly_dev_password'.")
        if self.DATABASE_URL.lower().startswith("sqlite") or self.DATABASE_URL_SYNC.lower().startswith("sqlite"):
            errors.append("Staging database cannot be SQLite.")
        elif "/scanly" in self.DATABASE_URL and "/scanly_staging" not in self.DATABASE_URL:
            warnings.append("DATABASE_URL database name should explicitly reference staging (e.g. scanly_staging).")

        if not self.REDIS_URL:
            errors.append("REDIS_URL must be configured in staging.")

        if not self.FIREBASE_PROJECT_ID or not str(self.FIREBASE_PROJECT_ID).strip():
            errors.append("FIREBASE_PROJECT_ID must be configured in staging.")
        elif self.FIREBASE_PROJECT_ID.strip().lower() in ("sitesecura-prod", "sitesecura-production"):
            errors.append("Staging FIREBASE_PROJECT_ID must be isolated from production Firebase project.")
        elif (
            self.NEXT_PUBLIC_FIREBASE_PROJECT_ID
            and str(self.NEXT_PUBLIC_FIREBASE_PROJECT_ID).strip()
            and str(self.NEXT_PUBLIC_FIREBASE_PROJECT_ID).strip() != self.FIREBASE_PROJECT_ID.strip()
        ):
            errors.append(
                f"NEXT_PUBLIC_FIREBASE_PROJECT_ID ('{str(self.NEXT_PUBLIC_FIREBASE_PROJECT_ID).strip()}') "
                f"must match FIREBASE_PROJECT_ID ('{self.FIREBASE_PROJECT_ID.strip()}') in staging."
            )

        prod_hosts = {"sitesecura.com", "www.sitesecura.com", "app.sitesecura.com", "api.sitesecura.com"}
        for url_field in ("NEXT_PUBLIC_APP_URL", "API_URL", "EMAIL_APP_URL"):
            raw_val = (getattr(self, url_field, "") or "").strip()
            if not raw_val:
                errors.append(f"{url_field} must be set in staging.")
                continue
            parsed_url = urlparse(raw_val)
            host = (parsed_url.hostname or "").lower()
            if host in prod_hosts:
                errors.append(f"{url_field} cannot target production host '{host}' in staging.")

        try:
            validate_email_app_base_url(self.EMAIL_APP_URL)
        except ValueError as exc:
            errors.append(f"EMAIL_APP_URL invalid for staging: {exc}")

        for origin in self.cors_origins:
            if origin == "*":
                errors.append("CORS wildcard '*' is prohibited with credentials in staging.")

        # Block live-mode payment credentials in staging
        if self.RAZORPAY_KEY_ID and self.RAZORPAY_KEY_ID.strip().startswith("rzp_live_"):
            errors.append("RAZORPAY_KEY_ID uses live-mode prefix ('rzp_live_') in staging; only 'rzp_test_' is permitted.")
        if self.STRIPE_SECRET_KEY and self.STRIPE_SECRET_KEY.strip().startswith("sk_live_"):
            errors.append("STRIPE_SECRET_KEY uses live-mode prefix ('sk_live_') in staging.")
        if self.STRIPE_PUBLISHABLE_KEY and self.STRIPE_PUBLISHABLE_KEY.strip().startswith("pk_live_"):
            errors.append("STRIPE_PUBLISHABLE_KEY uses live-mode prefix ('pk_live_') in staging.")

        if self.EMAIL_PROVIDER == "resend":
            if is_placeholder_or_invalid_resend_key(self.RESEND_API_KEY):
                errors.append("EMAIL_PROVIDER is 'resend' in staging without a valid RESEND_API_KEY.")
            if self.RESEND_WEBHOOK_SECRET and str(self.RESEND_WEBHOOK_SECRET).strip():
                if is_placeholder_or_invalid_resend_webhook_secret(self.RESEND_WEBHOOK_SECRET):
                    errors.append("RESEND_WEBHOOK_SECRET is configured with an invalid or placeholder Svix secret.")
            _, parsed_sender = parseaddr(self.EMAIL_FROM or "")
            sender_addr = (parsed_sender or self.EMAIL_FROM or "").lower()
            if sender_addr.endswith("@sitesecura.com"):
                warnings.append("Staging EMAIL_FROM uses production domain '@sitesecura.com'; ensure recipients are strictly restricted.")

        if self.PARTNER_PAYOUT_ENCRYPTION_KEY and str(self.PARTNER_PAYOUT_ENCRYPTION_KEY).strip():
            payout_key = str(self.PARTNER_PAYOUT_ENCRYPTION_KEY).strip()
            if payout_key == (self.SECRET_KEY or "").strip():
                errors.append("PARTNER_PAYOUT_ENCRYPTION_KEY must be distinct from SECRET_KEY.")
            else:
                try:
                    from cryptography.fernet import Fernet
                    Fernet(payout_key.encode("ascii"))
                except Exception:
                    errors.append("PARTNER_PAYOUT_ENCRYPTION_KEY must be a valid 32-byte URL-safe base64 Fernet key.")
        else:
            warnings.append("PARTNER_PAYOUT_ENCRYPTION_KEY is not set; staging payout profile endpoints will fail closed (503).")

        _, policy_warnings = self.validate_partner_payout_policy_configuration(strict=False)
        warnings.extend(policy_warnings)

        if errors:
            raise ValueError(
                "CRITICAL STAGING CONFIGURATION ERROR:\n- " + "\n- ".join(errors)
            )

        warnings.extend(self.validate_payment_configuration())
        warnings.extend(self.validate_ai_configuration(strict=False))
        return warnings

    def validate_partner_payout_policy_configuration(
        self,
        *,
        currency: Optional[str] = None,
        strict: bool = False,
    ) -> tuple[List[str], List[str]]:
        """
        Validates Agency Partner commission hold and currency threshold configuration strictly within
        the partner payout subsystem so misconfigured payout policies fail closed without crashing
        unrelated SiteSecura SaaS services.
        Returns (errors, warnings). If strict=True and errors exist, raises ValueError.
        """
        errors: List[str] = []
        warnings: List[str] = []

        hold_days = self.PARTNER_COMMISSION_HOLD_DAYS
        if hold_days is None:
            msg = "PARTNER_COMMISSION_HOLD_DAYS is None (unresolved policy); partner payout settlements fail closed."
            errors.append(msg)
            warnings.append(msg)
        elif isinstance(hold_days, bool) or not isinstance(hold_days, int) or hold_days < 1 or hold_days > 365:
            msg = "PARTNER_COMMISSION_HOLD_DAYS must be an integer between 1 and 365 days."
            errors.append(msg)
            warnings.append(msg)

        curr_norm = (currency or "").strip().lower() if currency else None
        if curr_norm is None or curr_norm == "inr":
            inr_thresh = self.PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE
            if inr_thresh is None:
                msg = "PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE is None; INR partner payout settlements fail closed."
                errors.append(msg)
                warnings.append(msg)
            elif isinstance(inr_thresh, bool) or not isinstance(inr_thresh, int) or inr_thresh <= 0 or inr_thresh > 100_000_000:
                msg = "PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE must be an integer between 1 and 100000000 paise."
                errors.append(msg)
                warnings.append(msg)

        if curr_norm is None or curr_norm == "usd":
            usd_thresh = self.PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS
            if usd_thresh is None:
                msg = "PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS is None; USD partner payout settlements fail closed."
                errors.append(msg)
                warnings.append(msg)
            elif isinstance(usd_thresh, bool) or not isinstance(usd_thresh, int) or usd_thresh <= 0 or usd_thresh > 1_000_000:
                msg = "PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS must be an integer between 1 and 1000000 cents."
                errors.append(msg)
                warnings.append(msg)

        if curr_norm is not None and curr_norm not in ("inr", "usd"):
            msg = f"Unsupported partner payout currency '{curr_norm}' (no configured threshold policy)."
            errors.append(msg)
            warnings.append(msg)

        if strict and errors:
            raise ValueError("; ".join(errors))
        return errors, warnings

    def get_valid_partner_commission_hold_days(self) -> Optional[int]:
        """Returns configured hold days if strictly valid (integer 1..365), else None (fail-closed)."""
        hold_days = self.PARTNER_COMMISSION_HOLD_DAYS
        if hold_days is None or isinstance(hold_days, bool) or not isinstance(hold_days, int):
            return None
        if hold_days < 1 or hold_days > 365:
            return None
        return int(hold_days)

    def get_valid_partner_payout_threshold_minor(self, currency: str) -> Optional[int]:
        """Returns configured currency minimum threshold in minor units if valid positive integer, else None."""
        curr = (currency or "").strip().lower()
        if curr == "inr":
            val = self.PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE
            max_cap = 100_000_000
        elif curr == "usd":
            val = self.PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS
            max_cap = 1_000_000
        else:
            return None
        if val is None or isinstance(val, bool) or not isinstance(val, int):
            return None
        if val <= 0 or val > max_cap:
            return None
        return int(val)

    def validate_production_configuration(self) -> List[str]:
        """
        Validates critical configuration parameters when running in production or staging.
        Fails fast if critical settings are missing, insecure, or violate environment isolation.
        Returns a list of non-blocking warnings for deferred/optional configurations.
        Raises ValueError for critical blocking misconfigurations.
        """
        env_norm = (self.ENVIRONMENT or "").strip().lower()
        if env_norm in ("staging", "stage"):
            return self.validate_staging_configuration()
        if env_norm not in ("production", "prod"):
            return self.validate_payment_configuration()

        errors = []
        warnings = []

        # 1. SECRET_KEY
        if not self.SECRET_KEY or self.SECRET_KEY == "development-secret-key-scanly-replace-in-production":
            errors.append("SECRET_KEY must be set to a secure unique random secret in production.")
        elif len(self.SECRET_KEY) < 32:
            errors.append("SECRET_KEY must be at least 32 characters long in production.")

        # 2. DATABASE_URL
        if "scanly_dev_password" in self.DATABASE_URL or "scanly_dev_password" in self.DATABASE_URL_SYNC:
            errors.append("DATABASE_URL contains development default password 'scanly_dev_password'.")
        if self.DATABASE_URL.startswith("sqlite"):
            errors.append("Production database cannot be SQLite.")

        # 3. REDIS_URL
        if not self.REDIS_URL:
            errors.append("REDIS_URL must be specified in production.")

        # 4. FIREBASE CONFIGURATION
        fb_project = str(self.FIREBASE_PROJECT_ID or "").strip()
        if not fb_project:
            errors.append("FIREBASE_PROJECT_ID must be specified in production.")
        else:
            pub_fb_project = str(self.NEXT_PUBLIC_FIREBASE_PROJECT_ID or "").strip()
            if pub_fb_project and pub_fb_project != fb_project:
                errors.append(
                    f"NEXT_PUBLIC_FIREBASE_PROJECT_ID ('{pub_fb_project}') must match FIREBASE_PROJECT_ID ('{fb_project}') in production."
                )
            auth_domain = str(self.FIREBASE_AUTH_DOMAIN or "").strip().lower()
            if (
                "FIREBASE_AUTH_DOMAIN" in self.model_fields_set
                and fb_project == "sitesecura-prod"
                and auth_domain
                and "scanly-user" in auth_domain
            ):
                errors.append(
                    f"FIREBASE_AUTH_DOMAIN ('{self.FIREBASE_AUTH_DOMAIN}') conflicts with production FIREBASE_PROJECT_ID ('{fb_project}')."
                )
            elif fb_project == "sitesecura-prod" and "FIREBASE_AUTH_DOMAIN" not in self.model_fields_set:
                warnings.append(
                    "FIREBASE_AUTH_DOMAIN is not explicitly set in production; set 'sitesecura-prod.firebaseapp.com' (or custom auth domain) so legacy default 'scanly-user.firebaseapp.com' is not inherited."
                )
            if fb_project == "scanly-user":
                warnings.append(
                    "FIREBASE_PROJECT_ID is set to legacy default 'scanly-user' in production; verify this matches your intended production Firebase project."
                )
        has_inline_fb = bool(
            self.FIREBASE_CLIENT_EMAIL and str(self.FIREBASE_CLIENT_EMAIL).strip()
            and self.FIREBASE_PRIVATE_KEY and str(self.FIREBASE_PRIVATE_KEY).strip()
        )
        has_file_fb = bool(
            (self.FIREBASE_SERVICE_ACCOUNT_PATH and str(self.FIREBASE_SERVICE_ACCOUNT_PATH).strip())
            or (self.FIREBASE_CREDENTIALS_PATH and str(self.FIREBASE_CREDENTIALS_PATH).strip())
            or (self.GOOGLE_APPLICATION_CREDENTIALS and str(self.GOOGLE_APPLICATION_CREDENTIALS).strip())
        )
        if not has_inline_fb and not has_file_fb:
            warnings.append(
                "Explicit Firebase Admin service account credentials are not configured; runtime relies on host ADC or returns 503 FIREBASE_NOT_CONFIGURED."
            )

        # 5. URL CONFIGURATION
        if "localhost" in self.NEXT_PUBLIC_APP_URL or "127.0.0.1" in self.NEXT_PUBLIC_APP_URL:
            errors.append(f"NEXT_PUBLIC_APP_URL cannot point to localhost in production (found: {self.NEXT_PUBLIC_APP_URL}).")
        if "localhost" in self.API_URL or "127.0.0.1" in self.API_URL:
            warnings.append(f"API_URL points to localhost in production (found: {self.API_URL}). Ensure reverse proxy is configured.")

        # 6. CORS ORIGINS
        for origin in self.cors_origins:
            if origin == "*":
                errors.append("CORS wildcard '*' is prohibited with credentials in production.")

        # 7. EMAIL SERVICE PRODUCTION VALIDATION (Resend Only, Fail-closed)
        if self.EMAIL_PROVIDER != "resend":
            errors.append(
                f"EMAIL_PROVIDER must be 'resend' in production (found: {self.EMAIL_PROVIDER})."
            )

        if is_placeholder_or_invalid_resend_key(self.RESEND_API_KEY):
            errors.append("RESEND_API_KEY must be configured with a valid live key in production.")

        if self.RESEND_WEBHOOK_SECRET and str(self.RESEND_WEBHOOK_SECRET).strip():
            if is_placeholder_or_invalid_resend_webhook_secret(self.RESEND_WEBHOOK_SECRET):
                errors.append(
                    "RESEND_WEBHOOK_SECRET is configured with an invalid or placeholder Svix signing secret."
                )
        else:
            warnings.append(
                "RESEND_WEBHOOK_SECRET is not configured; Resend webhook ingestion will fail closed until set."
            )

        # Sender configuration safety
        if not self.EMAIL_FROM or "@" not in self.EMAIL_FROM:
            errors.append("EMAIL_FROM must be configured with a valid sender email address in production.")
        elif "example.com" in self.EMAIL_FROM.lower() or "localhost" in self.EMAIL_FROM.lower():
            errors.append(f"EMAIL_FROM cannot use development placeholder domain in production (found: {self.EMAIL_FROM}).")
        elif "resend.dev" in self.EMAIL_FROM.lower():
            errors.append("EMAIL_FROM cannot use Resend sandbox domain 'resend.dev' in production.")
        else:
            _, parsed_sender = parseaddr(self.EMAIL_FROM)
            try:
                validate_email(parsed_sender or self.EMAIL_FROM, check_deliverability=False)
            except EmailNotValidError:
                errors.append("EMAIL_FROM must be configured with a valid sender email address in production.")

        if float(self.EMAIL_TIMEOUT_SECONDS) <= 0:
            errors.append("EMAIL_TIMEOUT_SECONDS must be positive.")

        try:
            validate_email_app_base_url(self.EMAIL_APP_URL)
        except ValueError as exc:
            errors.append(f"EMAIL_APP_URL invalid: {exc}")

        if self.EMAIL_REPLY_TO and str(self.EMAIL_REPLY_TO).strip():
            _, parsed_reply = parseaddr(str(self.EMAIL_REPLY_TO).strip())
            reply_addr = (parsed_reply or str(self.EMAIL_REPLY_TO)).strip().lower()
            if "example.com" in reply_addr or "localhost" in reply_addr:
                errors.append(f"EMAIL_REPLY_TO cannot use placeholder/local domain in production (found: {self.EMAIL_REPLY_TO}).")
            else:
                try:
                    validate_email(reply_addr, check_deliverability=False)
                except EmailNotValidError:
                    errors.append("EMAIL_REPLY_TO must be a valid email address in production.")

        if self.EMAIL_SUPPORT_INBOX and str(self.EMAIL_SUPPORT_INBOX).strip():
            _, parsed_inbox = parseaddr(str(self.EMAIL_SUPPORT_INBOX).strip())
            inbox_addr = (parsed_inbox or str(self.EMAIL_SUPPORT_INBOX)).strip().lower()
            if "example.com" in inbox_addr or "localhost" in inbox_addr:
                errors.append(f"EMAIL_SUPPORT_INBOX cannot use placeholder/local domain in production (found: {self.EMAIL_SUPPORT_INBOX}).")
            else:
                try:
                    validate_email(inbox_addr, check_deliverability=False)
                except EmailNotValidError:
                    errors.append("EMAIL_SUPPORT_INBOX must be a valid email address in production.")

        if self.EMAIL_HASH_SECRET and str(self.EMAIL_HASH_SECRET).strip():
            raw_hash_secret = str(self.EMAIL_HASH_SECRET).strip()
            lowered_hash_secret = raw_hash_secret.lower()
            if (
                len(raw_hash_secret) < 16
                or raw_hash_secret == "development-secret-key-scanly-replace-in-production"
                or any(marker in lowered_hash_secret for marker in _RESEND_PLACEHOLDER_MARKERS)
            ):
                errors.append(
                    "EMAIL_HASH_SECRET must be a strong non-placeholder secret at least 16 characters long in production."
                )
        else:
            warnings.append(
                "EMAIL_HASH_SECRET is not set; email HMAC hashing will derive keys from SECRET_KEY — configure a dedicated EMAIL_HASH_SECRET for independent secret rotation."
            )

        # 8. Payment Gateway Configuration & Non-blocking Deferred Warning
        if (
            not self.STRIPE_SECRET_KEY
            and not self.RAZORPAY_KEY_SECRET
            and not (self.ENABLE_DODO and self.DODO_API_KEY)
        ):
            warnings.append("Payment gateway credentials deferred (founder decision). Live paid checkout disabled.")

        if self.PARTNER_PAYOUT_ENCRYPTION_KEY and str(self.PARTNER_PAYOUT_ENCRYPTION_KEY).strip():
            try:
                from cryptography.fernet import Fernet
                Fernet(str(self.PARTNER_PAYOUT_ENCRYPTION_KEY).strip().encode("ascii"))
            except Exception:
                errors.append("PARTNER_PAYOUT_ENCRYPTION_KEY must be a valid 32-byte URL-safe base64 Fernet key.")
        else:
            warnings.append(
                "PARTNER_PAYOUT_ENCRYPTION_KEY is not set; partner payout detail submission is blocked until configured."
            )

        _, policy_warnings = self.validate_partner_payout_policy_configuration(strict=False)
        warnings.extend(policy_warnings)

        if errors:
            raise ValueError(
                "CRITICAL PRODUCTION CONFIGURATION ERROR:\n- " + "\n- ".join(errors)
            )

        warnings.extend(self.validate_payment_configuration())
        warnings.extend(self.validate_ai_configuration(strict=False))
        return warnings

    def validate_payment_configuration(self) -> List[str]:
        """Validate payment provider settings without leaking credentials or secrets."""
        errors: List[str] = []
        warnings: List[str] = []

        is_prod = self.ENVIRONMENT.lower() in ("production", "prod")
        dodo_env = (self.DODO_ENVIRONMENT or "test_mode").strip().lower()
        if dodo_env not in ("test_mode", "live_mode"):
            errors.append("DODO_ENVIRONMENT must be 'test_mode' or 'live_mode'.")

        def _is_placeholder_secret(val: Optional[str]) -> bool:
            if not val or not str(val).strip():
                return True
            lowered = str(val).strip().lower()
            markers = ("placeholder", "your_", "your-", "changeme", "replace", "example")
            return any(marker in lowered for marker in markers)

        if self.ENABLE_DODO:
            if _is_placeholder_secret(self.DODO_API_KEY):
                errors.append("ENABLE_DODO is true but DODO_API_KEY is missing or uses a placeholder value.")
            if _is_placeholder_secret(self.DODO_WEBHOOK_SECRET):
                errors.append("ENABLE_DODO is true but DODO_WEBHOOK_SECRET is missing or uses a placeholder value.")

            required_products = (
                ("DODO_PRODUCT_BASIC_MONTHLY", self.DODO_PRODUCT_BASIC_MONTHLY),
                ("DODO_PRODUCT_BASIC_YEARLY", self.DODO_PRODUCT_BASIC_YEARLY),
                ("DODO_PRODUCT_PRO_MONTHLY", self.DODO_PRODUCT_PRO_MONTHLY),
                ("DODO_PRODUCT_PRO_YEARLY", self.DODO_PRODUCT_PRO_YEARLY),
                ("DODO_PRODUCT_AGENCY_MONTHLY", self.DODO_PRODUCT_AGENCY_MONTHLY),
                ("DODO_PRODUCT_AGENCY_YEARLY", self.DODO_PRODUCT_AGENCY_YEARLY),
            )
            missing_products = [name for name, val in required_products if not val or not str(val).strip()]
            if missing_products:
                errors.append(
                    "ENABLE_DODO is true but Dodo product IDs are missing: " + ", ".join(missing_products)
                )

            if is_prod and dodo_env != "live_mode":
                errors.append("DODO_ENVIRONMENT must be 'live_mode' when ENABLE_DODO is enabled in production.")
            elif not is_prod and dodo_env == "live_mode":
                errors.append("DODO_ENVIRONMENT cannot be 'live_mode' outside production environments.")

        if is_prod and self.RAZORPAY_KEY_ID and self.RAZORPAY_KEY_ID.strip().startswith("rzp_test_"):
            warnings.append("RAZORPAY_KEY_ID uses a test-mode prefix ('rzp_test_') in production; live Razorpay checkout is blocked until a live key is configured.")

        if is_prod and self.STRIPE_SECRET_KEY and self.STRIPE_SECRET_KEY.strip().startswith("sk_test_"):
            warnings.append("STRIPE_SECRET_KEY uses a test-mode prefix ('sk_test_') in production.")

        if errors:
            raise ValueError(
                "CRITICAL PAYMENT CONFIGURATION ERROR:\n- " + "\n- ".join(errors)
            )
        return warnings

    def validate_ai_configuration(self, strict: bool = False) -> List[str]:
        """Validate AI provider/model configuration without exposing API credentials.

        Raises ValueError when an enabled provider has an API key configured alongside
        an empty, whitespace, or placeholder model ID (or any known unavailable model
        when ``strict=True``). Returns non-blocking warnings when ``strict=False``.
        """
        errors: List[str] = []
        warnings: List[str] = []

        if not self.AI_ENABLED:
            return warnings

        provider_configs = (
            ("GROQ1", self.GROQ1_API_KEY, self.GROQ1_MODEL),
            ("GROQ2", self.GROQ2_API_KEY, self.GROQ2_MODEL),
            ("GEMINI", self.GEMINI_API_KEY, self.GEMINI_MODEL),
        )
        configured_count = 0
        for prefix, api_key, model_name in provider_configs:
            has_key = bool(api_key and api_key.strip())
            model_val = (model_name or "").strip()
            if not is_valid_model_name(model_val):
                msg = (
                    f"{prefix}_MODEL must be set to a valid non-empty model identifier "
                    "(received empty or placeholder value)."
                )
                if has_key or strict:
                    errors.append(msg)
                else:
                    warnings.append(msg)
                continue

            if has_key:
                configured_count += 1
                if prefix.startswith("GROQ") and model_val in DEPRECATED_OR_UNAVAILABLE_GROQ_MODELS:
                    msg = (
                        f"{prefix}_MODEL='{model_val}' is known unavailable on standard Groq keys; "
                        "use a verified model such as 'openai/gpt-oss-120b' or 'openai/gpt-oss-20b'."
                    )
                    if strict:
                        errors.append(msg)
                    else:
                        warnings.append(msg)

        if strict and configured_count == 0:
            errors.append("AI_ENABLED is true but no provider API key is configured.")

        if errors:
            raise ValueError(
                "CRITICAL AI CONFIGURATION ERROR:\n- " + "\n- ".join(errors)
            )
        return warnings

    @classmethod
    def create_isolated(cls, **overrides: Any) -> "Settings":
        """Constructs Settings without reading repository `.env` files for isolated tests."""
        return cls(_env_file=None, **overrides)

    def __repr__(self) -> str:
        parts = []
        for field_name in type(self).model_fields:
            val = getattr(self, field_name)
            if field_name in _SENSITIVE_SETTINGS_FIELDS and val:
                parts.append(f"{field_name}='***REDACTED***'")
            else:
                parts.append(f"{field_name}={val!r}")
        return f"{type(self).__name__}({', '.join(parts)})"

    def __str__(self) -> str:
        return self.__repr__()

    # Precedence (lowest -> highest):
    #   1. Settings class defaults
    #   2. Repository root `.env` (shared monorepo / Compose config)
    #   3. `apps/api/.env` (API service-specific local overrides)
    #   4. Process environment variables (Docker / shell / CI exports)
    #   5. Explicit `Settings(...)` keyword arguments
    model_config = SettingsConfigDict(
        env_file=(
            str(_REPO_ROOT_DIR / ".env"),
            str(_API_ROOT_DIR / ".env"),
        ),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,
        hide_input_in_errors=True,
    )


_APPROVED_EMAIL_APP_HOSTS = frozenset({"sitesecura.com", "www.sitesecura.com", "app.sitesecura.com"})


def validate_email_app_base_url(raw_url: Optional[str]) -> str:
    """
    Validates and normalizes the canonical production origin used in customer-facing emails.
    Requires HTTPS and rejects localhost, loopback/private IPs, userinfo, and unapproved hosts.
    """
    clean = (raw_url or "").strip()
    if not clean:
        raise ValueError("EMAIL_APP_URL cannot be empty.")
    if any(ch.isspace() or ord(ch) < 32 for ch in clean) or "\\" in clean:
        raise ValueError("EMAIL_APP_URL contains invalid whitespace or control characters.")

    parsed = urlparse(clean)
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").lower()
    if scheme != "https" or not host:
        raise ValueError(f"EMAIL_APP_URL must use HTTPS with a valid hostname (got {clean!r}).")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("EMAIL_APP_URL must be a bare origin without credentials, query, or fragment.")
    if parsed.path not in ("", "/"):
        raise ValueError("EMAIL_APP_URL must not contain a URL path.")
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or host.endswith(".localhost") or host.endswith(".local"):
        raise ValueError(f"Development/local host '{host}' is prohibited in EMAIL_APP_URL.")

    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_multicast:
            raise ValueError(f"IP address '{host}' is prohibited in EMAIL_APP_URL.")
        raise ValueError("Bare IP addresses are prohibited in EMAIL_APP_URL.")
    except ValueError as exc:
        if "prohibited in EMAIL_APP_URL" in str(exc):
            raise

    if host not in _APPROVED_EMAIL_APP_HOSTS and not host.endswith(".sitesecura.com"):
        raise ValueError(f"Unapproved EMAIL_APP_URL host '{host}' rejected.")

    return f"https://{host}" if parsed.port is None else f"https://{host}:{parsed.port}"


def get_email_app_base_url(cfg: Optional[Settings] = None) -> str:
    """Returns the validated canonical HTTPS application base URL for all email links and assets."""
    active_cfg = cfg or settings
    return validate_email_app_base_url(getattr(active_cfg, "EMAIL_APP_URL", None))


def get_email_logo_url(cfg: Optional[Settings] = None) -> str:
    """Returns the canonical absolute HTTPS URL for the official PNG email header logo."""
    return f"{get_email_app_base_url(cfg)}/brand/sitesecura-logo.png"


settings = Settings()

