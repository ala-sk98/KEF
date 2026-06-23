"""Tests for SSE streaming endpoints."""

from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.dependencies import get_event_bus, get_job_manager, get_storage
from src.api.events import EventBus
from src.job_platform.models import JobState, JobStatus, JobType


def _make_job(job_id="job-1", job_type="qa_generation", status="pending", **kwargs):
    """Create a JobState for testing."""
    return JobState(
        job_id=job_id,
        job_type=JobType(job_type),
        status=JobStatus(status),
        params=kwargs.get("params", {}),
        created_at=kwargs.get("created_at", datetime(2026, 3, 1, tzinfo=UTC)),
    )


@pytest.fixture
def event_bus():
    """Create an event bus instance."""
    return EventBus()


@pytest.fixture
def client(storage, mock_manager, event_bus):
    """Create a test client with dependency overrides."""
    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_manager] = lambda: mock_manager
    app.dependency_overrides[get_event_bus] = lambda: event_bus
    with TestClient(app) as c:
        yield c


class TestJobLogs:
    """Tests for GET /api/v1/jobs/{job_id}/logs."""

    def test_job_logs_returns_sse_content_type(self, client, mock_manager):
        """Logs endpoint returns text/event-stream content type."""
        mock_manager.get_job.return_value = _make_job("j1", status="completed")
        mock_manager.get_job_logs.return_value = "Line 1\nLine 2\n"
        resp = client.get("/api/v1/jobs/j1/logs")
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers["content-type"]

    def test_job_logs_completed_job_streams_lines(self, client, mock_manager):
        """Completed job log content is streamed as SSE events."""
        job = _make_job("j1", status="completed")
        job.logs = "Line 1\nLine 2\n"
        mock_manager.get_job.return_value = job
        resp = client.get("/api/v1/jobs/j1/logs")
        body = resp.text
        assert "Line 1" in body
        assert "Line 2" in body

    def test_job_logs_not_found_returns_404(self, client, mock_manager):
        """Logs for nonexistent job returns 404."""
        mock_manager.get_job.side_effect = FileNotFoundError("No job found")
        resp = client.get("/api/v1/jobs/missing/logs")
        assert resp.status_code == 404


class TestGlobalEvents:
    """Tests for GET /api/v1/jobs/events."""

    def test_job_events_route_registered(self, client):
        """Events endpoint route is registered on the app."""
        routes = {r.path for r in client.app.routes if hasattr(r, "path")}
        assert "/api/v1/jobs/events" in routes


class TestEventBus:
    """Tests for the EventBus pub/sub mechanism."""

    @pytest.mark.asyncio
    async def test_publish_delivers_to_subscriber(self):
        """Published events are received by subscribers."""
        bus = EventBus()
        received = []

        async def _consume():
            """Consume one event from the bus."""
            async for event_type, data in bus.subscribe():
                received.append((event_type, data))
                break

        import asyncio

        task = asyncio.create_task(_consume())
        await asyncio.sleep(0.01)  # let subscriber register
        await bus.publish("job_update", {"job_id": "j1", "status": "completed"})
        await asyncio.wait_for(task, timeout=2.0)

        assert len(received) == 1
        assert received[0] == ("job_update", {"job_id": "j1", "status": "completed"})
