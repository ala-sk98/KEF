"""Database connection pool and lifecycle management.

Provides an asyncpg connection pool for PostgreSQL.
"""

import json
import logging
from collections.abc import AsyncIterator

import asyncpg

logger = logging.getLogger(__name__)

_pool: asyncpg.Pool | None = None

# DDL for creating tables (idempotent with IF NOT EXISTS)
_CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS jobs (
    id SERIAL PRIMARY KEY,
    job_id VARCHAR(36) UNIQUE NOT NULL,
    job_type VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    params JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    progress DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    progress_message TEXT NOT NULL DEFAULT '',
    result JSONB,
    error TEXT,
    logs TEXT,
    pipeline_run_id VARCHAR(36),
    pipeline_step INTEGER,
    last_heartbeat_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS ix_jobs_job_id ON jobs (job_id);
CREATE INDEX IF NOT EXISTS ix_jobs_status ON jobs (status);
CREATE INDEX IF NOT EXISTS ix_jobs_created_at ON jobs (created_at);
CREATE INDEX IF NOT EXISTS ix_jobs_pipeline ON jobs (pipeline_run_id, pipeline_step);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    id SERIAL PRIMARY KEY,
    pipeline_run_id VARCHAR(36) UNIQUE NOT NULL,
    preset VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'running',
    params JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS ix_pipeline_runs_pipeline_run_id ON pipeline_runs (pipeline_run_id);
CREATE INDEX IF NOT EXISTS ix_pipeline_runs_status ON pipeline_runs (status);
CREATE INDEX IF NOT EXISTS ix_pipeline_runs_created_at ON pipeline_runs (created_at);

CREATE TABLE IF NOT EXISTS pipeline_steps (
    id SERIAL PRIMARY KEY,
    pipeline_run_id VARCHAR(36) NOT NULL REFERENCES pipeline_runs(pipeline_run_id) ON DELETE CASCADE,
    step INTEGER NOT NULL,
    job_type VARCHAR(50) NOT NULL,
    job_id VARCHAR(36),
    status VARCHAR(20) NOT NULL DEFAULT 'pending'
);

CREATE UNIQUE INDEX IF NOT EXISTS ix_pipeline_steps_unique ON pipeline_steps (pipeline_run_id, step);

"""


def _quote_ident(identifier: str) -> str:
    """Safely quote a SQL identifier."""
    return '"' + identifier.replace('"', '""') + '"'


def _parse_dsn(database_url: str) -> str:
    """Convert a SQLAlchemy-style URL to a standard PostgreSQL DSN.

    Handles both ``postgresql+asyncpg://`` and ``postgresql://`` prefixes.
    """
    return database_url.replace("postgresql+asyncpg://", "postgresql://")


async def init_db(database_url: str | None = None) -> asyncpg.Pool:
    """Initialize the connection pool and create tables.

    Args:
        database_url: PostgreSQL connection string.
            Defaults to settings.DATABASE_URL if not provided.

    Returns:
        The created asyncpg Pool.
    """
    global _pool

    if database_url is None:
        from src.utils.config import settings

        database_url = settings.DATABASE_URL

    dsn = _parse_dsn(database_url)

    from src.utils.config import settings as _settings

    db_schema = _settings.DB_SCHEMA

    async def _init_connection(conn: asyncpg.Connection) -> None:
        """Register JSON/JSONB codecs on every new connection."""
        await conn.set_type_codec("json", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")
        await conn.set_type_codec("jsonb", encoder=json.dumps, decoder=json.loads, schema="pg_catalog")

    # Set search_path via server_settings so it becomes the session default.
    # asyncpg does RESET ALL when returning connections to the pool, which
    # resets search_path to the session default (not the system default).
    # Using server_settings ensures search_path survives pool recycling.
    _pool = await asyncpg.create_pool(
        dsn,
        min_size=2,
        max_size=20,
        init=_init_connection,
        server_settings={"search_path": db_schema},
    )

    async with _pool.acquire() as conn:
        quoted_schema = _quote_ident(db_schema)
        await conn.execute(f"CREATE SCHEMA IF NOT EXISTS {quoted_schema}")

        # Ensure schema is discoverable and readable for all database users.
        await conn.execute(f"GRANT USAGE ON SCHEMA {quoted_schema} TO PUBLIC")
        await conn.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA {quoted_schema} TO PUBLIC")
        await conn.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA {quoted_schema} GRANT SELECT ON TABLES TO PUBLIC")

        await conn.execute(_CREATE_TABLES_SQL)

        # Idempotent column additions for tables that already exist.
        await conn.execute("ALTER TABLE jobs ADD COLUMN IF NOT EXISTS last_heartbeat_at TIMESTAMPTZ")
        await conn.execute("ALTER TABLE jobs ADD COLUMN IF NOT EXISTS logs TEXT")

        # Re-apply table grants after table creation to cover first-time bootstrap.
        await conn.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA {quoted_schema} TO PUBLIC")

    logger.info("Database initialized: %s", dsn.split("@")[-1] if "@" in dsn else dsn)
    return _pool


async def close_db() -> None:
    """Close the connection pool."""
    global _pool

    if _pool is not None:
        await _pool.close()
        _pool = None
        logger.info("Database connection pool closed")


async def get_connection() -> AsyncIterator[asyncpg.Connection]:
    """Yield a database connection (FastAPI dependency).

    Usage in routers::

        @router.get("/jobs")
        async def list_jobs(conn: Connection = Depends(get_connection)):
            ...
    """
    if _pool is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")

    async with _pool.acquire() as conn:
        yield conn


def get_pool() -> asyncpg.Pool:
    """Get the connection pool for use outside of FastAPI dependency injection.

    Returns:
        The asyncpg pool.

    Raises:
        RuntimeError: If database has not been initialized.
    """
    if _pool is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return _pool
