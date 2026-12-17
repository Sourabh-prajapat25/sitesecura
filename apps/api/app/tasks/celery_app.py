"""
Scanly API - Celery Application & Periodic Task Schedules
"""
import os
import sys
import uuid

# Ensure project root and apps/api directory are on python path
current_dir = os.path.dirname(os.path.abspath(__file__))
api_root = os.path.abspath(os.path.join(current_dir, "..", ".."))
project_root = os.path.abspath(os.path.join(api_root, "..", ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)
if api_root not in sys.path:
    sys.path.insert(0, api_root)

from celery import Celery
from celery.schedules import crontab
from app.core.config import settings

celery_app = Celery(
    "scanly_tasks",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.tasks.worker", "app.tasks.email_tasks"],
)

dispatch_interval_seconds = float(os.getenv("MONITORING_DISPATCH_INTERVAL_SECONDS", "60.0"))

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_connection_timeout=float(os.getenv("CELERY_BROKER_CONNECT_TIMEOUT", "2.0")),
    broker_connection_retry_on_startup=True,
    broker_transport_options={
        "visibility_timeout": int(os.getenv("CELERY_VISIBILITY_TIMEOUT", "3600")),
        "max_retries": int(os.getenv("CELERY_BROKER_MAX_RETRIES", "3")),
        "interval_start": 0.2,
        "interval_step": 0.2,
        "interval_max": 1.0,
        "socket_timeout": float(os.getenv("CELERY_BROKER_SOCKET_TIMEOUT", "3.0")),
        "socket_connect_timeout": float(os.getenv("CELERY_BROKER_CONNECT_TIMEOUT", "2.0")),
    },
    task_publish_retry_policy={
        "max_retries": 3,
        "interval_start": 0.2,
        "interval_step": 0.2,
        "interval_max": 1.0,
    },
    beat_schedule_filename=os.getenv("CELERYBEAT_SCHEDULE_FILENAME", "/var/lib/celery/beat-schedule"),
    task_time_limit=180,       # Max 3 mins per task
    task_soft_time_limit=120,
    task_default_queue="celery",
    task_routes={
        "app.tasks.email_tasks.send_email_task": {"queue": "email"},
        "app.tasks.email_tasks.process_email_delivery_task": {"queue": "email"},
        "app.tasks.email_tasks.send_weekly_security_digest_task": {"queue": "email"},
        "app.tasks.email_tasks.recover_pending_email_deliveries_task": {"queue": "email"},
        "app.tasks.email_tasks.process_email_webhook_event_task": {"queue": "email"},
        "app.tasks.email_tasks.recover_pending_email_webhook_events_task": {"queue": "email"},
        "app.tasks.email_tasks.send_billing_renewal_reminders_task": {"queue": "email"},
    },
)

# Celery Beat Scheduled Tasks
celery_app.conf.beat_schedule = {
    "periodic-monitoring-scheduler": {
        "task": "app.tasks.worker.schedule_monitored_scans_task",
        "schedule": dispatch_interval_seconds,  # Configurable recurring dispatcher (default 60s)
    },
    "weekly-ssl-expiry-checker": {
        "task": "app.tasks.worker.check_ssl_expiries_task",
        "schedule": crontab(hour=6, minute=0, day_of_week=1),  # Monday 06:00 UTC
    },
    "weekly-security-digest": {
        "task": "app.tasks.email_tasks.send_weekly_security_digest_task",
        "schedule": crontab(hour=8, minute=0, day_of_week=1),  # Monday 08:00 UTC
        "options": {"queue": "email"},
    },
    "daily-subscription-reconciler": {
        "task": "app.tasks.worker.reconcile_active_subscriptions_task",
        "schedule": crontab(hour=3, minute=0),  # Daily 03:00 UTC
    },
    "daily-billing-renewal-reminders": {
        "task": "app.tasks.email_tasks.send_billing_renewal_reminders_task",
        "schedule": crontab(hour=4, minute=0),  # Daily 04:00 UTC after reconciler
        "options": {"queue": "email"},
    },
    "stale-scan-watchdog": {
        "task": "app.tasks.worker.recover_stale_scans_task",
        "schedule": crontab(minute="*/10"),  # Run every 10 minutes to recover any orphaned or hung scans
    },
    "email-recovery-reconciler": {
        "task": "app.tasks.email_tasks.recover_pending_email_deliveries_task",
        "schedule": crontab(minute="*/5"),  # Re-dispatch stuck pending/expired email deliveries
        "options": {"queue": "email"},
    },
    "email-webhook-recovery-reconciler": {
        "task": "app.tasks.email_tasks.recover_pending_email_webhook_events_task",
        "schedule": crontab(minute="*/5"),  # Re-dispatch durable webhook events pending recovery
        "options": {"queue": "email"},
    },
    "partner-commission-hold-promoter": {
        "task": "app.tasks.worker.promote_due_held_partner_commissions_task",
        "schedule": crontab(minute="*/15"),  # Promote elapsed 14-day held commissions to eligible (UTC)
    },
}

