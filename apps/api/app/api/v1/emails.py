"""
Scanly API - Email Provider Webhook Receiver Endpoint (EMAIL-4)

Security Boundary:
- Exempts ONLY `POST /api/v1/emails/webhooks/resend` from Firebase user authentication so Resend's
  signed Svix deliveries can reach the ingestion pipeline.
- Never accepts Firebase user Bearer tokens as webhook authentication.
- Enforces bounded payload size and JSON content type before signature verification.
- Verifies Svix HMAC-SHA256 signature on exact raw HTTP request bytes prior to JSON parsing/DB persistence.
"""
import logging

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.rate_limit import check_rate_limit, get_client_ip
from app.db.session import get_sync_db
from app.schemas.email_webhook import WebhookPayloadValidationError
from app.services.email_webhook_service import (
    WebhookConfigurationError,
    WebhookSignatureError,
    ingest_resend_webhook_event,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/emails", tags=["Email Webhooks"])


@router.post("/webhooks/resend", status_code=status.HTTP_200_OK)
async def resend_webhook_receiver(request: Request):
    """
    Receives, authenticates, persists, and schedules processing for signed Resend Svix webhook events.
    """
    client_ip = get_client_ip(request)
    await check_rate_limit(
        f"webhook:resend:{client_ip}",
        max_requests=600,
        window_seconds=60,
        fail_closed=False,
    )

    content_type = (request.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    if content_type != "application/json":
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Content-Type must be application/json",
        )

    max_bytes = int(getattr(settings, "EMAIL_WEBHOOK_MAX_BODY_BYTES", 262_144) or 262_144)
    raw_content_length = request.headers.get("content-length")
    if raw_content_length is not None:
        try:
            if int(raw_content_length) > max_bytes:
                raise HTTPException(
                    status_code=413,
                    detail="Webhook payload exceeds maximum allowed size",
                )
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Content-Length header",
            )

    raw_body = await request.body()
    if len(raw_body) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail="Webhook payload exceeds maximum allowed size",
        )

    headers = dict(request.headers)
    sync_db = get_sync_db()
    try:
        return ingest_resend_webhook_event(
            sync_db,
            raw_body=raw_body,
            headers=headers,
        )
    except WebhookConfigurationError:
        sync_db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Webhook endpoint verification is not configured",
        )
    except WebhookSignatureError:
        sync_db.rollback()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid webhook signature",
        )
    except WebhookPayloadValidationError:
        sync_db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed webhook payload",
        )
    except SQLAlchemyError as exc:
        sync_db.rollback()
        logger.error("email_metric=webhook_db_unavailable error_type=%s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Temporary storage failure; retry later",
        )
    except HTTPException:
        sync_db.rollback()
        raise
    except Exception as exc:
        sync_db.rollback()
        logger.error("email_metric=webhook_ingest_error error_type=%s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Webhook ingestion failed",
        )
    finally:
        sync_db.close()
