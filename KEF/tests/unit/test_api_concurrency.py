"""Tests for concurrency enforcement and concurrency config endpoints."""

from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.concurrency import ConcurrencyLimiter
from src.api.dependencies import get_concurrency_limiter, get_job_manager, get_storage
from src.job_platform.models import JobState, JobStatus, JobType
from src.job_platform.storage import LocalStorageBackend
from tests.unit.conftest import override_db_connection


def _make_job(job_id="job-1", job_type="qa_generation", status="running"):
    """Create a JobState for testing."""
    return JobState(job_id=job_id, job_type=JobType(job_type), status=JobStatus(status))


@pytest.fixture
def limiter():
    """Create a concurrency limiter with test defaults."""
    return ConcurrencyLimiter()


@pytest.fixture
def client(storage, mock_manager, limiter, mock_conn):
    """Create a test client with dependency overrides."""
    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_manager] = lambda: mock_manager
    app.dependency_overrides[get_concurrency_limiter] = lambda: limiter
    override_db_connection(app, mock_conn)
    with TestClient(app) as c:
        yield c


class TestConcurrencyEnforcement:
    """Tests for concurrency limits on job creation."""

    def test_create_job_within_limit_succeeds(self, client, mock_manager):
        """Job creation succeeds when under the limit."""
        mock_manager.list_jobs.return_value = []  # no running jobs
        mock_manager.create_job.return_value = _make_job(status="pending")
        resp = client.post(
            "/api/v1/jobs",
            json={
                "job_type": "qa_generation",
                "params": {"documents_path": "/data/docs", "doc_type": "air_canada"},
            },
        )
        assert resp.status_code == 201

    def test_create_job_exceeding_limit_returns_429(self, client, mock_manager):
        """Job creation returns 429 when at the limit."""
        # 1 running qa_generation job (limit is 1)
        mock_manager.list_jobs.return_value = [_make_job("running-1", "qa_generation", "running")]
        resp = client.post(
            "/api/v1/jobs",
            json={
                "job_type": "qa_generation",
                "params": {"documents_path": "/data/docs", "doc_type": "air_canada"},
            },
        )
        assert resp.status_code == 429
        data = resp.json()
        assert data["error"] == "concurrency_limit_exceeded"

    def test_different_types_have_independent_limits(self, client, mock_manager):
        """Running qa_generation doesn't block evaluation."""
        mock_manager.list_jobs.return_value = []
        mock_manager.create_job.return_value = _make_job(job_type="evaluation", status="pending")
        resp = client.post(
            "/api/v1/jobs",
            json={
                "job_type": "evaluation",
                "params": {"doc_type": "air_canada"},
            },
        )
        assert resp.status_code == 201


class TestConcurrencyConfig:
    """Tests for GET/PUT /api/v1/config/concurrency."""

    def test_get_concurrency_limits(self, client):
        """GET returns current limits."""
        resp = client.get("/api/v1/config/concurrency")
        assert resp.status_code == 200
        data = resp.json()
        assert data["qa_generation"] == 1
        assert data["evaluation"] == 1

    def test_put_concurrency_limits_updates(self, client):
        """PUT updates limits and returns new values."""
        resp = client.put("/api/v1/config/concurrency", json={"qa_generation": 3})
        assert resp.status_code == 200
        assert resp.json()["qa_generation"] == 3

        # Verify it persisted
        resp2 = client.get("/api/v1/config/concurrency")
        assert resp2.json()["qa_generation"] == 3


class TestConcurrencyLimiterLock:
    """Tests for thread-safety of the concurrency check."""

    def test_check_uses_lock(self, limiter, mock_manager):
        """check() must acquire a lock to prevent TOCTOU races."""
        mock_manager.list_jobs.return_value = []
        with patch.object(limiter, "_lock") as mock_lock:
            mock_lock.__enter__ = MagicMock(return_value=None)
            mock_lock.__exit__ = MagicMock(return_value=False)
            limiter.check("qa_generation", mock_manager)
            mock_lock.__enter__.assert_called_once()


class TestUpdateLimitsValidation:
    """Tests for input validation in update_limits."""

    def test_update_limits_rejects_zero(self, limiter):
        """update_limits should reject a limit of 0."""
        with pytest.raises(ValueError, match="must be >= 1"):
            limiter.update_limits({"qa_generation": 0})

    def test_update_limits_rejects_negative(self, limiter):
        """update_limits should reject negative limits."""
        with pytest.raises(ValueError, match="must be >= 1"):
            limiter.update_limits({"qa_generation": -1})

    def test_update_limits_accepts_valid(self, limiter):
        """update_limits should accept a positive integer."""
        result = limiter.update_limits({"qa_generation": 3})
        assert result["qa_generation"] == 3


class TestConcurrencyPersistence:
    """Tests for persisting concurrency limit overrides via StorageBackend."""

    def test_overrides_survive_restart(self, tmp_path):
        """Update limits, create a new ConcurrencyLimiter with same storage, assert limits match."""
        backend = LocalStorageBackend(tmp_path)

        # First limiter: update limits
        limiter1 = ConcurrencyLimiter(storage=backend)
        limiter1.update_limits({"qa_generation": 5, "evaluation": 10})

        # Second limiter: should load persisted overrides
        limiter2 = ConcurrencyLimiter(storage=backend)
        limits = limiter2.get_limits()
        assert limits["qa_generation"] == 5
        assert limits["evaluation"] == 10

    def test_no_storage_works_as_before(self):
        """Limiter without storage updates limits in-memory but does not persist."""
        limiter = ConcurrencyLimiter()
        original_limits = limiter.get_limits()

        limiter.update_limits({"qa_generation": 7})
        assert limiter.get_limits()["qa_generation"] == 7

        # A new limiter without storage should have default limits
        limiter2 = ConcurrencyLimiter()
        assert limiter2.get_limits()["qa_generation"] == original_limits["qa_generation"]
