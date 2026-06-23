"""Job management endpoints."""

import json
import re
from collections.abc import AsyncIterator
from typing import Any

import asyncpg
from fastapi import APIRouter, Depends, Query
from sse_starlette.sse import EventSourceResponse

from src.api.concurrency import ConcurrencyLimiter
from src.api.dependencies import (
    get_concurrency_limiter,
    get_event_bus,
    get_job_manager,
    get_optional_db_connection,
)
from src.api.events import EventBus
from src.api.exceptions import APIError
from src.api.schemas import JobCreateRequest, JobListResponse, JobResponse
from src.db.repository import JobRepository
from src.job_platform.job_manager import LocalJobManager
from src.job_platform.models import JobStatus, JobType
from src.qa_evaluation_pipeline.datasets import DATASET_SOURCES
from src.utils.config import secret_is_configured, settings

# Precompiled log line pattern — avoids recompilation on every /logs request
_LOG_LINE_PATTERN = re.compile(
    r"^\[?(\d{2}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2})\]?\s+(DEBUG|INFO|WARNING|ERROR|CRITICAL)\s+(.*)$",
    re.IGNORECASE,
)

MAX_EVALUATION_QUESTIONS = 10000


def _validation_error(message: str, field: str, **extra: Any) -> APIError:
    """Create an APIError(422) for a validation failure."""
    return APIError(
        status_code=422,
        error="validation_error",
        message=message,
        details={"field": field, **extra},
    )


def _require_param(params: dict[str, Any], field: str, job_type: str) -> Any:
    """Require a param to be present and not None/empty-string, raising 422 if missing."""
    value = params.get(field)
    if value is None or value == "":
        raise _validation_error(f"{field} is required for {job_type} jobs", field)
    return value


def _validate_doc_type(params: dict[str, Any], job_type: str) -> None:
    """Validate doc_type is present.

    Air Canada document/source names will come from the PostgreSQL-backed
    corpus, so this endpoint only enforces presence at job creation time.
    """
    doc_type = _require_param(params, "doc_type", job_type)
    if not isinstance(doc_type, str):
        raise _validation_error("doc_type must be a string", "doc_type")


def _validate_range(params: dict[str, Any], field: str, lo: int, hi: int) -> None:
    """Validate an optional integer param is within [lo, hi]."""
    value = params.get(field)
    if value is not None and not (lo <= value <= hi):
        raise _validation_error(f"{field} must be between {lo} and {hi}", field, value=value)


def _validate_corpus_source(params: dict[str, Any]) -> str:
    """Validate the optional QA generation corpus source."""
    source = params.get("corpus_source", "local_documents")
    if source not in {"local_documents", "postgres"}:
        raise _validation_error(
            "corpus_source must be one of: local_documents, postgres",
            "corpus_source",
            allowed=["local_documents", "postgres"],
        )
    return str(source)


def _validate_dataset_params(params: dict[str, Any]) -> bool:
    """Validate evaluation dataset params. Returns True when dataset params are present."""
    dataset_source = params.get("dataset_source")
    dataset_id = params.get("dataset_id")
    if dataset_source is None and dataset_id is None:
        return False
    if not isinstance(dataset_source, str) or not dataset_source.strip():
        raise _validation_error("dataset_source is required when dataset_id is set", "dataset_source")
    if dataset_source not in DATASET_SOURCES:
        raise _validation_error(
            "dataset_source must be one of: " + ", ".join(sorted(DATASET_SOURCES)),
            "dataset_source",
            allowed=sorted(DATASET_SOURCES),
        )
    if not isinstance(dataset_id, str) or not dataset_id.strip():
        raise _validation_error("dataset_id is required when dataset_source is set", "dataset_id")
    return True


