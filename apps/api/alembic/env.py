"""
Alembic Migration Environment Configuration for Scanly
"""
import asyncio
from logging.config import fileConfig
import sys
import os

from sqlalchemy import pool, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context

# Add app to path
current_dir = os.path.dirname(os.path.abspath(__file__))
app_dir = os.path.abspath(os.path.join(current_dir, ".."))
project_root = os.path.abspath(os.path.join(current_dir, "..", "..", ".."))
if app_dir not in sys.path:
    sys.path.insert(0, app_dir)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app.core.config import settings
from app.db.base import Base
import app.models  # load all models

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = settings.DATABASE_URL_SYNC
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def _ensure_postgresql_alembic_version_width(connection: Connection) -> None:
    """Ensure PostgreSQL alembic_version.version_num holds revision IDs longer than 32 chars.

    Migration 014_add_payment_provider_abstraction uses a 36-char revision ID while
    Alembic defaults to VARCHAR(32) on fresh empty databases. Creating or widening
    the version column upfront preserves historical migrations 014-018 unchanged.
    """
    if connection.dialect.name != "postgresql":
        return

    already_in_tx = connection.in_transaction()
    connection.execute(
        text(
            """
            DO $$
            BEGIN
                IF to_regclass(current_schema() || '.alembic_version') IS NULL THEN
                    CREATE TABLE alembic_version (
                        version_num VARCHAR(128) NOT NULL,
                        CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
                    );
                ELSE
                    IF EXISTS (
                        SELECT 1
                        FROM information_schema.columns
                        WHERE table_schema = current_schema()
                          AND table_name = 'alembic_version'
                          AND column_name = 'version_num'
                          AND character_maximum_length IS NOT NULL
                          AND character_maximum_length < 128
                    ) THEN
                        ALTER TABLE alembic_version
                            ALTER COLUMN version_num TYPE VARCHAR(128);
                    END IF;
                END IF;
            END $$;
            """
        )
    )
    if not already_in_tx:
        connection.commit()


def do_run_migrations(connection: Connection) -> None:
    _ensure_postgresql_alembic_version_width(connection)
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    from app.db.session import async_engine
    async with async_engine.connect() as connection:
        await connection.run_sync(do_run_migrations)


def run_migrations_online() -> None:
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
