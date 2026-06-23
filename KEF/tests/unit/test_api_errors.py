"""Tests for API error handling and standard error response format."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.dependencies import get_db_connection, get_job_manager, get_optional_db_connection, get_storage
from src.job_platform.models import StateConflictError


@pytest.fixture
def client(storage):
    """Create a test client with dependency overrides."""
    mock_manager = MagicMock()
    mock_manager.get_job.side_effect = FileNotFoundError("No job found matching prefix: nonexistent-id")

    async def _mock_db():
        conn = AsyncMock()
        yield conn

    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_manager] = lambda: mock_manager
    app.dependency_overrides[get_db_connection] = _mock_db
    app.dependency_overrides[get_optional_db_connection] = _mock_db
    with TestClient(app) as c:
        yield c


class TestErrorFormat:
    """Tests for standard error response format."""

    def test_422_returns_standard_error_format(self, client):
        """Invalid request body returns standard error JSON."""
        resp = client.post("/api/v1/jobs", json={"invalid": "body"})
        assert resp.status_code == 422
        data = resp.json()
        assert "error" in data
        assert "message" in data

    def test_unhandled_exception_returns_500_format(self, storage):
        """Unhandled exception returns standard error JSON."""
        broken_conn = AsyncMock()
        broken_conn.fetch = AsyncMock(side_effect=RuntimeError("unexpected"))
        broken_conn.fetchrow = AsyncMock(side_effect=RuntimeError("unexpected"))
        broken_conn.fetchval = AsyncMock(side_effect=RuntimeError("unexpected"))
        broken_conn.execute = AsyncMock(side_effect=RuntimeError("unexpected"))

        app = create_app()
        app.dependency_overrides[get_storage] = lambda: storage

        async def _broken_db_connection():
            yield broken_conn

        app.dependency_overrides[get_db_connection] = _broken_db_connection
        app.dependency_overrides[get_optional_db_connection] = _broken_db_connection

        with TestClient(app, raise_server_exceptions=False) as c:
            resp = c.get("/api/v1/jobs")
        assert resp.status_code == 500
        data = resp.json()
        assert data["error"] == "internal_error"


class TestStateConflictNarrowing:
    """Tests that plain ValueError is not caught as 409, only StateConflictError."""

    def test_generic_valueerror_not_caught_as_409(self, storage):
        """A plain ValueError from a route handler should return 500, not 409."""
        broken_conn = AsyncMock()
        broken_conn.fetch = AsyncMock(side_effect=ValueError("int() base must be >= 2"))
        broken_conn.fetchrow = AsyncMock(side_effect=ValueError("int() base must be >= 2"))
        broken_conn.fetchval = AsyncMock(side_effect=ValueError("int() base must be >= 2"))
        broken_conn.execute = AsyncMock(side_effect=ValueError("int() base must be >= 2"))

        app = create_app()
        app.dependency_overrides[get_storage] = lambda: storage

        async def _broken_db_connection():
            yield broken_conn

        app.dependency_overrides[get_db_connection] = _broken_db_connection
        app.dependency_overrides[get_optional_db_connection] = _broken_db_connection

        with TestClient(app, raise_server_exceptions=False) as c:
            resp = c.get("/api/v1/jobs")
        assert resp.status_code == 500, f"Plain ValueError should return 500, got {resp.status_code}"
        data = resp.json()
        assert data["error"] == "internal_error"

    def test_state_conflict_is_valueerror_subclass(self):
        """StateConflictError should be a subclass of ValueError for backward compat."""
        assert issubclass(StateConflictError, ValueError)
