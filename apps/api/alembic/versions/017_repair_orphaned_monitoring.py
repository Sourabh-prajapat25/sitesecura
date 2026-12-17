"""Repair orphaned monitoring records and normalize legacy state

Revision ID: 017_repair_orphaned_monitoring
Revises: 016_monitoring_reliability
Create Date: 2026-12-03 13:20:00.000000

"""
from datetime import datetime, timedelta, timezone
from typing import Dict, Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "017_repair_orphaned_monitoring"
down_revision: Union[str, None] = "016_monitoring_reliability"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    context = op.get_context()
    if getattr(context, "as_sql", False):
        # Offline SQL generation fallback for legacy status / organization_id backfill
        op.execute(
            "UPDATE monitoring AS m SET organization_id = w.organization_id "
            "FROM websites AS w WHERE m.website_id = w.id "
            "AND (m.organization_id IS NULL OR m.organization_id != w.organization_id);"
        )
        op.execute("UPDATE monitoring SET status = 'failing' WHERE status = 'error';")
        return

    from app.core.permissions import get_plan_config, normalize_plan_name
    from app.services.monitoring_service import (
        MONITORING_SUBSCRIPTION_PAUSED_REASON,
        resolve_monitoring_frequency,
    )

    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    uuid_col = postgresql.UUID(as_uuid=True) if is_pg else sa.Uuid()

    # Schema-pinned SQLAlchemy Core table views containing ONLY columns present at revision 016
    # so running 001 -> head never fails when later migrations add columns (e.g. 019, 021).
    t_sub = sa.table(
        "subscriptions",
        sa.column("organization_id", uuid_col),
        sa.column("plan", sa.String),
        sa.column("status", sa.String),
    )
    t_org_member = sa.table(
        "organization_members",
        sa.column("organization_id", uuid_col),
        sa.column("user_id", uuid_col),
    )
    t_user = sa.table(
        "users",
        sa.column("id", uuid_col),
        sa.column("role", sa.String),
    )
    t_site = sa.table(
        "websites",
        sa.column("id", uuid_col),
        sa.column("organization_id", uuid_col),
        sa.column("status", sa.String),
        sa.column("monitoring_enabled", sa.Boolean),
        sa.column("monitoring_frequency", sa.String),
    )
    t_mon = sa.table(
        "monitoring",
        sa.column("id", uuid_col),
        sa.column("organization_id", uuid_col),
        sa.column("website_id", uuid_col),
        sa.column("enabled", sa.Boolean),
        sa.column("frequency", sa.String),
        sa.column("status", sa.String),
        sa.column("execution_state", sa.String),
        sa.column("current_execution_id", uuid_col),
        sa.column("retry_count", sa.Integer),
        sa.column("last_error", sa.Text),
        sa.column("next_run_at", sa.DateTime(timezone=True)),
        sa.column("created_at", sa.DateTime(timezone=True)),
        sa.column("updated_at", sa.DateTime(timezone=True)),
    )

    current_time = datetime.now(timezone.utc)
    org_plan_map: Dict[uuid.UUID, str] = {}
    for row in bind.execute(sa.select(t_sub.c.organization_id, t_sub.c.plan, t_sub.c.status)):
        org_plan_map[row.organization_id] = (
            normalize_plan_name(row.plan) if row.status in ("active", "trialing") else "free"
        )

    admin_rows = bind.execute(
        sa.select(t_org_member.c.organization_id)
        .select_from(t_org_member.join(t_user, t_user.c.id == t_org_member.c.user_id))
        .where(t_user.c.role == "admin")
    )
    for row in admin_rows:
        if row.organization_id is not None:
            org_plan_map[row.organization_id] = "admin"

    existing_rows = bind.execute(
        sa.select(
            t_mon.c.id.label("mon_id"),
            t_mon.c.organization_id.label("mon_org_id"),
            t_mon.c.website_id.label("mon_site_id"),
            t_mon.c.enabled.label("mon_enabled"),
            t_mon.c.frequency.label("mon_freq"),
            t_mon.c.status.label("mon_status"),
            t_mon.c.next_run_at.label("mon_next_run_at"),
            t_site.c.organization_id.label("site_org_id"),
            t_site.c.status.label("site_status"),
            t_site.c.monitoring_enabled.label("site_mon_enabled"),
            t_site.c.monitoring_frequency.label("site_mon_freq"),
        ).select_from(t_mon.join(t_site, t_site.c.id == t_mon.c.website_id))
    ).fetchall()

    seen_website_ids = set()
    stagger_idx = 0
    for r in existing_rows:
        seen_website_ids.add(r.mon_site_id)
        mon_updates: Dict[str, object] = {}
        site_updates: Dict[str, object] = {}

        if r.site_org_id is not None and r.mon_org_id != r.site_org_id:
            mon_updates["organization_id"] = r.site_org_id

        plan = org_plan_map.get(r.site_org_id, "free")
        plan_cfg = get_plan_config(plan)
        entitled = bool(plan_cfg.get("monitoring_allowed", False)) and r.site_status == "active"

        raw_freq = r.mon_freq if r.mon_freq in ("weekly", "daily") else "weekly"
        effective_freq = resolve_monitoring_frequency(plan, raw_freq)
        if r.mon_freq != effective_freq:
            mon_updates["frequency"] = effective_freq
        if r.site_mon_freq != effective_freq:
            site_updates["monitoring_frequency"] = effective_freq

        if r.mon_status == "error":
            mon_updates["status"] = "failing"

        if not r.mon_enabled:
            if r.site_mon_enabled:
                site_updates["monitoring_enabled"] = False
            if r.mon_status != "paused":
                mon_updates["status"] = "paused"
        elif not entitled:
            mon_updates["enabled"] = False
            mon_updates["status"] = "paused"
            mon_updates["execution_state"] = "idle"
            mon_updates["current_execution_id"] = None
            if r.site_status == "active":
                mon_updates["last_error"] = MONITORING_SUBSCRIPTION_PAUSED_REASON
            if r.site_mon_enabled:
                site_updates["monitoring_enabled"] = False
        elif not r.site_mon_enabled or r.mon_status == "paused":
            mon_updates["enabled"] = False
            mon_updates["status"] = "paused"
            mon_updates["execution_state"] = "idle"
            mon_updates["current_execution_id"] = None
            if r.site_mon_enabled:
                site_updates["monitoring_enabled"] = False
        elif r.mon_next_run_at is None:
            delay_sec = 300 + (stagger_idx % 48) * 180
            mon_updates["next_run_at"] = current_time + timedelta(seconds=delay_sec)
            stagger_idx += 1

        if mon_updates:
            mon_updates["updated_at"] = current_time
            bind.execute(sa.update(t_mon).where(t_mon.c.id == r.mon_id).values(**mon_updates))
        if site_updates:
            bind.execute(sa.update(t_site).where(t_site.c.id == r.mon_site_id).values(**site_updates))

    candidate_sites = bind.execute(
        sa.select(
            t_site.c.id,
            t_site.c.organization_id,
            t_site.c.status,
            t_site.c.monitoring_frequency,
        ).where(t_site.c.monitoring_enabled == sa.true())
    ).fetchall()

    for site_row in candidate_sites:
        if site_row.id in seen_website_ids:
            continue
        plan = org_plan_map.get(site_row.organization_id, "free")
        plan_cfg = get_plan_config(plan)
        entitled = bool(plan_cfg.get("monitoring_allowed", False)) and site_row.status == "active"

        if not entitled:
            bind.execute(
                sa.update(t_site).where(t_site.c.id == site_row.id).values(monitoring_enabled=False)
            )
            continue

        raw_freq = site_row.monitoring_frequency if site_row.monitoring_frequency in ("weekly", "daily") else "weekly"
        effective_freq = resolve_monitoring_frequency(plan, raw_freq)
        delay_sec = 300 + (stagger_idx % 48) * 180
        stagger_idx += 1
        bind.execute(
            sa.update(t_site).where(t_site.c.id == site_row.id).values(monitoring_frequency=effective_freq)
        )
        bind.execute(
            sa.insert(t_mon).values(
                id=uuid.uuid4(),
                website_id=site_row.id,
                organization_id=site_row.organization_id,
                enabled=True,
                frequency=effective_freq,
                status="active",
                execution_state="idle",
                current_execution_id=None,
                retry_count=0,
                last_error=None,
                next_run_at=current_time + timedelta(seconds=delay_sec),
                created_at=current_time,
                updated_at=current_time,
            )
        )


def downgrade() -> None:
    # Data repair migration makes no schema changes and is intentionally preserved forward-only
    # to avoid re-introducing NULL organization_id ownership or broken monitoring states.
    pass
