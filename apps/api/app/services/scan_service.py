"""
Scanly API - Scan Service
Orchestrates scan execution, database persistence, recommendation mapping, and report generation.
"""
import os
import sys
import uuid
import logging
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any

# Ensure project root (containing 'scanner' package) is on python path when invoked from apps/api
_current_dir = os.path.dirname(os.path.abspath(__file__))
_project_root = os.path.abspath(os.path.join(_current_dir, "..", "..", "..", ".."))
if _project_root not in sys.path:
    sys.path.insert(0, _project_root)

from sqlalchemy import select, desc, delete
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.clock import get_current_time
from app.core.sanitization import sanitize_monitoring_error
from app.models.scan import Scan, ScanCheck, Report
from app.models.website import Website
from app.models.user import Organization, User
from app.models.billing import Subscription
from app.core.permissions import normalize_plan_name
from app.services.pdf_service import generate_pdf_report
from scanner.runner import run_security_scan
from scanner.models import ScanResult, CheckStatus

logger = logging.getLogger(__name__)


def _dispatch_scan_completion_notifications(
    sync_db: Session,
    *,
    scan: Optional[Scan],
    target_org_id: Optional[uuid.UUID],
) -> None:
    """
    Dispatches asynchronous scan completion emails through EMAIL-3 ONLY for committed,
    completed authenticated manual/deep scans (never failed, cancelled, public, or recurring
    monitoring scans which already have dedicated change alerts).
    """
    if scan is None or scan.status != "completed" or target_org_id is None:
        return
    if (scan.scan_type or "").strip().lower() not in ("manual", "deep"):
        return

    from app.services.email_dispatch_service import (
        EmailDispatchService,
        resolve_org_alert_recipients,
    )

    try:
        recipients = resolve_org_alert_recipients(sync_db, target_org_id)
        score_val = int(scan.score or 0)
        risk_val = str(scan.risk_level or "Unknown")
        passed_val = int(scan.passed_checks_count or 0)
        total_val = int(scan.total_checks_count or 0)

        for rec in recipients:
            EmailDispatchService.dispatch_email(
                sync_db,
                recipient_email=rec["email"],
                subject=f"Security Scan Completed for {scan.domain} — Score: {score_val}/100",
                text_content=(
                    f"Security scan completed for {scan.domain}. "
                    f"Score: {score_val}/100 ({risk_val})."
                ),
                category="monitoring",
                scope="scan_completion",
                event_key=f"scan:{scan.id}:completed",
                template_id="scan_completion",
                template_context={
                    "domain": scan.domain,
                    "score": score_val,
                    "risk_level": risk_val,
                    "scan_id": str(scan.id),
                    "passed_checks": passed_val,
                    "total_checks": total_val,
                },
                organization_id=target_org_id,
                user_id=rec["user_id"],
                user_preferences=rec["preferences"],
                alert_type="scan_completion",
                commit=True,
            )
    except Exception as exc:
        logger.warning(
            "email_metric=scan_completion_dispatch_failed scan_id=%s error_type=%s",
            scan.id,
            type(exc).__name__,
        )
from scanner.network import SafeNetworkConfig

logger = logging.getLogger(__name__)


