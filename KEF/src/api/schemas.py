"""Pydantic request/response models for the API."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from src.job_platform.models import JobStatus, JobType, PipelinePreset

# ---------------------------------------------------------------------------
# Error
# ---------------------------------------------------------------------------


class ErrorResponse(BaseModel):
    """Standard error response body (SYSTEM_DESIGN §4.2)."""

    error: str
    message: str
    details: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------


class JobCreateRequest(BaseModel):
    """POST /jobs request body."""

    job_type: JobType
    params: dict[str, Any] = Field(default_factory=dict)


class JobResponse(BaseModel):
    """Single job in API responses."""

    job_id: str
    job_type: JobType
    status: JobStatus
    params: dict[str, Any]
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    progress: float = 0.0
    progress_message: str = ""
    result: dict[str, Any] | None = None
    error: str | None = None
    pipeline_run_id: str | None = None
    pipeline_step: int | None = None


class JobListResponse(BaseModel):
    """GET /jobs response body."""

    jobs: list[JobResponse]
    total: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# Pipelines
# ---------------------------------------------------------------------------


class PipelineCreateRequest(BaseModel):
    """POST /pipelines request body."""

    preset: PipelinePreset
    params: dict[str, Any] = Field(default_factory=dict)


class PipelineStepResponse(BaseModel):
    """A single step within a pipeline response."""

    step: int
    job_type: JobType
    job_id: str | None = None
    status: JobStatus


class PipelineRunResponse(BaseModel):
    """Single pipeline run in API responses."""

    pipeline_run_id: str
    preset: PipelinePreset
    status: JobStatus
    params: dict[str, Any]
    created_at: datetime
    completed_at: datetime | None = None
    steps: list[PipelineStepResponse]


class PipelineListResponse(BaseModel):
    """GET /pipelines response body."""

    pipelines: list[PipelineRunResponse]
    total: int
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# RAG playground
# ---------------------------------------------------------------------------


class RagQueryRequest(BaseModel):
    """POST /rag/query request body."""

    query: str = Field(min_length=1)
    top_k: int = Field(default=8, ge=1, le=50)
    retrieval_mode: Literal["chunk", "full_document", "summary"] = "chunk"
    include_answer: bool = True


class RagRetrievedChunk(BaseModel):
    """Single retrieved CHAIAgent context item."""

    rank: int
    title: str | None = None
    source_url: str | None = None
    embedding_id: str | None = None
    text: str
    total_score: float | None = None
    embedding_score: float | None = None
    keyword_score: float | None = None
    matched_expected_source: bool | None = None


class RagQueryResponse(BaseModel):
    """POST /rag/query response body."""

    query: str
    answer: str | None = None
    context: str | None = None
    retrieved_chunks: list[RagRetrievedChunk]
    raw_response: Any | None = None


# ---------------------------------------------------------------------------
# Evaluation metrics (artifacts router)
# ---------------------------------------------------------------------------


class StatsSummary(BaseModel):
    """Descriptive statistics for a single score series."""

    mean: float = 0.0
    median: float = 0.0
    std: float = 0.0
    min: float = 0.0
    max: float = 0.0
    count: int = 0
    ci_lower: float = 0.0
    ci_upper: float = 0.0


class MetricsResponse(BaseModel):
    """GET /artifacts/evaluations/{run_id}/metrics response body.

    Intentionally permissive: extra keys are allowed so storage-layer
    additions flow through without a schema bump.
    """

    model_config = {"extra": "allow"}

    summary: dict[str, Any] = Field(default_factory=dict)
    component_scores: dict[str, StatsSummary] = Field(default_factory=dict)
    retrieval_metrics: dict[str, StatsSummary] = Field(default_factory=dict)
    score_distribution: dict[str, Any] = Field(default_factory=dict)
    error_analysis: dict[str, Any] = Field(default_factory=dict)
    document_level_metrics: dict[str, Any] = Field(default_factory=dict)
    category_metrics: dict[str, Any] = Field(default_factory=dict)
    generated_at: str | None = None
