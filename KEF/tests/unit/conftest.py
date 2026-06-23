"""Shared fixtures for unit tests."""

from unittest.mock import AsyncMock, MagicMock

import pytest

from src.api.dependencies import get_db_connection, get_optional_db_connection
from src.job_platform.storage import LocalStorageBackend


@pytest.fixture
def mock_conn():
    """Create a mock asyncpg connection for tests.

    This is useful for tests that exercise API endpoints
    with database-backed reads/writes.
    """
    conn = AsyncMock()
    conn.execute = AsyncMock(return_value="UPDATE 1")
    conn.fetch = AsyncMock(return_value=[])
    conn.fetchrow = AsyncMock(return_value=None)
    conn.fetchval = AsyncMock(return_value=0)
    return conn


@pytest.fixture
def storage(tmp_path):
    """Create a local storage backend for testing."""
    return LocalStorageBackend(tmp_path)


@pytest.fixture
def mock_manager():
    """Create a mock job manager."""
    return MagicMock()


def override_db_connection(app, mock_connection):
    """Override DB connection dependencies in a FastAPI app."""

    async def _mock_conn():
        yield mock_connection

    app.dependency_overrides[get_db_connection] = _mock_conn
    app.dependency_overrides[get_optional_db_connection] = _mock_conn
