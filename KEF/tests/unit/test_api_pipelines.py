"""Tests for the remaining generate-and-evaluate pipeline endpoint."""

from datetime import UTC, datetime
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.dependencies import get_job_manager, get_storage
from src.job_platform.models import JobState, JobStatus, JobType, PipelineRun
from tests.unit.conftest import override_db_connection


def _make_job(job_id="job-1", job_type="qa_generation", status="pending", **kwargs):
    return JobState(
        job_id=job_id,
        job_type=JobType(job_type),
        status=JobStatus(status),
        params=kwargs.get("params", {}),
        created_at=kwargs.get("created_at", datetime(2026, 3, 1, tzinfo=UTC)),
        result=kwargs.get("result"),
    )


class InMemoryRepos:
    def __init__(self):
        self.pipelines: dict[str, PipelineRun] = {}
        self.jobs: dict[str, JobState] = {}


class FakePipelineRepo:
    def __init__(self, store: InMemoryRepos, conn=None):
        self._store = store

    async def create(self, run):
        self._store.pipelines[run.pipeline_run_id] = run
        return run

    async def list(self, **_kwargs):
        runs = list(self._store.pipelines.values())
        return runs, len(runs)

    async def get(self, run_id):
        return self._store.pipelines.get(run_id)

    async def update(self, run):
        self._store.pipelines[run.pipeline_run_id] = run
        return run


class FakeJobRepo:
    def __init__(self, store: InMemoryRepos, conn=None):
        self._store = store

    async def create(self, state):
        self._store.jobs[state.job_id] = state
        return state


@pytest.fixture
def mock_manager():
    mgr = MagicMock()
    mgr.create_job.return_value = _make_job("new-job-id", status="pending")
    return mgr


@pytest.fixture
def repos():
    return InMemoryRepos()


@pytest.fixture
def client(storage, mock_manager, mock_conn, repos):
    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_manager] = lambda: mock_manager
    override_db_connection(app, mock_conn)
    with patch("src.api.routers.pipelines.PipelineRepository", lambda conn: FakePipelineRepo(repos)):
        with patch("src.api.routers.pipelines.JobRepository", lambda conn: FakeJobRepo(repos)):
            with TestClient(app) as c:
                yield c


def test_create_generate_and_evaluate_pipeline(client, mock_manager):
    resp = client.post(
        "/api/v1/pipelines",
        json={"preset": "generate_and_evaluate", "params": {"doc_type": "air_canada"}},
    )

    assert resp.status_code == 201
    data = resp.json()
    assert data["preset"] == "generate_and_evaluate"
    assert data["status"] == "running"
    assert [s["job_type"] for s in data["steps"]] == ["qa_generation", "evaluation"]
    assert data["steps"][0]["job_id"] == "new-job-id"
    mock_manager.create_job.assert_called_once_with(JobType.QA_GENERATION, {"doc_type": "air_canada"})


def test_create_pipeline_requires_doc_type(client):
    resp = client.post("/api/v1/pipelines", json={"preset": "generate_and_evaluate", "params": {}})

    assert resp.status_code == 422
    assert "doc_type" in resp.json()["message"]
