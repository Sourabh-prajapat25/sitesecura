"""
SiteSecura - Public Agency Partner Program Intake Router (Phase 1B)

Provides ONLY the unauthenticated application submission intake endpoint.
Deliberately exposes zero public GET/LIST endpoints so applicant contact details
and application records remain strictly server-side for manual admin review.
"""
import hashlib
import logging
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import check_rate_limit
from app.db.session import get_db
from app.schemas.partner import PartnerApplicationCreate, PartnerApplicationResponse
from app.services.partner_application_service import submit_partner_application

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/partner-applications", tags=["Partner Applications"])

_MAX_PAYLOAD_BYTES = 32_768
_RATE_LIMIT_MAX_REQUESTS = 5
_RATE_LIMIT_WINDOW_SECONDS = 900  # 15 minutes


def _rate_limit_key_from_request(request: Request) -> str:
    """
    Uses verified socket client host directly without trusting unverified proxy headers
    when no dedicated trusted proxy allowlist is configured.
    Hashes the host into the Redis key for privacy-conscious rate tracking.
    """
    raw_host = request.client.host if request.client and request.client.host else "unknown"
    host_hash = hashlib.sha256(raw_host.encode("utf-8")).hexdigest()[:24]
    return f"ratelimit:partner_applications:{host_hash}"


@router.post(
    "",
    response_model=PartnerApplicationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit Agency Partner Program Application",
    description="Validates and records an Agency Partner Program application in pending review status.",
)
async def create_partner_application(
    request: Request,
    response: Response,
    payload: PartnerApplicationCreate,
    db: AsyncSession = Depends(get_db),
) -> PartnerApplicationResponse:
    content_length = request.headers.get("content-length")
    if content_length:
        try:
            if int(content_length) > _MAX_PAYLOAD_BYTES:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail={
                        "error": {
                            "code": "PAYLOAD_TOO_LARGE",
                            "message": "Application payload exceeds maximum allowed size.",
                        }
                    },
                )
        except ValueError:
            pass

    if payload.company_fax_trap and payload.company_fax_trap.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "INVALID_SUBMISSION",
                    "message": "Submission could not be processed. Please review your form and try again.",
                }
            },
        )

    await check_rate_limit(
        key=_rate_limit_key_from_request(request),
        max_requests=_RATE_LIMIT_MAX_REQUESTS,
        window_seconds=_RATE_LIMIT_WINDOW_SECONDS,
    )

    result = await submit_partner_application(db, payload)
    if result.was_duplicate_replay:
        response.status_code = status.HTTP_200_OK

    return PartnerApplicationResponse(
        application_reference=result.application_reference,
        status=result.status,
        submitted_at=result.submitted_at,
        acknowledgement_email_status=result.acknowledgement_email_status,
        message=result.message,
    )
