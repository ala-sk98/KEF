"""Tests for database repository layer (JobRepository, PipelineRepository)."""

import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.db.repository import (
    JobRepository,
    PipelineRepository,
    _row_to_job_state,
    _row_to_pipeline_run,
)
from src.job_platform.models import (
    JobState,
    JobStatus,
    JobType,
    PipelinePreset,
    PipelineRun,
    PipelineStep,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_NOW = datetime(2026, 3, 15, 12, 0, 0, tzinfo=UTC)


def _make_job_state(**overrides) -> JobState:
    defaults = {
        "job_id": "job-abc-123",
        "job_type": JobType.QA_GENERATION,
        "status": JobStatus.PENDING,
        "params": {"doc_type": "air_canada"},
        "created_at": _NOW,
    }
    defaults.update(overrides)
    return JobState(**defaults)


def _make_row(**overrides) -> dict:
    """Create a dict that behaves like an asyncpg Record for tests."""
    defaults = {
        "id": 1,
        "job_id": "job-abc-123",
        "job_type": "qa_generation",
        "status": "pending",
        "params": {"doc_type": "air_canada"},
        "created_at": _NOW,
        "started_at": None,
        "completed_at": None,
        "progress": 0.0,
        "progress_message": "",
        "result": None,
        "error": None,
        "pipeline_run_id": None,
        "pipeline_step": None,
    }
    defaults.update(overrides)
    return defaults


def _make_pipeline_run(**overrides) -> PipelineRun:
    defaults = {
        "pipeline_run_id": "pipe-abc-123",
        "preset": PipelinePreset.GENERATE_AND_EVALUATE,
        "status": JobStatus.RUNNING,
        "params": {"doc_type": "air_canada"},
        "created_at": _NOW,
        "completed_at": None,
        "steps": [
            PipelineStep(step=0, job_type=JobType.QA_GENERATION, status=JobStatus.PENDING),
            PipelineStep(step=1, job_type=JobType.EVALUATION, status=JobStatus.PENDING),
        ],
    }
    defaults.update(overrides)
    return PipelineRun(**defaults)


def _make_pipeline_row(**overrides) -> dict:
    defaults = {
        "id": 1,
        "pipeline_run_id": "pipe-abc-123",
        "preset": "generate_and_evaluate",
        "status": "running",
        "params": {"doc_type": "air_canada"},
        "created_at": _NOW,
        "completed_at": None,
    }
    defaults.update(overrides)
    return defaults


def _make_step_rows(pipeline_run_id="pipe-abc-123"):
    return [
        {
            "id": 1,
            "pipeline_run_id": pipeline_run_id,
            "step": 0,
            "job_type": "qa_generation",
            "job_id": None,
            "status": "pending",
        },
        {
            "id": 2,
            "pipeline_run_id": pipeline_run_id,
            "step": 1,
            "job_type": "evaluation",
            "job_id": None,
            "status": "pending",
        },
    ]


@pytest.fixture
def mock_conn():
    """Create a mock asyncpg connection."""
    conn = AsyncMock()
    conn.execute = AsyncMock(return_value="UPDATE 1")
    conn.fetch = AsyncMock(return_value=[])
    conn.fetchrow = AsyncMock(return_value=None)
    conn.fetchval = AsyncMock(return_value=0)
    # transaction() returns an async context manager (no-op in tests)
    conn.transaction = MagicMock(return_value=AsyncMock())
    return conn


# ---------------------------------------------------------------------------
# Conversion helper tests
# ---------------------------------------------------------------------------


class TestRowToJobState:
    """Test _row_to_job_state conversion."""

    def test_basic_conversion(self):
        row = _make_row()
        state = _row_to_job_state(row)

        assert state.job_id == "job-abc-123"
        assert state.job_type == JobType.QA_GENERATION
        assert state.status == JobStatus.PENDING
        assert state.params == {"doc_type": "air_canada"}

    def test_none_defaults(self):
        """params=None and progress_message=None get sensible defaults."""
        row = _make_row(params=None, progress_message=None)
        state = _row_to_job_state(row)

        assert state.params == {}
        assert state.progress_message == ""

    def test_all_job_types(self):
        for jt in JobType:
            row = _make_row(job_type=jt.value)
            state = _row_to_job_state(row)
            assert state.job_type == jt

    def test_all_statuses(self):
        for js in JobStatus:
            row = _make_row(status=js.value)
            state = _row_to_job_state(row)
            assert state.status == js


class TestRowToPipelineRun:
    """Test _row_to_pipeline_run conversion."""

    def test_basic_conversion(self):
        row = _make_pipeline_row()
        step_rows = _make_step_rows()
        run = _row_to_pipeline_run(row, step_rows)

        assert run.pipeline_run_id == "pipe-abc-123"
        assert run.preset == PipelinePreset.GENERATE_AND_EVALUATE
        assert run.status == JobStatus.RUNNING
        assert len(run.steps) == 2
        assert run.steps[0].job_type == JobType.QA_GENERATION
        assert run.steps[1].job_type == JobType.EVALUATION

    def test_none_params_default(self):
        row = _make_pipeline_row(params=None)
        run = _row_to_pipeline_run(row, [])
        assert run.params == {}


# ---------------------------------------------------------------------------
# JobRepository tests
# ---------------------------------------------------------------------------


class TestJobRepositoryCreate:
    """Test JobRepository.create()."""

    @pytest.mark.asyncio
    async def test_create_executes_insert(self, mock_conn):
        repo = JobRepository(mock_conn)
        state = _make_job_state()

        result = await repo.create(state)

        mock_conn.execute.assert_awaited_once()
        assert result.job_id == state.job_id


class TestJobRepositoryGet:
    """Test JobRepository.get()."""

    @pytest.mark.asyncio
    async def test_get_found(self, mock_conn):
        mock_conn.fetchrow = AsyncMock(return_value=_make_row())

        repo = JobRepository(mock_conn)
        result = await repo.get("job-abc-123")

        assert result is not None
        assert result.job_id == "job-abc-123"
        assert result.job_type == JobType.QA_GENERATION

    @pytest.mark.asyncio
    async def test_get_not_found(self, mock_conn):
        mock_conn.fetchrow = AsyncMock(return_value=None)

        repo = JobRepository(mock_conn)
        result = await repo.get("nonexistent")

        assert result is None


class TestJobRepositoryGetByPrefix:
    """Test JobRepository.get_by_prefix()."""

    @pytest.mark.asyncio
    async def test_single_match(self, mock_conn):
        mock_conn.fetch = AsyncMock(return_value=[_make_row()])

        repo = JobRepository(mock_conn)
        result = await repo.get_by_prefix("job-abc")

        assert result is not None
        assert result.job_id == "job-abc-123"

    @pytest.mark.asyncio
    async def test_ambiguous_returns_none(self, mock_conn):
        mock_conn.fetch = AsyncMock(return_value=[_make_row(job_id="job-abc-111"), _make_row(job_id="job-abc-222")])

        repo = JobRepository(mock_conn)
        result = await repo.get_by_prefix("job-abc")

        assert result is None

    @pytest.mark.asyncio
    async def test_no_match_returns_none(self, mock_conn):
        mock_conn.fetch = AsyncMock(return_value=[])

        repo = JobRepository(mock_conn)
        result = await repo.get_by_prefix("zzz")

        assert result is None


class TestJobRepositoryList:
    """Test JobRepository.list()."""

    @pytest.mark.asyncio
    async def test_list_empty(self, mock_conn):
        mock_conn.fetchval = AsyncMock(return_value=0)
        mock_conn.fetch = AsyncMock(return_value=[])

        repo = JobRepository(mock_conn)
        jobs, total = await repo.list()

        assert jobs == []
        assert total == 0

    @pytest.mark.asyncio
    async def test_list_with_results(self, mock_conn):
        r1 = _make_row(job_id="job-1")
        r2 = _make_row(job_id="job-2")
        mock_conn.fetchval = AsyncMock(return_value=2)
        mock_conn.fetch = AsyncMock(return_value=[r1, r2])

        repo = JobRepository(mock_conn)
        jobs, total = await repo.list()

        assert total == 2
        assert len(jobs) == 2
        assert jobs[0].job_id == "job-1"
        assert jobs[1].job_id == "job-2"

    @pytest.mark.asyncio
    async def test_list_with_filters(self, mock_conn):
        r1 = _make_row(job_id="job-1", status="running", job_type="qa_generation")
        mock_conn.fetchval = AsyncMock(return_value=1)
        mock_conn.fetch = AsyncMock(return_value=[r1])

        repo = JobRepository(mock_conn)
        jobs, total = await repo.list(status="running", job_type="qa_generation")

        assert total == 1
        assert len(jobs) == 1

    @pytest.mark.asyncio
    async def test_list_with_pagination(self, mock_conn):
        r1 = _make_row(job_id="job-3")
        mock_conn.fetchval = AsyncMock(return_value=5)
        mock_conn.fetch = AsyncMock(return_value=[r1])

        repo = JobRepository(mock_conn)
        jobs, total = await repo.list(limit=1, offset=2)

        assert total == 5
        assert len(jobs) == 1

    @pytest.mark.asyncio
    async def test_list_with_pipeline_run_id(self, mock_conn):
        r1 = _make_row(job_id="job-1", pipeline_run_id="pipe-1")
        mock_conn.fetchval = AsyncMock(return_value=1)
        mock_conn.fetch = AsyncMock(return_value=[r1])

        repo = JobRepository(mock_conn)
        jobs, total = await repo.list(pipeline_run_id="pipe-1")

        assert total == 1
        assert jobs[0].job_id == "job-1"


class TestJobRepositoryUpdate:
    """Test JobRepository.update()."""

    @pytest.mark.asyncio
    async def test_update_executes(self, mock_conn):
        repo = JobRepository(mock_conn)
        state = _make_job_state(status=JobStatus.RUNNING, progress=0.5)

        result = await repo.update(state)

        mock_conn.execute.assert_awaited_once()
        assert result.status == JobStatus.RUNNING


class TestJobRepositoryUpdateStatus:
    """Test JobRepository.update_status()."""

    @pytest.mark.asyncio
    async def test_update_status_minimal(self, mock_conn):
        repo = JobRepository(mock_conn)

        await repo.update_status("job-1", JobStatus.RUNNING)

        mock_conn.execute.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_update_status_with_all_fields(self, mock_conn):
        repo = JobRepository(mock_conn)

        await repo.update_status(
            "job-1",
            JobStatus.COMPLETED,
            completed_at=_NOW,
            error=None,
            progress=1.0,
            progress_message="Done",
            result={"count": 10},
        )

        mock_conn.execute.assert_awaited_once()


class TestJobRepositoryExists:
    """Test JobRepository.exists()."""

    @pytest.mark.asyncio
    async def test_exists_true(self, mock_conn):
        mock_conn.fetchval = AsyncMock(return_value=1)

        repo = JobRepository(mock_conn)
        assert await repo.exists("job-abc-123") is True

    @pytest.mark.asyncio
    async def test_exists_false(self, mock_conn):
        mock_conn.fetchval = AsyncMock(return_value=None)

        repo = JobRepository(mock_conn)
        assert await repo.exists("nonexistent") is False


# ---------------------------------------------------------------------------
# PipelineRepository tests
# ---------------------------------------------------------------------------


class TestPipelineRepositoryCreate:
    """Test PipelineRepository.create()."""

    @pytest.mark.asyncio
    async def test_create_executes_inserts(self, mock_conn):
        repo = PipelineRepository(mock_conn)
        run = _make_pipeline_run()

        result = await repo.create(run)

        # 1 insert for pipeline_runs + 2 inserts for steps
        assert mock_conn.execute.await_count == 3
        assert result.pipeline_run_id == run.pipeline_run_id


class TestPipelineRepositoryGet:
    """Test PipelineRepository.get()."""

    @pytest.mark.asyncio
    async def test_get_found(self, mock_conn):
        mock_conn.fetchrow = AsyncMock(return_value=_make_pipeline_row())
        mock_conn.fetch = AsyncMock(return_value=_make_step_rows())

        repo = PipelineRepository(mock_conn)
        result = await repo.get("pipe-abc-123")

        assert result is not None
        assert result.pipeline_run_id == "pipe-abc-123"
        assert result.preset == PipelinePreset.GENERATE_AND_EVALUATE
        assert len(result.steps) == 2

    @pytest.mark.asyncio
    async def test_get_not_found(self, mock_conn):
        mock_conn.fetchrow = AsyncMock(return_value=None)

        repo = PipelineRepository(mock_conn)
        result = await repo.get("nonexistent")

        assert result is None


class TestPipelineRepositoryList:
    """Test PipelineRepository.list()."""

    @pytest.mark.asyncio
    async def test_list_empty(self, mock_conn):
        mock_conn.fetchval = AsyncMock(return_value=0)
        mock_conn.fetch = AsyncMock(return_value=[])

        repo = PipelineRepository(mock_conn)
        runs, total = await repo.list()

        assert runs == []
        assert total == 0

    @pytest.mark.asyncio
    async def test_list_with_results(self, mock_conn):
        r1 = _make_pipeline_row(pipeline_run_id="pipe-1")
        r2 = _make_pipeline_row(pipeline_run_id="pipe-2")
        mock_conn.fetchval = AsyncMock(return_value=2)
        # First call returns pipeline rows, subsequent calls return step rows
        mock_conn.fetch = AsyncMock(
            side_effect=[
                [r1, r2],
                _make_step_rows("pipe-1"),
                _make_step_rows("pipe-2"),
            ]
        )

        repo = PipelineRepository(mock_conn)
        runs, total = await repo.list()

        assert total == 2
        assert len(runs) == 2
        assert runs[0].pipeline_run_id == "pipe-1"

    @pytest.mark.asyncio
    async def test_list_with_status_string(self, mock_conn):
        r1 = _make_pipeline_row(status="running")
        mock_conn.fetchval = AsyncMock(return_value=1)
        mock_conn.fetch = AsyncMock(side_effect=[[r1], _make_step_rows()])

        repo = PipelineRepository(mock_conn)
        runs, total = await repo.list(status="running")

        assert total == 1

    @pytest.mark.asyncio
    async def test_list_with_status_enum(self, mock_conn):
        r1 = _make_pipeline_row(status="completed")
        mock_conn.fetchval = AsyncMock(return_value=1)
        mock_conn.fetch = AsyncMock(side_effect=[[r1], _make_step_rows()])

        repo = PipelineRepository(mock_conn)
        runs, total = await repo.list(status=JobStatus.COMPLETED)

        assert total == 1

    @pytest.mark.asyncio
    async def test_list_with_pagination(self, mock_conn):
        r1 = _make_pipeline_row(pipeline_run_id="pipe-3")
        mock_conn.fetchval = AsyncMock(return_value=10)
        mock_conn.fetch = AsyncMock(side_effect=[[r1], _make_step_rows("pipe-3")])

        repo = PipelineRepository(mock_conn)
        runs, total = await repo.list(limit=1, offset=5)

        assert total == 10
        assert len(runs) == 1


class TestPipelineRepositoryUpdate:
    """Test PipelineRepository.update()."""

    @pytest.mark.asyncio
    async def test_update_executes(self, mock_conn):
        repo = PipelineRepository(mock_conn)
        run = _make_pipeline_run(status=JobStatus.COMPLETED, completed_at=_NOW)

        result = await repo.update(run)

        # 1 update for run + 2 updates for steps
        assert mock_conn.execute.await_count == 3
        assert result.status == JobStatus.COMPLETED


class TestPipelineRepositoryUpdateStep:
    """Test PipelineRepository.update_step()."""

    @pytest.mark.asyncio
    async def test_update_step_with_values(self, mock_conn):
        repo = PipelineRepository(mock_conn)

        await repo.update_step("pipe-1", step=0, job_id="job-new", status="running")

        mock_conn.execute.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_update_step_no_values_skips(self, mock_conn):
        repo = PipelineRepository(mock_conn)

        await repo.update_step("pipe-1", step=0)

        mock_conn.execute.assert_not_awaited()


class TestPipelineRepositoryDelete:
    """Test PipelineRepository.delete()."""

    @pytest.mark.asyncio
    async def test_delete_found(self, mock_conn):
        mock_conn.execute = AsyncMock(return_value="DELETE 1")

        repo = PipelineRepository(mock_conn)
        result = await repo.delete("pipe-abc-123")

        assert result is True

    @pytest.mark.asyncio
    async def test_delete_not_found(self, mock_conn):
        mock_conn.execute = AsyncMock(return_value="DELETE 0")

        repo = PipelineRepository(mock_conn)
        result = await repo.delete("nonexistent")

        assert result is False