def validate_job_params(job_type: JobType, params: dict[str, Any]) -> None:
    """Validate job parameters per job type. Raises APIError(422) on invalid input."""
    if job_type == JobType.QA_GENERATION:
        _validate_doc_type(params, job_type)
        corpus_source = _validate_corpus_source(params)
        if not params.get("documents_path") and corpus_source == "local_documents":
            doc_type = params["doc_type"]
            params["documents_path"] = f"data/documents/{doc_type}"
        if corpus_source == "local_documents":
            _require_param(params, "documents_path", job_type)
        if corpus_source == "postgres" and not secret_is_configured(settings.RAG_CORPUS_DATABASE_URL):
            raise _validation_error(
                "RAG_CORPUS_DATABASE_URL must be configured for Postgres corpus Q&A generation",
                "corpus_source",
            )
        _validate_range(params, "questions_per_doc", 1, 50)
        _validate_range(params, "max_files", 1, 10000)
        _validate_range(params, "max_groups", 1, 10000)

    elif job_type == JobType.EVALUATION:
        has_dataset = _validate_dataset_params(params)
        if "qa_data_path" not in params and "doc_type" not in params and not has_dataset:
            raise _validation_error(
                "Either 'qa_data_path', 'doc_type', or dataset_source/dataset_id is required for evaluation jobs",
                "doc_type",
            )
        if params.get("doc_type"):
            _validate_doc_type(params, job_type)
        _validate_range(params, "batch_size", 1, 50)
        _validate_range(params, "max_questions", 1, MAX_EVALUATION_QUESTIONS)


def _to_response(state: Any) -> JobResponse:
    """Convert a JobState to a JobResponse."""
    return JobResponse.model_validate(state.model_dump(mode="json"))


router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


@router.post("", status_code=201, response_model=JobResponse)
async def create_job(
    request: JobCreateRequest,
    job_manager: LocalJobManager = Depends(get_job_manager),
    limiter: ConcurrencyLimiter = Depends(get_concurrency_limiter),
    conn: asyncpg.Connection | None = Depends(get_optional_db_connection),
) -> JobResponse:
    """Create and launch a new pipeline job."""
    validate_job_params(request.job_type, request.params)
    state = limiter.check_and_create(request.job_type, request.params, job_manager)
    if conn is None:
        job_manager.start_local_job(state)
    else:
        await JobRepository(conn).create(state)
    return _to_response(state)


@router.get("", response_model=JobListResponse)
async def list_jobs(
    status: str | None = None,
    job_type: str | None = None,
    pipeline_run_id: str | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = 0,
    job_manager: LocalJobManager = Depends(get_job_manager),
    conn: asyncpg.Connection | None = Depends(get_optional_db_connection),
) -> JobListResponse:
    """List jobs with optional filtering and pagination."""
    if conn is None:
        jobs = job_manager.list_jobs(status=status, job_type=job_type)
        if pipeline_run_id:
            jobs = [job for job in jobs if job.pipeline_run_id == pipeline_run_id]
        total = len(jobs)
        jobs = jobs[offset : offset + limit]
        return JobListResponse(
            jobs=[_to_response(j) for j in jobs],
            total=total,
            limit=limit,
            offset=offset,
        )

    repo = JobRepository(conn)
    jobs, total = await repo.list(
        status=status,
        job_type=job_type,
        pipeline_run_id=pipeline_run_id,
        limit=limit,
        offset=offset,
    )
    return JobListResponse(
        jobs=[_to_response(j) for j in jobs],
        total=total,
        limit=limit,
        offset=offset,
    )


# NOTE: /events must be registered before /{job_id} to avoid path conflicts
@router.get("/events")
async def job_events(event_bus: EventBus = Depends(get_event_bus)) -> EventSourceResponse:
    """Stream global job events via SSE."""

    async def _generate() -> AsyncIterator[dict]:
        """Yield SSE events from the event bus."""
        async for event_type, data in event_bus.subscribe():
            yield {"event": event_type, "data": json.dumps(data)}

    return EventSourceResponse(_generate())


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: str,
    job_manager: LocalJobManager = Depends(get_job_manager),
    conn: asyncpg.Connection | None = Depends(get_optional_db_connection),
) -> JobResponse:
    """Get a single job's details."""
    if conn is None:
        try:
            return _to_response(job_manager.get_job(job_id))
        except FileNotFoundError:
            raise APIError(
                status_code=404,
                error="not_found",
                message=f"Job not found: {job_id}",
                details={"job_id": job_id},
            )

    repo = JobRepository(conn)
    state = await repo.get(job_id)
    if state is None:
        raise APIError(
            status_code=404,
            error="not_found",
            message=f"Job not found: {job_id}",
            details={"job_id": job_id},
        )
    return _to_response(state)


