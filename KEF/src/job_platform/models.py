"""Pydantic models for job state and lifecycle management."""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class StateConflictError(ValueError):
    """Raised when an operation conflicts with the current state of a resource.

    Unlike a plain ValueError (which indicates a programming error or bad input),
    this signals that the request conflicts with the resource's current state
    (e.g., cancelling an already-completed job).
    """


class JobType(StrEnum):
    """Supported pipeline job types."""

    QA_GENERATION = "qa_generation"
    EVALUATION = "evaluation"


class JobStatus(StrEnum):
    """Job lifecycle states."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobState(BaseModel):
    """Persisted state for a single job, stored as jobs/<job_id>.json."""

    job_id: str = Field(..., description="UUID for this job")
    job_type: JobType
    status: JobStatus = JobStatus.PENDING
    params: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    started_at: datetime | None = None
    completed_at: datetime | None = None
    progress: float = Field(default=0.0, ge=0.0, le=1.0)
    progress_message: str = ""
    result: dict[str, Any] | None = None
    error: str | None = None
    logs: str | None = None
    pipeline_run_id: str | None = None
    pipeline_step: int | None = None
    last_heartbeat_at: datetime | None = None

    @property
    def is_terminal(self) -> bool:
        """Check if the job is in a terminal state."""
        return self.status in {JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED}


class PipelinePreset(StrEnum):
    """Named pipeline presets defining step sequences."""

    GENERATE_AND_EVALUATE = "generate_and_evaluate"


class PipelineStep(BaseModel):
    """A single step within a pipeline run."""

    step: int = Field(..., description="Step index (0-based)")
    job_type: JobType
    job_id: str | None = None
    status: JobStatus = JobStatus.PENDING


class PipelineRun(BaseModel):
    """Persisted state for a pipeline run, stored as pipelines/<run_id>.json."""

    pipeline_run_id: str = Field(..., description="UUID for this pipeline run")
    preset: PipelinePreset
    status: JobStatus = JobStatus.RUNNING
    params: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None
    steps: list[PipelineStep] = Field(default_factory=list)
