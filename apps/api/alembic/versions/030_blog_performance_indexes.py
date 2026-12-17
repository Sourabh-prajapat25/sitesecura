"""Add blog performance indexes (category_id B-tree and safe PostgreSQL pg_trgm indexes)

Revision ID: 030_blog_performance_indexes
Revises: 029_align_subscriptions_billing_indexes
Create Date: 2026-12-17
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "030_blog_performance_indexes"
down_revision: Union[str, None] = "029_align_subscriptions_billing_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "blog_posts" not in inspector.get_table_names():
        return

    existing_indexes = {idx["name"] for idx in inspector.get_indexes("blog_posts")}
    if "ix_blog_posts_category_id" not in existing_indexes:
        op.create_index("ix_blog_posts_category_id", "blog_posts", ["category_id"], unique=False)

    if bind.dialect.name == "postgresql":
        avail = bind.execute(
            sa.text("SELECT 1 FROM pg_available_extensions WHERE name = 'pg_trgm'")
        ).scalar()
        if avail:
            # Attempt extension creation inside a savepoint so non-superuser roles fail gracefully
            nested = bind.begin_nested()
            try:
                bind.execute(sa.text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
                nested.commit()
            except Exception:
                nested.rollback()

            installed = bind.execute(
                sa.text("SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm'")
            ).scalar()
            if installed:
                op.execute(
                    sa.text(
                        "CREATE INDEX IF NOT EXISTS ix_blog_posts_title_trgm "
                        "ON blog_posts USING gin (title gin_trgm_ops)"
                    )
                )
                op.execute(
                    sa.text(
                        "CREATE INDEX IF NOT EXISTS ix_blog_posts_excerpt_trgm "
                        "ON blog_posts USING gin (excerpt gin_trgm_ops)"
                    )
                )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "blog_posts" not in inspector.get_table_names():
        return

    if bind.dialect.name == "postgresql":
        op.execute(sa.text("DROP INDEX IF EXISTS ix_blog_posts_excerpt_trgm"))
        op.execute(sa.text("DROP INDEX IF EXISTS ix_blog_posts_title_trgm"))

    existing_indexes = {idx["name"] for idx in inspector.get_indexes("blog_posts")}
    if "ix_blog_posts_category_id" in existing_indexes:
        op.drop_index("ix_blog_posts_category_id", table_name="blog_posts")
