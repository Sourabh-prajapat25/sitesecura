"""Add execution_state and monitoring reliability fields

Revision ID: 016_monitoring_reliability
Revises: 015_add_notification_preferences
Create Date: 2026-11-07 17:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = '016_monitoring_reliability'
down_revision: Union[str, None] = '015_add_notification_preferences'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    context = op.get_context()
    if getattr(context, "as_sql", False):
        op.add_column('monitoring', sa.Column('execution_state', sa.String(50), server_default='idle', nullable=False))
        op.add_column('monitoring', sa.Column('last_dispatched_at', sa.DateTime(timezone=True), nullable=True))
        op.add_column('monitoring', sa.Column('last_scan_started_at', sa.DateTime(timezone=True), nullable=True))
        op.add_column('monitoring', sa.Column('current_execution_id', postgresql.UUID(as_uuid=True), nullable=True))
        op.add_column('monitoring', sa.Column('retry_count', sa.Integer(), server_default='0', nullable=False))
        op.create_index('ix_monitoring_execution_state', 'monitoring', ['execution_state'], unique=False)
        op.create_index('ix_monitoring_current_execution_id', 'monitoring', ['current_execution_id'], unique=False)
        op.create_index('ix_monitoring_due_lookup', 'monitoring', ['enabled', 'status', 'next_run_at'], unique=False)
        return

    bind = op.get_bind()
    insp = sa.inspect(bind)
    mon_columns = [c['name'] for c in insp.get_columns('monitoring')]

    if 'execution_state' not in mon_columns:
        op.add_column('monitoring', sa.Column('execution_state', sa.String(50), server_default='idle', nullable=False))
        op.create_index('ix_monitoring_execution_state', 'monitoring', ['execution_state'], unique=False)

    if 'last_dispatched_at' not in mon_columns:
        op.add_column('monitoring', sa.Column('last_dispatched_at', sa.DateTime(timezone=True), nullable=True))

    if 'last_scan_started_at' not in mon_columns:
        op.add_column('monitoring', sa.Column('last_scan_started_at', sa.DateTime(timezone=True), nullable=True))

    if 'current_execution_id' not in mon_columns:
        op.add_column('monitoring', sa.Column('current_execution_id', postgresql.UUID(as_uuid=True), nullable=True))
        op.create_index('ix_monitoring_current_execution_id', 'monitoring', ['current_execution_id'], unique=False)

    if 'retry_count' not in mon_columns:
        op.add_column('monitoring', sa.Column('retry_count', sa.Integer(), server_default='0', nullable=False))

    existing_indexes = [idx['name'] for idx in insp.get_indexes('monitoring')]
    if 'ix_monitoring_due_lookup' not in existing_indexes:
        op.create_index('ix_monitoring_due_lookup', 'monitoring', ['enabled', 'status', 'next_run_at'], unique=False)

    # Standardize any existing 'error' status to 'failing' for UI compatibility
    op.execute("UPDATE monitoring SET status = 'failing' WHERE status = 'error';")


def downgrade() -> None:
    context = op.get_context()
    if getattr(context, "as_sql", False):
        op.drop_index('ix_monitoring_due_lookup', table_name='monitoring')
        op.drop_index('ix_monitoring_current_execution_id', table_name='monitoring')
        op.drop_index('ix_monitoring_execution_state', table_name='monitoring')
        op.drop_column('monitoring', 'retry_count')
        op.drop_column('monitoring', 'current_execution_id')
        op.drop_column('monitoring', 'last_scan_started_at')
        op.drop_column('monitoring', 'last_dispatched_at')
        op.drop_column('monitoring', 'execution_state')
        return

    bind = op.get_bind()
    insp = sa.inspect(bind)
    existing_indexes = [idx['name'] for idx in insp.get_indexes('monitoring')]
    if 'ix_monitoring_due_lookup' in existing_indexes:
        op.drop_index('ix_monitoring_due_lookup', table_name='monitoring')
    if 'ix_monitoring_current_execution_id' in existing_indexes:
        op.drop_index('ix_monitoring_current_execution_id', table_name='monitoring')
    if 'ix_monitoring_execution_state' in existing_indexes:
        op.drop_index('ix_monitoring_execution_state', table_name='monitoring')

    columns = [c['name'] for c in insp.get_columns('monitoring')]
    for col in ['retry_count', 'current_execution_id', 'last_scan_started_at', 'last_dispatched_at', 'execution_state']:
        if col in columns:
            op.drop_column('monitoring', col)
