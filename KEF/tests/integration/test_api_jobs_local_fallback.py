"""Integration-style tests for job APIs when the DB pool is unavailable."""

from collections.abc import AsyncIterator

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from src.api.app import create_app
from src.api.concurrency import ConcurrencyLimiter
from src.api.dependencies import (
    get_concurrency_limiter,
    get_job_manager,
    get_optional_db_connection,
    get_storage,
)
from src.job_platform.job_manager import LocalJobManager
from src.job_platform.models import JobState
from src.job_platform.storage import LocalStorageBackend
from src.utils.config import settings


async def _no_db_connection() -> AsyncIterator[None]:
    """Force the API onto its local JSON-backed job path."""
    yield None


@pytest.fixture
def local_jobs_client(tmp_path, monkeypatch):
    """Create an API client backed by temporary local job storage."""
    storage = LocalStorageBackend(tmp_path)
    manager = LocalJobManager(storage)

    def _persist_without_running(self: LocalJobManager, state: JobState) -> None:
        self._write_local_job(state)

    monkeypatch.setattr(LocalJobManager, "start_local_job", _persist_without_running)

    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_manager] = lambda: manager
    app.dependency_overrides[get_concurrency_limiter] = lambda: ConcurrencyLimiter(storage)
    app.dependency_overrides[get_optional_db_connection] = _no_db_connection

    client = TestClient(app)
    yield client
    client.close()


def _create_evaluation_job(client: TestClient, dataset_source: str = "manual_curated") -> dict:
    response = client.post(
        "/api/v1/jobs",
        json={
            "job_type": "evaluation",
            "params": {
                "dataset_source": dataset_source,
                "dataset_id": "faq_silver_set",
                "doc_type": "air_canada",
                "max_questions": 1,
                "enable_semantic_evaluation": False,
            },
        },
    )
    assert response.status_code == 201
    return response.json()


def test_local_jobs_create_list_and_get_without_db(local_jobs_client):
    created = _create_evaluation_job(local_jobs_client)

    jobs_response = local_jobs_client.get("/api/v1/jobs")
    assert jobs_response.status_code == 200
    jobs = jobs_response.json()
    assert jobs["total"] == 1
    assert jobs["jobs"][0]["job_id"] == created["job_id"]
    assert jobs["jobs"][0]["params"]["dataset_source"] == "manual_curated"

    detail_response = local_jobs_client.get(f"/api/v1/jobs/{created['job_id'][:8]}")
    assert detail_response.status_code == 200
    assert detail_response.json()["job_id"] == created["job_id"]


def test_local_evaluation_job_accepts_mixed_dataset_source(local_jobs_client):
    created = _create_evaluation_job(local_jobs_client, dataset_source="mixed")

    detail_response = local_jobs_client.get(f"/api/v1/jobs/{created['job_id'][:8]}")

    assert detail_response.status_code == 200
    assert detail_response.json()["params"]["dataset_source"] == "mixed"


def test_local_jobs_cancel_without_db(local_jobs_client):
    created = _create_evaluation_job(local_jobs_client)

    cancel_response = local_jobs_client.delete(f"/api/v1/jobs/{created['job_id'][:8]}")
    assert cancel_response.status_code == 200
    assert cancel_response.json()["status"] == "cancelled"

    detail_response = local_jobs_client.get(f"/api/v1/jobs/{created['job_id'][:8]}")
    assert detail_response.status_code == 200
    assert detail_response.json()["status"] == "cancelled"


def test_postgres_corpus_readiness_blocks_unconfigured_generation(local_jobs_client, monkeypatch):
    monkeypatch.setattr(settings, "RAG_CORPUS_DATABASE_URL", SecretStr(""))
    config_response = local_jobs_client.get("/api/v1/config")
    assert config_response.status_code == 200
    assert config_response.json()["corpus"]["RAG_CORPUS_DATABASE_URL_CONFIGURED"] is False

    create_response = local_jobs_client.post(
        "/api/v1/jobs",
        json={
            "job_type": "qa_generation",
            "params": {"doc_type": "air_canada", "corpus_source": "postgres"},
        },
    )

    assert create_response.status_code == 422
    assert "RAG_CORPUS_DATABASE_URL" in create_response.json()["message"]


def test_configured_postgres_corpus_generation_can_be_created(local_jobs_client, monkeypatch):
    monkeypatch.setattr(settings, "RAG_CORPUS_DATABASE_URL", SecretStr("postgresql://corpus.example/aircanada"))

    config_response = local_jobs_client.get("/api/v1/config")
    assert config_response.status_code == 200
    assert config_response.json()["corpus"]["RAG_CORPUS_DATABASE_URL_CONFIGURED"] is True

    create_response = local_jobs_client.post(
        "/api/v1/jobs",
        json={
            "job_type": "qa_generation",
            "params": {
                "doc_type": "air_canada",
                "corpus_source": "postgres",
                "max_files": 2,
            },
        },
    )

    assert create_response.status_code == 201
    assert create_response.json()["params"]["corpus_source"] == "postgres"
