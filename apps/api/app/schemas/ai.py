"""
Scanly API - AI Schemas & Validation Models
Validates user requests and guarantees consistent API responses.
"""
import re
import uuid
from typing import Optional, Dict, Any, List, Literal
from pydantic import BaseModel, Field, field_validator


_TARGET_ENV_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._/+:-]{0,39}$")
_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def normalize_target_env_cache_key(target_env: Optional[str]) -> str:
    """Normalizes validated target_env into a safe cache key suffix bounded to fit AIGeneration.feature_type."""
    if not target_env:
        return "default"
    slug = re.sub(r"[^a-z0-9]+", "_", target_env.strip().lower()).strip("_")
    return slug[:42] or "default"


ADVISORY_ROLES = Literal[
    "standard",
    "plain_english",
    "business",
    "owner",
    "technical",
    "developer",
    "hosting",
    "dns",
    "security",
]

STANDALONE_ADVISORY_ROLES = Literal[
    "standard",
    "owner",
    "business",
    "developer",
    "hosting",
    "dns",
    "security",
    "technical",
]


class ExplainFindingRequest(BaseModel):
    scan_id: uuid.UUID
    check_id: uuid.UUID
    mode: ADVISORY_ROLES = Field(
        default="standard",
        description="standard | owner | business | developer | hosting | dns | security | technical",
    )


class FixGuideRequest(BaseModel):
    scan_id: uuid.UUID
    check_id: uuid.UUID
    target_env: Optional[str] = Field(
        default=None,
        max_length=40,
        description="e.g. nginx, apache, cloudflare, express, generic",
    )
    role: Optional[STANDALONE_ADVISORY_ROLES] = Field(
        default=None,
        description="Optional perspective role: owner | developer | hosting | dns | security",
    )

    @field_validator("target_env")
    @classmethod
    def _validate_target_env(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if _CONTROL_CHAR_RE.search(v) or "\n" in v or "\r" in v or "\t" in v:
            raise ValueError("target_env must not contain control characters or newlines.")
        normalized = re.sub(r"\s+", " ", v).strip()
        if not normalized:
            return None
        if len(normalized) > 40 or not _TARGET_ENV_RE.match(normalized):
            raise ValueError("target_env must be an alphanumeric environment identifier without markup.")
        return normalized


class SecuritySummaryRequest(BaseModel):
    scan_id: uuid.UUID
    role: Optional[STANDALONE_ADVISORY_ROLES] = None


class SecurityPlanRequest(BaseModel):
    scan_id: uuid.UUID
    role: Optional[STANDALONE_ADVISORY_ROLES] = None


class ChatMessageTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=2000)

    @field_validator("content")
    @classmethod
    def _validate_turn_content(cls, v: str) -> str:
        cleaned = _CONTROL_CHAR_RE.sub("", v).strip()
        if not cleaned:
            raise ValueError("Conversation message content cannot be empty.")
        return cleaned


class AiChatRequest(BaseModel):
    scan_id: uuid.UUID
    message: str = Field(..., min_length=1, max_length=2000)
    conversation_history: Optional[List[ChatMessageTurn]] = Field(default=None, max_length=10)
    role: Optional[STANDALONE_ADVISORY_ROLES] = None

    @field_validator("message")
    @classmethod
    def _validate_message(cls, v: str) -> str:
        cleaned = _CONTROL_CHAR_RE.sub("", v).strip()
        if not cleaned:
            raise ValueError("Chat message cannot be empty.")
        return cleaned

    @field_validator("conversation_history")
    @classmethod
    def _validate_total_history_size(cls, v: Optional[List[ChatMessageTurn]]) -> Optional[List[ChatMessageTurn]]:
        if v is None:
            return None
        total_chars = sum(len(turn.content) for turn in v)
        if total_chars > 8000:
            raise ValueError("Total conversation_history size exceeds maximum allowed length (8000 chars).")
        return v


class AIResponseModel(BaseModel):
    content: str
    structured_data: Optional[Dict[str, Any]] = None
    provider_used: str
    model_used: str
    fallback_used: bool = False
    latency_ms: int = 0
    cached: bool = False


class AiUsageResponse(BaseModel):
    plan: str
    used: int
    limit: int
    remaining: int
    reset_at: str


class AiStatusResponse(BaseModel):
    enabled: bool
    available: bool
    plan_eligible: bool