def execute_scan_job(scan_id: uuid.UUID, sync_db: Session) -> Scan:
    """
    Synchronous worker job executed by Celery worker:
    1. Loads scan from DB
    2. Runs defensive security scanner
    3. Persists check findings and score
    4. Updates website last_scan_id and score if linked
    5. Generates PDF report
    """
    stmt = select(Scan).where(Scan.id == scan_id)
    scan = sync_db.execute(stmt).scalar_one_or_none()

    if not scan:
        logger.error(f"Scan {scan_id} not found in database.")
        return None

    # State transition guard: Never re-run a completed scan
    if scan.status == "completed":
        logger.info(f"Scan {scan_id} is already completed. Skipping redundant execution.")
        return scan

    # State transition guard: Never re-run a terminal failed or cancelled scan
    if scan.status == "failed" and scan.completed_at is not None:
        logger.info(f"Scan {scan_id} is already in terminal failed state. Skipping.")
        return scan
    if scan.status in ("canceled", "cancelled"):
        logger.info(f"Scan {scan_id} was cancelled before execution. Skipping.")
        return scan

    scan.status = "running"
    if not scan.started_at:
        scan.started_at = get_current_time()
    sync_db.commit()

    try:
        # Build safe network configuration from application settings
        configured_dns = (
            [ns.strip() for ns in settings.SCANNER_DNS_NAMESERVERS.split(",") if ns.strip()]
            if settings.SCANNER_DNS_NAMESERVERS
            else None
        )
        fallback_dns = tuple(
            ns.strip()
            for ns in (settings.SCANNER_DNS_FALLBACK_NAMESERVERS or "1.1.1.1,8.8.8.8").split(",")
            if ns.strip()
        ) or ("1.1.1.1", "8.8.8.8")

        net_config = SafeNetworkConfig(
            max_redirects=settings.SCANNER_MAX_REDIRECTS,
            max_response_bytes=settings.SCANNER_MAX_RESPONSE_BYTES,
            connect_timeout=settings.SCANNER_CONNECT_TIMEOUT,
            read_timeout=settings.SCANNER_READ_TIMEOUT,
            write_timeout=settings.SCANNER_WRITE_TIMEOUT,
            pool_timeout=settings.SCANNER_POOL_TIMEOUT,
            total_timeout=settings.SCANNER_TIMEOUT_SECONDS,
            dns_nameservers=configured_dns,
            allow_public_dns_fallback=settings.SCANNER_DNS_ALLOW_PUBLIC_FALLBACK,
            dns_fallback_nameservers=fallback_dns,
            dns_per_server_timeout=settings.SCANNER_DNS_PER_SERVER_TIMEOUT,
            dns_query_timeout=settings.SCANNER_DNS_QUERY_TIMEOUT,
        )
        # Support artificial delay for test failure injection (e.g. worker kill mid-scan)
        scan_delay = os.getenv("MONITORING_TEST_SCAN_DELAY")
        if scan_delay:
            try:
                import time
                time.sleep(float(scan_delay))
            except (ValueError, TypeError):
                pass

        # Run real scanner engine with safe network configuration
        scan_res: ScanResult = run_security_scan(
            scan.domain,
            timeout_seconds=settings.SCANNER_TIMEOUT_SECONDS,
            config=net_config,
        )

        scan.status = "completed"
        scan.normalized_domain = scan_res.normalized_domain
        scan.target_ip = scan_res.target_ip
        scan.score = scan_res.score
        scan.risk_level = scan_res.risk_level.value if hasattr(scan_res.risk_level, "value") else str(scan_res.risk_level)
        scan.score_breakdown = scan_res.score_breakdown
        scan.passed_checks_count = scan_res.passed_checks_count
        scan.total_checks_count = scan_res.total_checks_count
        scan.scan_duration_ms = scan_res.scan_duration_ms
        scan.completed_at = get_current_time()
        scan.error_message = scan_res.error_message

        existing_meta = dict(scan.scan_metadata) if isinstance(scan.scan_metadata, dict) else {}
        if getattr(scan_res, "scan_metadata", None):
            existing_meta.update(scan_res.scan_metadata)
        existing_meta.setdefault("scanner_version", getattr(scan_res, "scanner_version", "1.2.0"))
        existing_meta.setdefault("scoring_version", getattr(scan_res, "scoring_version", "1.1.0"))
        existing_meta["environment"] = settings.ENVIRONMENT
        if getattr(scan_res, "availability_probe", None):
            probe = scan_res.availability_probe
            existing_meta["availability_probe"] = {
                "ssrf_rejected": bool(probe.get("ssrf_rejected", False)),
                "http_available": bool(probe.get("http_available", False)),
                "https_available": bool(probe.get("https_available", False)),
                "http_status": probe.get("http_status"),
                "https_status": probe.get("https_status"),
                "error_code": str(probe.get("error_code"))[:100] if probe.get("error_code") else None,
            }
        scan.scan_metadata = existing_meta

        # Idempotency guard: Purge any partial/existing checks for this scan_id to prevent duplicates on retry
        sync_db.execute(delete(ScanCheck).where(ScanCheck.scan_id == scan.id))

        # Persist individual scan checks
        check_models: List[ScanCheck] = []
        for finding in scan_res.findings:
            check = ScanCheck(
                id=uuid.uuid4(),
                scan_id=scan.id,
                check_type=finding.check_type,
                name=finding.name,
                status=finding.status.value if hasattr(finding.status, "value") else str(finding.status),
                severity=finding.severity.value if hasattr(finding.severity, "value") else str(finding.severity),
                score_impact=finding.score_impact,
                title=finding.title,
                summary=finding.summary,
                why_it_matters=finding.why_it_matters,
                how_to_fix=finding.how_to_fix,
                estimated_fix_minutes=finding.estimated_fix_minutes,
                documentation_url=finding.documentation_url,
                technical_details=finding.technical_details,
                evidence=finding.evidence,
                confidence=finding.confidence,
            )
            sync_db.add(check)
            check_models.append(check)

        sync_db.flush()

        # Resolve organization and subscription plan
        org = None
        plan = "free"
        target_org_id = scan.organization_id

        if scan.website_id:
            w_stmt = select(Website).where(Website.id == scan.website_id)
            website = sync_db.execute(w_stmt).scalar_one_or_none()
            if website:
                website.last_scan_id = scan.id
                if website.organization_id:
                    target_org_id = website.organization_id

        if target_org_id:
            o_stmt = select(Organization).where(Organization.id == target_org_id)
            org = sync_db.execute(o_stmt).scalar_one_or_none()
            sub_stmt = select(Subscription).where(Subscription.organization_id == target_org_id)
            sub = sync_db.execute(sub_stmt).scalar_one_or_none()
            if sub and sub.status in ("active", "trialing"):
                plan = normalize_plan_name(sub.plan)

        # Generate PDF report safely with single-report idempotency guard
        try:
            storage_dir = os.path.abspath(settings.STORAGE_PATH)
            pdf_path = generate_pdf_report(scan, check_models, org=org, plan=plan, output_directory=storage_dir)
            pdf_size = os.path.getsize(pdf_path) if os.path.exists(pdf_path) else None
            rep_stmt = select(Report).where(Report.scan_id == scan.id)
            existing_report = sync_db.execute(rep_stmt).scalar_one_or_none()
            if existing_report:
                if not existing_report.website_id and scan.website_id:
                    existing_report.website_id = scan.website_id
                existing_report.pdf_path = pdf_path
                existing_report.file_size_bytes = pdf_size
            else:
                report = Report(
                    id=uuid.uuid4(),
                    organization_id=scan.organization_id or target_org_id,
                    scan_id=scan.id,
                    website_id=scan.website_id,
                    report_number=f"RPT-{scan.created_at.strftime('%Y%m%d')}-{scan.id.hex[:6].upper()}",
                    pdf_path=pdf_path,
                    file_size_bytes=pdf_size,
                )
                sync_db.add(report)
        except Exception as e:
            logger.error(f"PDF generation failed for scan {scan.id}: {sanitize_monitoring_error(str(e))}")

        sync_db.commit()
        _dispatch_scan_completion_notifications(
            sync_db,
            scan=scan,
            target_org_id=scan.organization_id or target_org_id,
        )
        logger.info(
            f"Scan {scan.id} (website_id={scan.website_id}) completed successfully with score {scan.score}."
        )
        return scan

    except Exception as e:
        safe_err = sanitize_monitoring_error(str(e), max_length=500)
        logger.error(
            f"Scan execution failed for scan {scan_id} "
            f"(website_id={scan.website_id if scan else 'unknown'}): {safe_err}"
        )
        if scan and scan.status != "completed":
            scan.status = "failed"
            scan.error_message = safe_err
            scan.completed_at = get_current_time()
            if scan.organization_id:
                try:
                    from app.services.entitlement_service import refund_scan_quota_sync
                    refund_scan_quota_sync(sync_db, scan.organization_id, scan=scan)
                except Exception as q_err:
                    logger.warning(f"Could not refund quota for failed scan {scan_id}: {sanitize_monitoring_error(str(q_err))}")
            sync_db.commit()
        return scan


