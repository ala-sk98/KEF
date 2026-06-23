"""Background pipeline monitor that advances pipeline steps."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from src.api.concurrency import ConcurrencyLimiter
from src.api.pipeline_params import inject_step_params
from src.db.database import get_pool
from src.db.repository import JobRepository, PipelineRepository
from src.job_platform.job_manager import LocalJobManager
from src.job_platform.models import JobStatus, PipelineRun

if TYPE_CHECKING:
    import asyncpg

    from src.api.events import EventBus

logger = logging.getLogger(__name__)

_TERMINAL = {JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED}


class _CachedLookup:
    """Wraps a job manager with a cache dict to satisfy the JobLookup protocol."""

    def __init__(self, job_manager: LocalJobManager, cache: dict[str, object]) -> None:
        self._job_manager = job_manager
        self._cache = cache

    def get_job(self, job_id: str) -> object:
        if job_id in self._cache:
            return self._cache[job_id]
        job = self._job_manager.get_job(job_id)
        self._cache[job_id] = job
        return job


class PipelineMonitor:
    """Monitors pipeline runs and advances steps when jobs complete."""

    def __init__(
        self,
        job_manager: LocalJobManager,
        concurrency_limiter: ConcurrencyLimiter,
        event_bus: EventBus | None = None,
        pool: asyncpg.Pool | None = None,
    ) -> None:
        """Initialize the pipeline monitor."""
        self.job_manager = job_manager
        self.concurrency_limiter = concurrency_limiter
        self.event_bus = event_bus
        self._pool = pool
        self._pending_events: list[tuple[str, dict]] = []

    async def check_pipelines(self) -> None:
        """Run a single check iteration across all active pipelines."""
        try:
            pool = self._pool or get_pool()
        except RuntimeError:
            return  # DB not initialized
        async with pool.acquire() as conn:
            repo = PipelineRepository(conn)
            runs, _ = await repo.list(status=JobStatus.RUNNING)
            for run in runs:
                try:
                    await self._process_pipeline(run, repo, conn)
                    await self._flush_events()
                except Exception:
                    logger.exception("Error processing pipeline %s", run.pipeline_run_id)

    async def _flush_events(self) -> None:
        """Publish any events queued during _process_pipeline."""
        if not self.event_bus or not self._pending_events:
            return
        events = self._pending_events[:]
        self._pending_events.clear()
        for event_type, data in events:
            await self.event_bus.publish(event_type, data)

    def _emit(self, event_type: str, data: dict) -> None:
        """Queue an event for later async publishing."""
        self._pending_events.append((event_type, data))

    async def _process_pipeline(self, run: PipelineRun, repo: PipelineRepository, conn: asyncpg.Connection) -> None:
        """Process a single pipeline: sync step statuses and advance if possible."""
        changed = False
        job_cache: dict[str, object] = {}
        old_pipeline_status = run.status

        def _get_job(job_id: str):
            """Fetch a job, using cache to avoid redundant reads within one poll cycle."""
            if job_id not in job_cache:
                job_cache[job_id] = self.job_manager.get_job(job_id)
            return job_cache[job_id]

        for step in run.steps:
            if step.job_id and step.status not in _TERMINAL:
                # Sync step status from the actual job
                try:
                    job = _get_job(step.job_id)
                    if job.status != step.status:
                        old_step_status = step.status
                        step.status = JobStatus(job.status)
                        changed = True
                        self._emit(
                            "job.status_changed",
                            {
                                "job_id": step.job_id,
                                "pipeline_run_id": run.pipeline_run_id,
                                "step": step.step,
                                "old_status": str(old_step_status),
                                "new_status": str(step.status),
                            },
                        )

                    if job.status == JobStatus.FAILED:
                        run.status = JobStatus.FAILED
                        self._emit_pipeline_change(run, old_pipeline_status)
                        await repo.update(run)
                        return

                    if job.status == JobStatus.CANCELLED:
                        run.status = JobStatus.CANCELLED
                        for remaining in run.steps:
                            if remaining.status == JobStatus.PENDING:
                                remaining.status = JobStatus.CANCELLED
                        self._emit_pipeline_change(run, old_pipeline_status)
                        await repo.update(run)
                        return
                except FileNotFoundError:
                    logger.warning(
                        "Job %s for pipeline %s step %d not found; marking as failed",
                        step.job_id,
                        run.pipeline_run_id,
                        step.step,
                    )
                    step.status = JobStatus.FAILED
                    run.status = JobStatus.FAILED
                    self._emit_pipeline_change(run, old_pipeline_status)
                    await repo.update(run)
                    return

        # Check if all steps are completed
        if all(s.status == JobStatus.COMPLETED for s in run.steps):
            run.status = JobStatus.COMPLETED
            run.completed_at = datetime.now(UTC)
            self._emit_pipeline_change(run, old_pipeline_status)
            await repo.update(run)
            return

        # Find the next pending step after a completed step
        for i, step in enumerate(run.steps):
            if step.status == JobStatus.PENDING and step.job_id is None:
                # Check if previous step is completed
                if i == 0 or run.steps[i - 1].status == JobStatus.COMPLETED:
                    params = inject_step_params(run, i, _CachedLookup(self.job_manager, job_cache))
                    try:
                        new_job = self.job_manager.create_job(step.job_type, params)
                        step.job_id = new_job.job_id
                        step.status = JobStatus(new_job.status)
                        # Persist job to database
                        job_repo = JobRepository(conn)
                        await job_repo.create(new_job)
                        changed = True
                        self._emit(
                            "job.status_changed",
                            {
                                "job_id": new_job.job_id,
                                "pipeline_run_id": run.pipeline_run_id,
                                "step": step.step,
                                "old_status": "pending",
                                "new_status": str(step.status),
                            },
                        )
                    except Exception:
                        logger.exception("Failed to launch step %d for pipeline %s", i, run.pipeline_run_id)
                break  # only advance one step at a time

        if changed:
            await repo.update(run)

    def _emit_pipeline_change(self, run: PipelineRun, old_status: JobStatus) -> None:
        """Emit a pipeline status change event if the status actually changed."""
        if run.status != old_status:
            self._emit(
                "pipeline.status_changed",
                {
                    "pipeline_run_id": run.pipeline_run_id,
                    "old_status": str(old_status),
                    "new_status": str(run.status),
                },
            )

    async def run_forever(self, interval: float = 5.0) -> None:
        """Run the monitor loop indefinitely."""
        consecutive_errors = 0
        while True:
            try:
                await self.check_pipelines()
                consecutive_errors = 0
            except asyncio.CancelledError:
                raise
            except Exception:
                consecutive_errors += 1
                logger.exception(
                    "Pipeline monitor error (consecutive=%d)",
                    consecutive_errors,
                )
                # Back off on repeated failures to avoid log spam
                if consecutive_errors >= 5:
                    await asyncio.sleep(interval * 6)
                    continue
            await asyncio.sleep(interval)
