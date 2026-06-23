"""Tests for health check endpoints."""

from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.dependencies import get_db_connection, get_job_manager, get_storage


@pytest.fixture
def client(storage):
    """Create a test client with dependency overrides."""

    async def _mock_db():
        conn = AsyncMock()
        yield conn

    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_manager] = lambda: MagicMock()
    app.dependency_overrides[get_db_connection] = _mock_db
    with TestClient(app) as c:
        yield c


class TestHealth:
    """Tests for GET /api/v1/health."""

    def test_health_returns_200_with_status_ok(self, client):
        """Liveness probe returns 200 with status ok."""
        resp = client.get("/api/v1/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

    def test_health_includes_uptime_seconds(self, client):
        """Liveness probe includes non-negative uptime."""
        resp = client.get("/api/v1/health")
        data = resp.json()
        assert "uptime_seconds" in data
        assert data["uptime_seconds"] >= 0


class TestReadiness:
    """Tests for GET /api/v1/health/ready."""

    def test_readiness_returns_503_when_storage_fails(self, tmp_path):
        """Readiness probe returns 503 when storage raises."""
        broken_storage = MagicMock()
        broken_storage.list_files.side_effect = OSError("disk error")

        async def _mock_db():
            conn = AsyncMock()
            yield conn

        app = create_app()
        app.dependency_overrides[get_storage] = lambda: broken_storage
        app.dependency_overrides[get_job_manager] = lambda: MagicMock()
        app.dependency_overrides[get_db_connection] = _mock_db

        with TestClient(app) as c:
            resp = c.get("/api/v1/health/ready")
        assert resp.status_code == 503
        assert resp.json()["status"] == "not_ready"
