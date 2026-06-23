"""Pipeline management endpoints."""

import uuid

import asyncpg
from fastapi import APIRouter, Depends, Query

from src.api.dependencies import get_db_connection, get_job_manager
from src.api.exceptions import APIError
from src.api.pipeline_params import inject_step_params
from src.api.pipeline_presets import PRESETS, validate_params
from src.api.schemas import PipelineCreateRequest, PipelineListResponse, PipelineRunResponse, PipelineStepResponse
from src.db.repository import JobRepository, PipelineRepository
from src.job_platform.job_manager import LocalJobManager
from src.job_platform.models import JobStatus, PipelineRun, PipelineStep, StateConflictError

router = APIRouter(prefix="/api/v1/pipelines", tags=["pipelines"])


def _to_response(run: PipelineRun) -> PipelineRunResponse:
    """Convert a PipelineRun model to a response schema."""
    return PipelineRunResponse(
        pipeline_run_id=run.pipeline_run_id,
        preset=run.preset,
        status=run.status,
        params=run.params,
        created_at=run.created_at,
        completed_at=run.completed_at,
        steps=[
            PipelineStepResponse(step=s.step, job_type=s.job_type, job_id=s.job_id, status=s.status) for s in run.steps
        ],
    )


@router.post("", status_code=201, response_model=PipelineRunResponse)
async def create_pipeline(
    request: PipelineCreateRequest,
    job_manager: LocalJobManager = Depends(get_job_manager),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> PipelineRunResponse:
    """Create a pipeline run from a preset, launching the first step."""
    validate_params(request.preset, request.params)

    step_types = PRESETS[request.preset]
    run_id = str(uuid.uuid4())

    steps = [PipelineStep(step=i, job_type=jt) for i, jt in enumerate(step_types)]

    # Launch step 0
    first_job = job_manager.create_job(step_types[0], request.params)
    steps[0].job_id = first_job.job_id
    steps[0].status = JobStatus(first_job.status)

    # Persist job to database
    await JobRepository(conn).create(first_job)

    run = PipelineRun(
        pipeline_run_id=run_id,
        preset=request.preset,
        status=JobStatus.RUNNING,
        params=request.params,
        steps=steps,
    )

    repo = PipelineRepository(conn)
    await repo.create(run)
    return _to_response(run)


@router.get("", response_model=PipelineListResponse)
async def list_pipelines(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = 0,
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> PipelineListResponse:
    """List all pipeline runs."""
    runs, total = await PipelineRepository(conn).list(limit=limit, offset=offset)
    return PipelineListResponse(
        pipelines=[_to_response(r) for r in runs],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{run_id}", response_model=PipelineRunResponse)
async def get_pipeline(
    run_id: str,
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> PipelineRunResponse:
    """Get a pipeline run's details."""
    run = await PipelineRepository(conn).get(run_id)
    if run is None:
        raise FileNotFoundError(f"Pipeline not found: {run_id}")
    return _to_response(run)


@router.delete("/{run_id}", response_model=PipelineRunResponse)
async def cancel_pipeline(
    run_id: str,
    job_manager: LocalJobManager = Depends(get_job_manager),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> PipelineRunResponse:
    """Cancel a pipeline run and its active/pending steps."""
    repo = PipelineRepository(conn)
    run = await repo.get(run_id)
    if run is None:
        raise FileNotFoundError(f"Pipeline not found: {run_id}")

    job_repo = JobRepository(conn)
    for step in run.steps:
        if step.job_id and step.status in {JobStatus.RUNNING, JobStatus.PENDING}:
            try:
                state = await job_manager.cancel_job(step.job_id)
                step.status = JobStatus.CANCELLED
                await job_repo.update(state)
            except (FileNotFoundError, StateConflictError):
                pass
        elif step.status == JobStatus.PENDING:
            step.status = JobStatus.CANCELLED

    run.status = JobStatus.CANCELLED
    await repo.update(run)
    return _to_response(run)


@router.post("/{run_id}/retry", status_code=201, response_model=PipelineRunResponse)
async def retry_pipeline(
    run_id: str,
    job_manager: LocalJobManager = Depends(get_job_manager),
    conn: asyncpg.Connection = Depends(get_db_connection),
) -> PipelineRunResponse:
    """Retry a failed pipeline by relaunching the failed step."""
    repo = PipelineRepository(conn)
    run = await repo.get(run_id)
    if run is None:
        raise FileNotFoundError(f"Pipeline not found: {run_id}")

    if run.status != JobStatus.FAILED:
        raise APIError(
            status_code=409,
            error="invalid_state",
            message=f"Only failed pipelines can be retried. Pipeline {run_id} is {run.status}.",
            details={"pipeline_run_id": run_id, "current_status": str(run.status)},
        )

    # Find the failed step and relaunch it
    failed_step_idx: int | None = None
    for i, step in enumerate(run.steps):
        if step.status == JobStatus.FAILED:
            failed_step_idx = i
            params = inject_step_params(run, i, job_manager)
            new_job = job_manager.create_job(step.job_type, params)
            step.job_id = new_job.job_id
            step.status = JobStatus(new_job.status)
            # Persist job to database
            await JobRepository(conn).create(new_job)
            break

    # Reset all steps after the failed one to PENDING with no job_id
    if failed_step_idx is not None:
        for step in run.steps[failed_step_idx + 1 :]:
            step.status = JobStatus.PENDING
            step.job_id = None

    run.status = JobStatus.RUNNING
    await repo.update(run)
    return _to_response(run)
