"""Tests for JobRunner local JSON state persistence."""

import pytest
from pydantic import SecretStr

from src.job_platform.job_runner import JobRunner
from src.job_platform.models import JobState, JobStatus, JobType
from src.utils.config import settings


@pytest.mark.asyncio
async def test_runner_persists_status_and_progress_without_db(storage):
    runner = JobRunner(
        "local-job-1",
        JobType.EVALUATION.value,
        {"dataset_id": "faq_silver_set"},
        storage,
        db_pool=None,
    )

    await runner._update_status(JobStatus.RUNNING)
    state = JobState.model_validate(storage.read_json("jobs/local-job-1.json"))
    assert state.status == JobStatus.RUNNING
    assert state.started_at is not None

    await runner._update_progress(0.5, "Halfway")
    state = JobState.model_validate(storage.read_json("jobs/local-job-1.json"))
    assert state.progress == 0.5
    assert state.progress_message == "Halfway"

    await runner._update_status(JobStatus.COMPLETED, result={"ok": True})
    state = JobState.model_validate(storage.read_json("jobs/local-job-1.json"))
    assert state.status == JobStatus.COMPLETED
    assert state.completed_at is not None
    assert state.result == {"ok": True}


def test_runner_reads_local_cancelled_state(storage):
    storage.write_json(
        "jobs/local-job-2.json",
        JobState(
            job_id="local-job-2",
            job_type=JobType.EVALUATION,
            status=JobStatus.CANCELLED,
        ).model_dump(mode="json"),
    )
    runner = JobRunner("local-job-2", JobType.EVALUATION.value, {}, storage, db_pool=None)

    assert runner.is_cancelled()


@pytest.mark.asyncio
async def test_qa_generation_dry_run_uses_openai_configuration(storage):
    runner = JobRunner(
        "local-job-3",
        JobType.QA_GENERATION.value,
        {"doc_type": "air_canada", "dry_run": True, "documents_path": "documents/air_canada"},
        storage,
        db_pool=None,
    )

    result = await runner._run_qa_generation()

    assert result["status"] == "dry_run"
    assert result["config"]["provider"] == "openai"
    assert result["config"]["dataset_source"] == "agent_generated"
    assert result["config"]["max_groups"] == 25
    assert result["documents_path"] == "data/documents/air_canada"


@pytest.mark.asyncio
async def test_qa_generation_requires_multi_document_input(storage, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "OPENAI_API_KEY", SecretStr("test-key"))
    monkeypatch.setattr(settings, "OPENAI_MODEL", "gpt-5.5")
    docs = tmp_path / "docs"
    docs.mkdir()
    runner = JobRunner(
        "local-job-4",
        JobType.QA_GENERATION.value,
        {"doc_type": "air_canada", "documents_path": str(docs)},
        storage,
        db_pool=None,
    )

    with pytest.raises(RuntimeError, match="at least two supported documents"):
        await runner._run_qa_generation()
