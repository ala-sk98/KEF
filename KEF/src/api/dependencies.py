"""FastAPI dependency injection providers."""

from collections.abc import AsyncIterator
from typing import cast

import asyncpg
from fastapi import Request

from src.api.concurrency import ConcurrencyLimiter
from src.api.events import EventBus
from src.db.database import get_connection
from src.job_platform.job_manager import LocalJobManager
from src.job_platform.storage import LocalStorageBackend, StorageBackend


def get_storage(request: Request) -> StorageBackend:
    """Provide the storage backend from app state."""
    return cast(StorageBackend, request.app.state.storage)


def get_local_storage(request: Request) -> LocalStorageBackend:
    """Provide a local-filesystem storage backend rooted at DATA_DIR."""
    from src.utils.config import settings

    return LocalStorageBackend(base_dir=settings.DATA_DIR)


def get_job_manager(request: Request) -> LocalJobManager:
    """Provide the job manager from app state."""
    return cast(LocalJobManager, request.app.state.job_manager)


def get_concurrency_limiter(request: Request) -> ConcurrencyLimiter:
    """Provide the concurrency limiter from app state."""
    return cast(ConcurrencyLimiter, request.app.state.concurrency_limiter)


def get_event_bus(request: Request) -> EventBus:
    """Provide the event bus from app state."""
    return cast(EventBus, request.app.state.event_bus)


async def get_db_connection() -> AsyncIterator[asyncpg.Connection]:
    """Provide an asyncpg database connection."""
    async for conn in get_connection():
        yield conn


async def get_optional_db_connection() -> AsyncIterator[asyncpg.Connection | None]:
    """Provide a DB connection when available, otherwise fall back to local mode."""
    try:
        async for conn in get_connection():
            yield conn
            return
    except RuntimeError:
        yield None
