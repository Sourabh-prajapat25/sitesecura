"""Make ai_generations.website_id nullable for standalone/claimed scans

Revision ID: 018_nullable_ai_gen_website
Revises: 017_repair_orphaned_monitoring
Create Date: 2026-12-03 16:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "018_nullable_ai_gen_website"
down_revision: Union[str, None] = "017_repair_orphaned_monitoring"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    context = op.get_context()
    if getattr(context, "as_sql", False):
        op.alter_column(
            "ai_generations",
            "website_id",
            existing_type=postgresql.UUID(as_uuid=True),
            nullable=True,
        )
        op.execute(
            "ALTER TABLE ai_generations DROP CONSTRAINT IF EXISTS ai_generations_website_id_fkey;"
        )
        op.create_foreign_key(
            "ai_generations_website_id_fkey",
            "ai_generations",
            "websites",
            ["website_id"],
            ["id"],
            ondelete="SET NULL",
        )
        return

    bind = op.get_bind()
    insp = sa.inspect(bind)
    if "ai_generations" not in insp.get_table_names():
        return

    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("ai_generations") as batch_op:
            batch_op.alter_column(
                "website_id",
                existing_type=sa.String(36),
                nullable=True,
            )
        return

    op.alter_column(
        "ai_generations",
        "website_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=True,
    )
    fks = insp.get_foreign_keys("ai_generations")
    for fk in fks:
        if fk.get("referred_table") == "websites" and fk.get("constrained_columns") == ["website_id"]:
            if fk.get("name"):
                op.drop_constraint(fk["name"], "ai_generations", type_="foreignkey")
    op.create_foreign_key(
        "ai_generations_website_id_fkey",
        "ai_generations",
        "websites",
        ["website_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    context = op.get_context()
    if getattr(context, "as_sql", False):
        op.execute(
            "UPDATE ai_generations AS a SET website_id = s.website_id "
            "FROM scans AS s WHERE a.scan_id = s.id AND a.website_id IS NULL AND s.website_id IS NOT NULL;"
        )
        op.execute("DELETE FROM ai_generations WHERE website_id IS NULL;")
        op.execute(
            "ALTER TABLE ai_generations DROP CONSTRAINT IF EXISTS ai_generations_website_id_fkey;"
        )
        op.create_foreign_key(
            "ai_generations_website_id_fkey",
            "ai_generations",
            "websites",
            ["website_id"],
            ["id"],
            ondelete="CASCADE",
        )
        op.alter_column(
            "ai_generations",
            "website_id",
            existing_type=postgresql.UUID(as_uuid=True),
            nullable=False,
        )
        return

    bind = op.get_bind()
    insp = sa.inspect(bind)
    if "ai_generations" not in insp.get_table_names():
        return

    # Re-link from parent scan where available, then clean unlinked cache/telemetry rows before restoring NOT NULL
    if bind.dialect.name == "postgresql":
        op.execute(
            "UPDATE ai_generations AS a SET website_id = s.website_id "
            "FROM scans AS s WHERE a.scan_id = s.id AND a.website_id IS NULL AND s.website_id IS NOT NULL;"
        )
    op.execute("DELETE FROM ai_generations WHERE website_id IS NULL;")

    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("ai_generations") as batch_op:
            batch_op.alter_column(
                "website_id",
                existing_type=sa.String(36),
                nullable=False,
            )
        return

    fks = insp.get_foreign_keys("ai_generations")
    for fk in fks:
        if fk.get("referred_table") == "websites" and fk.get("constrained_columns") == ["website_id"]:
            if fk.get("name"):
                op.drop_constraint(fk["name"], "ai_generations", type_="foreignkey")
    op.create_foreign_key(
        "ai_generations_website_id_fkey",
        "ai_generations",
        "websites",
        ["website_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.alter_column(
        "ai_generations",
        "website_id",
        existing_type=postgresql.UUID(as_uuid=True),
        nullable=False,
    )
