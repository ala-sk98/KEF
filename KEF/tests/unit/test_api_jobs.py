"""Tests for job CRUD endpoints."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from src.api.app import create_app
from src.api.dependencies import get_job_manager, get_storage
from src.job_platform.models import JobState, JobStatus, JobType
from src.utils.config import settings
from tests.unit.conftest import override_db_connection


def _make_job(job_id="job-1", job_type="qa_generation", status="pending", **kwargs):
    """Create a JobState for testing."""
    return JobState(
        job_id=job_id,
        job_type=JobType(job_type),
        status=JobStatus(status),
        params=kwargs.get("params", {}),
        created_at=kwargs.get("created_at", datetime(2026, 3, 1, tzinfo=UTC)),
        pipeline_run_id=kwargs.get("pipeline_run_id"),
        pipeline_step=kwargs.get("pipeline_step"),
        result=kwargs.get("result"),
    )


@pytest.fixture
def client(storage, mock_manager, mock_conn):
    """Create a test client with dependency overrides."""
    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_manager] = lambda: mock_manager
    override_db_connection(app, mock_conn)
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# POST /api/v1/jobs
# ---------------------------------------------------------------------------


class TestCreateJob:
    """Tests for POST /api/v1/jobs."""

    def test_create_job_returns_201(self, client, mock_manager):
        """Successful job creation returns 201 with JobResponse."""
        mock_manager.create_job.return_value = _make_job(job_id="new-uuid")
        resp = client.post(
            "/api/v1/jobs",
            json={
                "job_type": "qa_generation",
                "params": {"doc_type": "air_canada", "documents_path": "/tmp/docs"},
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["job_id"] == "new-uuid"
        assert data["job_type"] == "qa_generation"
        assert data["status"] == "pending"

    def test_create_job_invalid_type_returns_422(self, client):
        """Invalid job_type returns 422."""
        resp = client.post("/api/v1/jobs", json={"job_type": "invalid_type", "params": {}})
        assert resp.status_code == 422

    # ---- qa_generation param validation ----

    def test_create_qa_job_missing_doc_type(self, client):
        """POST qa_generation with no doc_type returns 422."""
        resp = client.post(
            "/api/v1/jobs",
            json={"job_type": "qa_generation", "params": {"documents_path": "/tmp/docs"}},
        )
        assert resp.status_code == 422
        assert "doc_type" in resp.json()["message"].lower()

    def test_create_qa_job_invalid_questions_per_doc(self, client):
        """POST qa_generation with questions_per_doc out of range returns 422."""
        resp = client.post(
            "/api/v1/jobs",
            json={
                "job_type": "qa_generation",
                "params": {
                    "documents_path": "/tmp/docs",
                    "doc_type": "air_canada",
                    "questions_per_doc": 100,
                },
            },
        )
        assert resp.status_code == 422
        assert "questions_per_doc" in resp.json()["message"].lower()

    def test_create_qa_job_invalid_corpus_source(self, client):
        """POST qa_generation rejects unknown corpus_source values."""
        resp = client.post(
            "/api/v1/jobs",
            json={
                "job_type": "qa_generation",
                "params": {"doc_type": "air_canada", "corpus_source": "unknown"},
            },
        )
        assert resp.status_code == 422
        assert "corpus_source" in resp.json()["message"].lower()

    def test_create_qa_job_invalid_max_groups(self, client):
        """POST qa_generation with max_groups out of range returns 422."""
        resp = client.post(
            "/api/v1/jobs",
            json={
                "job_type": "qa_generation",
                "params": {
                    "documents_path": "/tmp/docs",
                    "doc_type": "air_canada",
                    "max_groups": 0,
                },
            },
        )
        assert resp.status_code == 422
        assert "max_groups" in resp.json()["message"].lower()

    def test_create_qa_job_valid(self, client, mock_manager):
        """POST qa_generation with valid params returns 201."""
        mock_manager.create_job.return_value = _make_job(
            job_id="qa-1",
            job_type="qa_generation",
            params={"documents_path": "/tmp/docs", "doc_type": "air_canada"},
        )
        resp = client.post(
            "/api/v1/jobs",
            json={
                "job_type": "qa_generation",
                "params": {"documents_path": "/tmp/docs", "doc_type": "air_canada"},
            },
        )
        assert resp.status_code == 201

    def test_create_qa_job_rejects_postgres_corpus_when_unconfigured(self, client, monkeypatch):
        """POST qa_generation rejects Postgres corpus jobs when no corpus DSN is configured."""
        monkeypatch.setattr(settings, "RAG_CORPUS_DATABASE_URL", SecretStr(""))
        resp = client.post(
            "/api/v1/jobs",
            json={
                "job_type": "qa_generation",
                "params": {"doc_type": "air_canada", "corpus_source": "postgres"},
            },
        )
        assert resp.status_code == 422
        assert "RAG_CORPUS_DATABASE_URL" in resp.json()["message"]

    def test_create_qa_job_valid_with_postgres_corpus(self, client, mock_manager, monkeypatch):
        """POST qa_generation with Postgres corpus does not require documents_path."""
        monkeypatch.setattr(settings, "RAG_CORPUS_DATABASE_URL", SecretStr("postgresql://corpus.example/aircanada"))
        mock_manager.create_job.return_value = _make_job(
            job_id="qa-postgres",
            job_type="qa_generation",
            params={"doc_type": "air_canada", "corpus_source": "postgres"},
        )
        resp = client.post(
            "/api/v1/jobs",
            json={
                "job_type": "qa_generation",
                "params": {"doc_type": "air_canada", "corpus_source": "postgres"},
            },
        )
        assert resp.status_code == 201

    # ---- evaluation param validation ----

    def test_create_eval_job_missing_source(self, client):
        """POST evaluation with neither qa_data_path nor doc_type returns 422."""
        resp = client.post("/api/v1/jobs", json={"job_type": "evaluation", "params": {}})
        assert resp.status_code == 422
        assert "qa_data_path" in resp.json()["message"].lower()
        assert "doc_type" in resp.json()["message"].lower()

    def test_create_eval_job_invalid_batch_size(self, client):
        """POST evaluation with batch_size=0 returns 422."""
        resp = client.post(
            "/api/v1/jobs",
            json={
                "job_type": "evaluation",
                "params": {"doc_type": "air_canada", "batch_size": 0},
            },
        )
        assert resp.status_code == 422
        assert "batch_size" in resp.json()["message"].lower()

    def test_create_eval_job_valid(self, client, mock_manager):
        """POST evaluation with valid params returns 201."""
        mock_manager.create_job.return_value = _make_job(
            job_id="ev-1", job_type="evaluation", params={"doc_type": "air_canada"}
        )
        resp = client.post(
            "/api/v1/jobs",
            json={"job_type": "evaluation", "params": {"doc_type": "air_canada"}},
        )
        assert resp.status_code == 201

    def test_create_eval_job_allows_large_recall_only_dataset(self, client, mock_manager):
        """POST evaluation accepts whole-dataset recall runs above the old smoke-test cap."""
        mock_manager.create_job.return_value = _make_job(
            job_id="ev-large",
            job_type="evaluation",
            params={
                "doc_type": "air_canada",
                "max_questions": 6959,
                "enable_semantic_evaluation": False,
                "enable_llm_judge": False,
                "enable_retrieval_metrics": True,
            },
        )
        resp = client.post(
            "/api/v1/jobs",
            json={
                "job_type": "evaluation",
                "params": {
                    "doc_type": "air_canada",
                    "max_questions": 6959,
                    "enable_semantic_evaluation": False,
                    "enable_llm_judge": False,
                    "enable_retrieval_metrics": True,
                },
            },
        )
        assert resp.status_code == 201

    def test_create_eval_job_valid_with_dataset(self, client, mock_manager):
        """POST evaluation accepts normalized evaluation dataset params."""
        mock_manager.create_job.return_value = _make_job(
            job_id="ev-dataset",
            job_type="evaluation",
            params={"dataset_source": "manual_curated", "dataset_id": "faq_silver_set"},
        )
        resp = client.post(
            "/api/v1/jobs",
            json={
                "job_type": "evaluation",
                "params": {"dataset_source": "manual_curated", "dataset_id": "faq_silver_set"},
            },
        )
        assert resp.status_code == 201


# ---------------------------------------------------------------------------
# GET /api/v1/jobs
# ---------------------------------------------------------------------------


class TestListJobs:
    """Tests for GET /api/v1/jobs."""

    def test_list_jobs_returns_empty(self, client):
        """Empty job list returns proper structure."""
        resp = client.get("/api/v1/jobs")
        assert resp.status_code == 200
        data = resp.json()
        assert data["jobs"] == []
        assert data["total"] == 0
        assert data["limit"] == 20
        assert data["offset"] == 0

    def test_list_jobs_pagination_params(self, client):
        """Pagination params are reflected in the response."""
        resp = client.get("/api/v1/jobs?limit=5&offset=2")
        data = resp.json()
        assert data["limit"] == 5
        assert data["offset"] == 2


# ---------------------------------------------------------------------------
# GET /api/v1/jobs/{job_id}
# ---------------------------------------------------------------------------


class TestGetJob:
    """Tests for GET /api/v1/jobs/{job_id}."""

    def test_get_job_not_found_returns_404(self, client):
        """Missing job returns 404 (mock session returns None)."""
        resp = client.get("/api/v1/jobs/missing")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# DELETE /api/v1/jobs/{job_id}
# ---------------------------------------------------------------------------


class TestCancelJob:
    """Tests for DELETE /api/v1/jobs/{job_id}."""

    def test_cancel_running_job_returns_200(self, client, mock_manager):
        """Cancelling a running job returns 200 with cancelled status."""
        mock_manager.cancel_job = AsyncMock(return_value=_make_job("j1", status="cancelled"))
        resp = client.delete("/api/v1/jobs/j1")
        assert resp.status_code == 200
        assert resp.json()["status"] == "cancelled"

    def test_cancel_completed_job_returns_409(self, client, mock_manager):
        """Cancelling a completed job returns 409."""
        from src.job_platform.models import StateConflictError

        mock_manager.cancel_job = AsyncMock(
            side_effect=StateConflictError("Job is already completed, cannot cancel")
        )
        resp = client.delete("/api/v1/jobs/j1")
        assert resp.status_code == 409


class TestCancelJobIsAsync:
    """``LocalJobManager.cancel_job`` runs blocking psycopg2 calls:
    ``_resolve_job_id``, ``get_job``, and the cancel UPDATE itself. Inside
    an async FastAPI handler those block the event loop until the DB call
    completes, which under DB pressure means seconds of latency for every
    other request.

    The contract: ``cancel_job`` MUST be an async method that hands the
    blocking work off to a worker thread (``asyncio.to_thread`` or
    equivalent). This pins it so a future refactor can't silently regress
    to a sync method called from an async handler."""

    def test_cancel_job_is_a_coroutine_function(self):
        """The method must be ``async def`` — not a sync method that
        happens to work because FastAPI tolerates sync handlers. The
        cancel_job *callers* are async, and they must ``await`` it."""
        import asyncio

        from src.job_platform.job_manager import LocalJobManager

        assert asyncio.iscoroutinefunction(LocalJobManager.cancel_job), (
            "LocalJobManager.cancel_job must be an async method so the "
            "blocking psycopg2 work can be moved off the event loop via "
            "asyncio.to_thread. A sync method called from an async FastAPI "
            "handler will park the loop on every cancel request."
        )

    def test_cancel_job_uses_to_thread_for_blocking_work(self, monkeypatch):
        """Behavioral pin: the cancel_job coroutine must dispatch the
        blocking sync helper through ``asyncio.to_thread`` (or any
        equivalent off-loop runner). We patch ``asyncio.to_thread`` and
        assert it was invoked — that catches a regression where someone
        adds ``async def`` to the signature but leaves blocking calls
        inline on the event loop."""
        import asyncio

        from src.job_platform.job_manager import LocalJobManager

        mgr = LocalJobManager.__new__(LocalJobManager)
        seen: list[object] = []

        async def fake_to_thread(func, *args, **kwargs):
            seen.append(func)
            return _make_job("j1", status="cancelled")

        monkeypatch.setattr(asyncio, "to_thread", fake_to_thread)

        result = asyncio.run(mgr.cancel_job("j1"))

        assert seen, (
            "asyncio.to_thread was never called inside cancel_job — the "
            "blocking psycopg2 work is still running on the event loop. "
            "Wrap the sync helper in ``await asyncio.to_thread(...)``."
        )
        assert result.status == JobStatus.CANCELLED


# ---------------------------------------------------------------------------
# POST /api/v1/jobs/{job_id}/retry
# ---------------------------------------------------------------------------


class TestRetryJob:
    """Tests for POST /api/v1/jobs/{job_id}/retry."""

    def test_retry_not_found_returns_404(self, client):
        """Retrying a nonexistent job returns 404 (mock session returns None)."""
        resp = client.post("/api/v1/jobs/missing/retry")
        assert resp.status_code == 404
