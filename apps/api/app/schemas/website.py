"""
Scanly API - Website & Monitoring Schemas
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict, field_validator, model_validator
from app.schemas.shared import DashboardAlertItem


class WebsiteCreateRequest(BaseModel):
    domain: str = Field(..., min_length=3, max_length=255)
    name: Optional[str] = None
    monitoring_enabled: bool = False
    monitoring_frequency: str = Field(default="weekly", pattern="^(weekly|daily)$")


class WebsiteUpdateRequest(BaseModel):
    name: Optional[str] = None
    monitoring_enabled: Optional[bool] = None
    monitoring_frequency: Optional[str] = Field(default=None, pattern="^(weekly|daily)$")


class MonitoringEnableRequest(BaseModel):
    frequency: str = Field(default="weekly", pattern="^(weekly|daily)$")


class MonitoringUpdateRequest(BaseModel):
    enabled: Optional[bool] = None
    is_active: Optional[bool] = None
    frequency: Optional[str] = Field(default=None, pattern="^(weekly|daily)$")


class MonitoringIncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    website_id: uuid.UUID
    organization_id: uuid.UUID
    status: str  # open, recovered
    opened_at: datetime
    recovered_at: Optional[datetime] = None
    last_checked_at: datetime
    opening_scan_id: Optional[uuid.UUID] = None
    recovery_scan_id: Optional[uuid.UUID] = None
    failure_count: int = 1
    failure_reason_code: str
    failure_summary: str
    down_notification_sent_at: Optional[datetime] = None
    recovery_notification_sent_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class MonitoringResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    website_id: uuid.UUID
    organization_id: Optional[uuid.UUID] = None
    enabled: bool
    is_active: bool = True
    frequency: str
    status: str = "active"
    last_scan_id: Optional[uuid.UUID] = None
    last_run_at: Optional[datetime] = None
    next_run_at: Optional[datetime] = None
    last_success_at: Optional[datetime] = None
    last_failure_at: Optional[datetime] = None
    last_error: Optional[str] = None
    execution_state: str = "idle"
    last_dispatched_at: Optional[datetime] = None
    last_scan_started_at: Optional[datetime] = None
    retry_count: int = 0
    availability_status: str = "unknown"
    consecutive_down_count: int = 0
    is_overdue: bool = False
    created_at: datetime
    updated_at: datetime

    @field_validator("status", mode="before")
    @classmethod
    def _normalize_legacy_status(cls, value: Optional[str]) -> str:
        """Normalize legacy 'error' status values to canonical 'failing'."""
        if value == "error":
            return "failing"
        return value or "active"

    @model_validator(mode="after")
    def _compute_is_overdue(self) -> "MonitoringResponse":
        """Mark active non-running configs overdue when next_run_at passed by >120s."""
        if (
            self.enabled
            and self.status != "paused"
            and self.execution_state not in ("queued", "running")
            and self.next_run_at is not None
        ):
            next_dt = self.next_run_at
            if next_dt.tzinfo is None:
                next_dt = next_dt.replace(tzinfo=timezone.utc)
            if next_dt <= datetime.now(timezone.utc) - timedelta(seconds=120):
                self.is_overdue = True
        return self


class WebsiteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    domain: str
    normalized_domain: str
    status: str
    last_scan_id: Optional[uuid.UUID] = None
    last_scan_score: Optional[int] = None
    last_scan_risk: Optional[str] = None
    last_scan_at: Optional[datetime] = None
    critical_issues_count: int = 0
    warning_issues_count: int = 0
    is_verified: bool = False
    monitoring_enabled: bool
    monitoring_frequency: Optional[str] = None
    monitoring: Optional[MonitoringResponse] = None
    active_incident: Optional[MonitoringIncidentResponse] = None
    created_at: datetime
    updated_at: datetime


class BulkImportRowResult(BaseModel):
    domain: str
    name: str
    status: str  # imported, duplicate, invalid, limit_reached
    reason: Optional[str] = None


class BulkImportResponse(BaseModel):
    total_processed: int
    imported_count: int
    skipped_count: int
    results: List[BulkImportRowResult]


class MonitoringOverviewSummary(BaseModel):
    total_registered_websites: int = 0
    total_monitored_configured: int = 0
    monitoring_active: int = 0
    monitoring_paused: int = 0
    monitoring_failing: int = 0
    monitoring_running: int = 0
    monitoring_overdue: int = 0
    not_enrolled: int = 0
    upcoming_scheduled_scans: int = 0
    coverage_percent: int = 0


class MonitoringActivityItem(BaseModel):
    id: str
    event_type: str  # monitoring_enabled, monitoring_paused, monitoring_resumed, monitoring_updated, scheduled_scan_completed, scheduled_scan_failed
    title: str
    status: str
    website_id: Optional[uuid.UUID] = None
    website_domain: Optional[str] = None
    scan_id: Optional[uuid.UUID] = None
    frequency: Optional[str] = None
    detail: Optional[str] = None
    timestamp: datetime


class MonitoringOverviewResponse(BaseModel):
    plan: str
    monitoring_allowed: bool
    max_frequency: Optional[str] = None
    max_websites: int
    used_websites: int
    summary: MonitoringOverviewSummary
    websites: List[WebsiteResponse]
    recent_activity: List[MonitoringActivityItem]
    monitoring_alerts: List[DashboardAlertItem]