def execute_deep_scan_job(scan_id: uuid.UUID, sync_db: Session) -> Optional[Scan]:
    """
    Synchronous worker job for Deep Website Security Scans:
    1. Loads scan record from database
    2. Resolves organization plan limits (max_pages: 50 Pro, 100 Agency)
    3. Executes modular deep crawler, discovery, and multi-page audits
    4. Persists check findings, score breakdown, and crawl metadata
    5. Updates website last_scan_id and score
    """
    from scanner.deep import run_deep_security_scan, DeepScanConfig

    stmt = select(Scan).where(Scan.id == scan_id)
    scan = sync_db.execute(stmt).scalar_one_or_none()

    if not scan:
        logger.error(f"Deep Scan {scan_id} not found in database.")
        return None

    # State transition guard: Never re-run a completed scan
    if scan.status == "completed":
        logger.info(f"Deep scan {scan_id} is already completed. Skipping redundant execution.")
        return scan

    # State transition guard: Never re-run a terminal failed or cancelled scan
    if scan.status == "failed" and scan.completed_at is not None:
        logger.info(f"Deep scan {scan_id} is already in terminal failed state. Skipping.")
        return scan
    if scan.status in ("canceled", "cancelled"):
        logger.info(f"Deep scan {scan_id} was cancelled before execution. Skipping.")
        return scan

    scan.status = "running"
    if not scan.started_at:
        scan.started_at = get_current_time()
    sync_db.commit()

    try:
        # Resolve organization and subscription plan
        org = None
        plan = "pro"
        target_org_id = scan.organization_id

        if scan.website_id:
            w_stmt = select(Website).where(Website.id == scan.website_id)
            website = sync_db.execute(w_stmt).scalar_one_or_none()
            if website and website.organization_id:
                target_org_id = website.organization_id

        if target_org_id:
            o_stmt = select(Organization).where(Organization.id == target_org_id)
            org = sync_db.execute(o_stmt).scalar_one_or_none()
            sub_stmt = select(Subscription).where(Subscription.organization_id == target_org_id)
            sub = sync_db.execute(sub_stmt).scalar_one_or_none()
            if sub and sub.status in ("active", "trialing"):
                plan = normalize_plan_name(sub.plan)

        # Build deep scan configuration based on plan limits
        max_p = 100 if plan == "agency" else 50
        deep_config = DeepScanConfig(
            max_pages=max_p,
            max_depth=2,
            connect_timeout=settings.SCANNER_CONNECT_TIMEOUT,
            read_timeout=settings.SCANNER_READ_TIMEOUT,
            total_scan_timeout_seconds=settings.SCANNER_TIMEOUT_SECONDS * 3,
        )

        deep_res = run_deep_security_scan(
            target_domain=scan.domain,
            plan=plan,
            config=deep_config,
        )

        scan.status = "completed"
        scan.normalized_domain = deep_res.normalized_domain
        scan.target_ip = deep_res.target_ip
        scan.score = deep_res.score
        scan.risk_level = deep_res.risk_level.value if hasattr(deep_res.risk_level, "value") else str(deep_res.risk_level)
        scan.score_breakdown = deep_res.score_breakdown
        scan.passed_checks_count = deep_res.passed_checks_count
        scan.total_checks_count = deep_res.total_checks_count
        scan.scan_duration_ms = deep_res.scan_duration_ms
        scan.completed_at = deep_res.completed_at
        scan.error_message = deep_res.error_message
        scan.scan_metadata = deep_res.scan_metadata

        # Idempotency guard: Purge any partial/existing checks for this scan_id to prevent duplicates on retry
        sync_db.execute(delete(ScanCheck).where(ScanCheck.scan_id == scan.id))

        # Persist individual scan checks
        check_models: List[ScanCheck] = []
        for finding in deep_res.findings:
            check = ScanCheck(
                id=uuid.uuid4(),
                scan_id=scan.id,
                check_type=finding.check_type,
                name=finding.name,
                status=finding.status.value if hasattr(finding.status, "value") else str(finding.status),
                severity=finding.severity.value if hasattr(finding.severity, "value") else str(finding.severity),
                score_impact=finding.score_impact,
                title=finding.title,
                summary=finding.summary,
                why_it_matters=finding.why_it_matters,
                how_to_fix=finding.how_to_fix,
                estimated_fix_minutes=finding.estimated_fix_minutes,
                documentation_url=finding.documentation_url,
                technical_details=finding.technical_details,
                evidence=finding.evidence,
                confidence=finding.confidence,
            )
            sync_db.add(check)
            check_models.append(check)

        sync_db.flush()

        if scan.website_id:
            w_stmt = select(Website).where(Website.id == scan.website_id)
            website = sync_db.execute(w_stmt).scalar_one_or_none()
            if website:
                website.last_scan_id = scan.id

        # Generate PDF report safely with single-report idempotency guard
        try:
            storage_dir = os.path.abspath(settings.STORAGE_PATH)
            pdf_path = generate_pdf_report(scan, check_models, org=org, plan=plan, output_directory=storage_dir)
            pdf_size = os.path.getsize(pdf_path) if os.path.exists(pdf_path) else None
            rep_stmt = select(Report).where(Report.scan_id == scan.id)
            existing_report = sync_db.execute(rep_stmt).scalar_one_or_none()
            if existing_report:
                if not existing_report.website_id and scan.website_id:
                    existing_report.website_id = scan.website_id
                existing_report.pdf_path = pdf_path
                existing_report.file_size_bytes = pdf_size
            else:
                report = Report(
                    id=uuid.uuid4(),
                    organization_id=scan.organization_id or target_org_id,
                    scan_id=scan.id,
                    website_id=scan.website_id,
                    report_number=f"RPT-{scan.created_at.strftime('%Y%m%d')}-{scan.id.hex[:6].upper()}",
                    pdf_path=pdf_path,
                    file_size_bytes=pdf_size,
                )
                sync_db.add(report)
        except Exception as e:
            logger.warning(f"Deep scan PDF generation skipped or failed for scan {scan.id}: {sanitize_monitoring_error(str(e))}")

        sync_db.commit()
        _dispatch_scan_completion_notifications(
            sync_db,
            scan=scan,
            target_org_id=scan.organization_id or target_org_id,
        )
        logger.info(
            f"Deep Scan {scan.id} (website_id={scan.website_id}) completed successfully with score {scan.score}."
        )
        return scan

    except Exception as e:
        safe_err = sanitize_monitoring_error(str(e), max_length=500)
        logger.error(
            f"Deep scan execution failed for scan {scan_id} "
            f"(website_id={scan.website_id if scan else 'unknown'}): {safe_err}"
        )
        if scan and scan.status != "completed":
            scan.status = "failed"
            scan.error_message = safe_err
            scan.completed_at = get_current_time()
            if scan.organization_id:
                try:
                    from app.services.entitlement_service import refund_scan_quota_sync
                    refund_scan_quota_sync(sync_db, scan.organization_id, scan=scan)
                except Exception as q_err:
                    logger.warning(f"Could not refund quota for failed deep scan {scan_id}: {sanitize_monitoring_error(str(q_err))}")
            sync_db.commit()
        return scan
