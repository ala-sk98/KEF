"""Tests for platform job state models."""

from datetime import UTC, datetime, timezone

import pytest
from pydantic import ValidationError

from src.job_platform.models import JobState, JobStatus, JobType


class TestJobType:
    """Tests for JobType enum."""

    def test_all_types_exist(self):
        assert JobType.QA_GENERATION == "qa_generation"
        assert JobType.EVALUATION == "evaluation"

    def test_from_string(self):
        assert JobType("qa_generation") == JobType.QA_GENERATION

    def test_invalid_type_raises(self):
        with pytest.raises(ValueError):
            JobType("invalid")


class TestJobStatus:
    """Tests for JobStatus enum."""

    def test_all_statuses_exist(self):
        assert JobStatus.PENDING == "pending"
        assert JobStatus.RUNNING == "running"
        assert JobStatus.COMPLETED == "completed"
        assert JobStatus.FAILED == "failed"
        assert JobStatus.CANCELLED == "cancelled"


class TestJobState:
    """Tests for JobState model."""

    def test_minimal_creation(self):
        state = JobState(job_id="test-123", job_type=JobType.QA_GENERATION)
        assert state.job_id == "test-123"
        assert state.job_type == JobType.QA_GENERATION
        assert state.status == JobStatus.PENDING
        assert state.params == {}
        assert state.progress == 0.0
        assert state.result is None
        assert state.error is None

    def test_full_creation(self):
        now = datetime.now(UTC)
        state = JobState(
            job_id="test-456",
            job_type=JobType.EVALUATION,
            status=JobStatus.RUNNING,
            params={"batch_size": 5},
            created_at=now,
            started_at=now,
            progress=0.5,
            progress_message="Processing batch 3/6",
        )
        assert state.progress == 0.5
        assert state.progress_message == "Processing batch 3/6"

    def test_is_terminal_completed(self):
        state = JobState(job_id="t", job_type=JobType.QA_GENERATION, status=JobStatus.COMPLETED)
        assert state.is_terminal is True

    def test_is_terminal_failed(self):
        state = JobState(job_id="t", job_type=JobType.QA_GENERATION, status=JobStatus.FAILED)
        assert state.is_terminal is True

    def test_is_terminal_cancelled(self):
        state = JobState(job_id="t", job_type=JobType.QA_GENERATION, status=JobStatus.CANCELLED)
        assert state.is_terminal is True

    def test_is_not_terminal_pending(self):
        state = JobState(job_id="t", job_type=JobType.QA_GENERATION, status=JobStatus.PENDING)
        assert state.is_terminal is False

    def test_is_not_terminal_running(self):
        state = JobState(job_id="t", job_type=JobType.QA_GENERATION, status=JobStatus.RUNNING)
        assert state.is_terminal is False

    def test_progress_validation(self):
        with pytest.raises(ValidationError):
            JobState(job_id="t", job_type=JobType.QA_GENERATION, progress=1.5)

        with pytest.raises(ValidationError):
            JobState(job_id="t", job_type=JobType.QA_GENERATION, progress=-0.1)

    def test_serialization_roundtrip(self):
        state = JobState(
            job_id="rt-test",
            job_type=JobType.QA_GENERATION,
            status=JobStatus.RUNNING,
            params={"doc_type": "air_canada"},
            progress=0.3,
        )
        data = state.model_dump(mode="json")
        restored = JobState.model_validate(data)
        assert restored.job_id == state.job_id
        assert restored.job_type == state.job_type
        assert restored.status == state.status
        assert restored.params == state.params
        assert restored.progress == state.progress
