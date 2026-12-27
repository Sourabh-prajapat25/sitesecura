"""Add featured_badges table for homepage directory badge management

Revision ID: 031_featured_badges
Revises: 030_blog_performance_indexes
Create Date: 2026-12-25
"""
import json
import uuid
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import context as alembic_context, op
import sqlalchemy as sa


revision: str = "031_featured_badges"
down_revision: Union[str, None] = "030_blog_performance_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _is_offline_mode() -> bool:
    try:
        return bool(alembic_context.is_offline_mode())
    except Exception:
        return False


def upgrade() -> None:
    is_offline = _is_offline_mode()
    bind = op.get_bind()
    has_table = False if is_offline else sa.inspect(bind).has_table("featured_badges")

    if not has_table:
        op.create_table(
            "featured_badges",
            sa.Column("id", sa.UUID(as_uuid=True), primary_key=True, default=uuid.uuid4),
            sa.Column("platform_name", sa.String(length=120), nullable=False),
            sa.Column("slug", sa.String(length=100), nullable=False),
            sa.Column("eyebrow_text", sa.String(length=60), nullable=True),
            sa.Column("listing_url", sa.String(length=1024), nullable=False),
            sa.Column(
                "asset_type",
                sa.String(length=32),
                nullable=False,
                server_default="text_pill",
            ),
            sa.Column("badge_image_path", sa.String(length=512), nullable=True),
            sa.Column("external_image_url", sa.String(length=1024), nullable=True),
            sa.Column("alt_text", sa.String(length=200), nullable=False),
            sa.Column(
                "surface_theme",
                sa.String(length=16),
                nullable=False,
                server_default="light",
            ),
            sa.Column(
                "open_in_new_tab",
                sa.Boolean(),
                nullable=False,
                server_default=sa.true(),
            ),
            sa.Column(
                "rel_policy",
                sa.String(length=64),
                nullable=False,
                server_default="noopener noreferrer",
            ),
            sa.Column(
                "display_order",
                sa.Integer(),
                nullable=False,
                server_default="0",
            ),
            sa.Column(
                "is_active",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            ),
            sa.Column(
                "verification_status",
                sa.String(length=32),
                nullable=False,
                server_default="unverified",
            ),
            sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_http_status", sa.Integer(), nullable=True),
            sa.Column("verification_notes", sa.Text(), nullable=True),
            sa.Column("embed_snippet_raw", sa.Text(), nullable=True),
            sa.Column("custom_emblem_json", sa.JSON(), nullable=True),
            sa.Column(
                "created_by_user_id",
                sa.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "updated_by_user_id",
                sa.UUID(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.CheckConstraint(
                "asset_type IN ('uploaded_asset', 'custom_emblem_text', 'text_pill', 'external_url', 'parsed_snippet')",
                name="ck_featured_badges_asset_type",
            ),
            sa.CheckConstraint(
                "verification_status IN ('unverified', 'pending_listing', 'verified_live', 'needs_review', 'unavailable')",
                name="ck_featured_badges_verification_status",
            ),
            sa.CheckConstraint(
                "surface_theme IN ('light', 'dark', 'auto')",
                name="ck_featured_badges_surface_theme",
            ),
        )

        op.create_index("ix_featured_badges_slug", "featured_badges", ["slug"], unique=True)
        op.create_index(
            "ix_featured_badges_display_order",
            "featured_badges",
            ["display_order"],
            unique=False,
        )
        op.create_index(
            "ix_featured_badges_is_active",
            "featured_badges",
            ["is_active"],
            unique=False,
        )
        op.create_index(
            "ix_featured_badges_verification_status",
            "featured_badges",
            ["verification_status"],
            unique=False,
        )
        op.create_index(
            "ix_featured_badges_active_order",
            "featured_badges",
            ["is_active", "display_order", "created_at"],
            unique=False,
        )

    # Idempotently seed initial directory drafts if missing (never overwrite existing records)
    from app.services.featured_badge_seed import build_initial_featured_badge_records

    existing_slugs = (
        set()
        if is_offline
        else {
            row[0]
            for row in bind.execute(sa.text("SELECT slug FROM featured_badges")).fetchall()
        }
    )
    now_utc = datetime.now(timezone.utc)
    missing_rows = []
    for rec in build_initial_featured_badge_records():
        if rec["slug"] in existing_slugs:
            continue
        missing_rows.append(
            {
                "id": uuid.uuid4(),
                "platform_name": rec["platform_name"],
                "slug": rec["slug"],
                "eyebrow_text": rec["eyebrow_text"],
                "listing_url": rec["listing_url"],
                "asset_type": rec["asset_type"],
                "badge_image_path": rec["badge_image_path"],
                "external_image_url": rec["external_image_url"],
                "alt_text": rec["alt_text"],
                "surface_theme": rec["surface_theme"],
                "open_in_new_tab": bool(rec["open_in_new_tab"]),
                "rel_policy": rec["rel_policy"],
                "display_order": int(rec["display_order"]),
                "is_active": False,  # Never auto-publish seeded records
                "verification_status": rec["verification_status"],
                "last_verified_at": rec["last_verified_at"],
                "last_http_status": rec["last_http_status"],
                "verification_notes": rec["verification_notes"],
                "embed_snippet_raw": rec["embed_snippet_raw"],
                "custom_emblem_json": (
                    json.dumps(rec["custom_emblem_json"])
                    if is_offline and rec["custom_emblem_json"] is not None
                    else rec["custom_emblem_json"]
                ),
                "created_by_user_id": None,
                "updated_by_user_id": None,
                "created_at": now_utc,
                "updated_at": now_utc,
            }
        )

    if missing_rows:
        featured_badges_tbl = sa.table(
            "featured_badges",
            sa.column("id", sa.UUID(as_uuid=True)),
            sa.column("platform_name", sa.String()),
            sa.column("slug", sa.String()),
            sa.column("eyebrow_text", sa.String()),
            sa.column("listing_url", sa.String()),
            sa.column("asset_type", sa.String()),
            sa.column("badge_image_path", sa.String()),
            sa.column("external_image_url", sa.String()),
            sa.column("alt_text", sa.String()),
            sa.column("surface_theme", sa.String()),
            sa.column("open_in_new_tab", sa.Boolean()),
            sa.column("rel_policy", sa.String()),
            sa.column("display_order", sa.Integer()),
            sa.column("is_active", sa.Boolean()),
            sa.column("verification_status", sa.String()),
            sa.column("last_verified_at", sa.DateTime(timezone=True)),
            sa.column("last_http_status", sa.Integer()),
            sa.column("verification_notes", sa.Text()),
            sa.column("embed_snippet_raw", sa.Text()),
            sa.column("custom_emblem_json", sa.Text() if is_offline else sa.JSON()),
            sa.column("created_by_user_id", sa.UUID(as_uuid=True)),
            sa.column("updated_by_user_id", sa.UUID(as_uuid=True)),
            sa.column("created_at", sa.DateTime(timezone=True)),
            sa.column("updated_at", sa.DateTime(timezone=True)),
        )
        op.bulk_insert(featured_badges_tbl, missing_rows)


def downgrade() -> None:
    is_offline = _is_offline_mode()
    bind = op.get_bind()
    has_table = True if is_offline else sa.inspect(bind).has_table("featured_badges")
    if has_table:
        op.drop_index("ix_featured_badges_active_order", table_name="featured_badges")
        op.drop_index("ix_featured_badges_verification_status", table_name="featured_badges")
        op.drop_index("ix_featured_badges_is_active", table_name="featured_badges")
        op.drop_index("ix_featured_badges_display_order", table_name="featured_badges")
        op.drop_index("ix_featured_badges_slug", table_name="featured_badges")
        op.drop_table("featured_badges")