@router.delete("/{job_id}", response_model=JobResponse)
async def cancel_job(
    job_id: str,
    job_manager: LocalJobManager = Depends(get_job_manager),
    conn: asyncpg.Connection | None = Depends(get_optional_db_connection),
) -> JobResponse:
    """Cancel a running or pending job."""
    state = job_manager.cancel_local_job(job_id) if conn is None else await job_manager.cancel_job(job_id)
    if conn is not None:
        repo = JobRepository(conn)
        await repo.update(state)
    return _to_response(state)


@router.post("/{job_id}/terminate", response_model=JobResponse)
async def terminate_job(
    job_id: str,
    job_manager: LocalJobManager = Depends(get_job_manager),
    conn: asyncpg.Connection | None = Depends(get_optional_db_connection),
) -> JobResponse:
    """Safely terminate a running or pending job."""
    state = job_manager.cancel_local_job(job_id) if conn is None else await job_manager.cancel_job(job_id)
    if conn is not None:
        repo = JobRepository(conn)
        await repo.update(state)
    return _to_response(state)


@router.post("/{job_id}/retry", status_code=201, response_model=JobResponse)
async def retry_job(
    job_id: str,
    job_manager: LocalJobManager = Depends(get_job_manager),
    conn: asyncpg.Connection | None = Depends(get_optional_db_connection),
) -> JobResponse:
    """Retry a failed job by creating a new job with the same parameters."""
    if conn is None:
        try:
            original = job_manager.get_job(job_id)
        except FileNotFoundError:
            raise APIError(
                status_code=404,
                error="not_found",
                message=f"Job not found: {job_id}",
                details={"job_id": job_id},
            )
        if original.status != JobStatus.FAILED:
            raise APIError(
                status_code=409,
                error="invalid_state",
                message=f"Only failed jobs can be retried. Job {job_id} is {original.status}.",
                details={"job_id": job_id, "current_status": original.status},
            )
        new_state = job_manager.create_job(
            original.job_type,
            original.params,
            pipeline_run_id=original.pipeline_run_id,
            pipeline_step=original.pipeline_step,
        )
        job_manager.start_local_job(new_state)
        return _to_response(new_state)

    repo = JobRepository(conn)
    original = await repo.get(job_id)
    if original is None:
        raise APIError(
            status_code=404,
            error="not_found",
            message=f"Job not found: {job_id}",
            details={"job_id": job_id},
        )
    if original.status != JobStatus.FAILED:
        raise APIError(
            status_code=409,
            error="invalid_state",
            message=f"Only failed jobs can be retried. Job {job_id} is {original.status}.",
            details={"job_id": job_id, "current_status": original.status},
        )
    new_state = job_manager.create_job(
        original.job_type,
        original.params,
        pipeline_run_id=original.pipeline_run_id,
        pipeline_step=original.pipeline_step,
    )
    # Persist new job to database
    await repo.create(new_state)
    return _to_response(new_state)


@router.get("/{job_id}/logs")
async def job_logs(
    job_id: str,
    job_manager: LocalJobManager = Depends(get_job_manager),
) -> EventSourceResponse:
    """Stream job logs via SSE."""
    # Validate job exists (raises FileNotFoundError -> 404)
    state = job_manager.get_job(job_id)

    # Prefer stored logs from DB (written on job completion/failure).
    # Fall back to a single status line only while the job is still running
    # and no captured logs exist yet.
    if state.logs:
        log_content = state.logs
    else:
        msg = state.error.split("\n")[0] if state.error else (state.progress_message or state.status)
        log_content = f"[local] {state.status.upper()} {msg}"

    is_terminal = state.status in {
        JobStatus.COMPLETED,
        JobStatus.FAILED,
        JobStatus.CANCELLED,
    }

    async def _generate() -> AsyncIterator[dict]:
        """Yield log lines as structured SSE data events."""
        for line in log_content.splitlines():
            m = _LOG_LINE_PATTERN.match(line)
            if m:
                entry = {"timestamp": m.group(1), "level": m.group(2).upper(), "message": m.group(3).strip()}
            else:
                entry = {"timestamp": None, "level": "INFO", "message": line}
            yield {"data": json.dumps(entry)}
        # Signal the client that the stream is complete and whether the job is
        # still running.  Clients use this to decide whether to reconnect.
        yield {"event": "done", "data": json.dumps({"terminal": is_terminal})}

    return EventSourceResponse(_generate())
