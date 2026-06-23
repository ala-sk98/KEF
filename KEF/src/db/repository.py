from __future__ import annotations

"""Repository layer for CRUD operations on jobs and pipelines.

Uses raw asyncpg queries against PostgreSQL. Converts between
Pydantic models (used by the application) and database rows.
"""

import builtins
import json
import logging
from datetime import datetime
from typing import Any

import asyncpg

from src.job_platform.models import JobState, JobStatus, JobType, PipelineRun, PipelineStep

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Conversion helpers: Pydantic <-> DB row
# ---------------------------------------------------------------------------


def _parse_json(value: object) -> Any:
    """Parse a JSON string if needed; pass through dicts/lists/None."""
    if isinstance(value, str):
        return json.loads(value)
    return value


def _row_to_job_state(row: asyncpg.Record) -> JobState:
    """Convert a database row to a Pydantic JobState."""
    return JobState(
        job_id=row["job_id"],
        job_type=JobType(row["job_type"]),
        status=JobStatus(row["status"]),
        params=_parse_json(row["params"]) or {},
        created_at=row["created_at"],
        started_at=row["started_at"],
        completed_at=row["completed_at"],
        progress=row["progress"],
        progress_message=row["progress_message"] or "",
        result=_parse_json(row["result"]),
        error=row["error"],
        logs=row["logs"] if "logs" in row.keys() else None,
        pipeline_run_id=row["pipeline_run_id"],
        pipeline_step=row["pipeline_step"],
        last_heartbeat_at=row["last_heartbeat_at"] if "last_heartbeat_at" in row.keys() else None,
    )


def _row_to_pipeline_run(row: asyncpg.Record, step_rows: list[asyncpg.Record]) -> PipelineRun:
    """Convert database rows to a Pydantic PipelineRun."""
    return PipelineRun(
        pipeline_run_id=row["pipeline_run_id"],
        preset=row["preset"],
        status=JobStatus(row["status"]),
        params=_parse_json(row["params"]) or {},
        created_at=row["created_at"],
        completed_at=row["completed_at"],
        steps=[
            PipelineStep(
                step=s["step"],
                job_type=JobType(s["job_type"]),
                job_id=s["job_id"],
                status=JobStatus(s["status"]),
            )
            for s in step_rows
        ],
    )


# ---------------------------------------------------------------------------
# Job operations
# ---------------------------------------------------------------------------


class JobRepository:
    """Database operations for jobs."""

    def __init__(self, conn: asyncpg.Connection | asyncpg.Pool):
        """Initialize with an asyncpg connection or pool."""
        self.conn = conn

    async def create(self, state: JobState) -> JobState:
        """Insert a new job record."""
        await self.conn.execute(
            """INSERT INTO jobs (job_id, job_type, status, params, created_at,
                   started_at, completed_at, progress, progress_message,
                   result, error, logs, pipeline_run_id, pipeline_step)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)""",
            state.job_id,
            state.job_type.value,
            state.status.value,
            json.dumps(state.params),
            state.created_at,
            state.started_at,
            state.completed_at,
            state.progress,
            state.progress_message,
            json.dumps(state.result) if state.result is not None else None,
            state.error,
            state.logs,
            state.pipeline_run_id,
            state.pipeline_step,
        )
        return state

    async def get(self, job_id: str) -> JobState | None:
        """Fetch a job by its UUID."""
        row = await self.conn.fetchrow("SELECT * FROM jobs WHERE job_id = $1", job_id)
        return _row_to_job_state(row) if row else None

    async def get_by_prefix(self, prefix: str) -> JobState | None:
        """Fetch a job by UUID prefix. Returns None if ambiguous or not found."""
        rows = await self.conn.fetch("SELECT * FROM jobs WHERE job_id LIKE $1", f"{prefix}%")
        if len(rows) == 1:
            return _row_to_job_state(rows[0])
        return None

    async def list(
        self,
        status: str | None = None,
        job_type: str | None = None,
        pipeline_run_id: str | None = None,
        *,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[list[JobState], int]:
        """List jobs with optional filters, newest first. Returns (jobs, total_count)."""
        conditions = []
        params: list = []
        idx = 1

        if status:
            conditions.append(f"status = ${idx}")
            params.append(status)
            idx += 1
        if job_type:
            conditions.append(f"job_type = ${idx}")
            params.append(job_type)
            idx += 1
        if pipeline_run_id:
            conditions.append(f"pipeline_run_id = ${idx}")
            params.append(pipeline_run_id)
            idx += 1

        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""

        total = await self.conn.fetchval(f"SELECT COUNT(*) FROM jobs{where}", *params)

        query = f"SELECT * FROM jobs{where} ORDER BY created_at DESC"
        if limit is not None:
            query += f" LIMIT ${idx}"
            params.append(limit)
            idx += 1
        if offset:
            query += f" OFFSET ${idx}"
            params.append(offset)
            idx += 1

        rows = await self.conn.fetch(query, *params)
        return [_row_to_job_state(r) for r in rows], total or 0

    async def update(self, state: JobState) -> JobState:
        """Update an existing job record from a Pydantic model."""
        await self.conn.execute(
            """UPDATE jobs SET status=$1, started_at=$2, completed_at=$3,
                   progress=$4, progress_message=$5, result=$6, error=$7,
                   pipeline_run_id=$8, pipeline_step=$9
               WHERE job_id=$10""",
            state.status.value,
            state.started_at,
            state.completed_at,
            state.progress,
            state.progress_message,
            json.dumps(state.result) if state.result is not None else None,
            state.error,
            state.pipeline_run_id,
            state.pipeline_step,
            state.job_id,
        )
        return state

    async def update_status(
        self,
        job_id: str,
        status: JobStatus,
        *,
        completed_at: datetime | None = None,
        error: str | None = None,
        progress: float | None = None,
        progress_message: str | None = None,
        result: dict | None = None,
    ) -> None:
        """Partial update of job status fields."""
        sets = ["status = $1"]
        params: list = [status.value]
        idx = 2

        if completed_at is not None:
            sets.append(f"completed_at = ${idx}")
            params.append(completed_at)
            idx += 1
        if error is not None:
            sets.append(f"error = ${idx}")
            params.append(error)
            idx += 1
        if progress is not None:
            sets.append(f"progress = ${idx}")
            params.append(progress)
            idx += 1
        if progress_message is not None:
            sets.append(f"progress_message = ${idx}")
            params.append(progress_message)
            idx += 1
        if result is not None:
            sets.append(f"result = ${idx}")
            params.append(json.dumps(result))
            idx += 1

        params.append(job_id)
        await self.conn.execute(
            f"UPDATE jobs SET {', '.join(sets)} WHERE job_id = ${idx}",
            *params,
        )

    async def upsert(self, state: JobState) -> JobState:
        """Insert or update a job record in a single statement."""
        await self.conn.execute(
            """INSERT INTO jobs (job_id, job_type, status, params, created_at,
                   started_at, completed_at, progress, progress_message,
                   result, error, logs, pipeline_run_id, pipeline_step)
               VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
               ON CONFLICT (job_id) DO UPDATE SET
                   status=EXCLUDED.status, started_at=EXCLUDED.started_at,
                   completed_at=EXCLUDED.completed_at, progress=EXCLUDED.progress,
                   progress_message=EXCLUDED.progress_message, result=EXCLUDED.result,
                   error=EXCLUDED.error, logs=EXCLUDED.logs,
                   pipeline_run_id=EXCLUDED.pipeline_run_id, pipeline_step=EXCLUDED.pipeline_step""",
            state.job_id,
            state.job_type.value,
            state.status.value,
            json.dumps(state.params),
            state.created_at,
            state.started_at,
            state.completed_at,
            state.progress,
            state.progress_message,
            json.dumps(state.result) if state.result is not None else None,
            state.error,
            state.logs,
            state.pipeline_run_id,
            state.pipeline_step,
        )
        return state

    async def update_heartbeat(self, job_id: str) -> None:
        """Stamp last_heartbeat_at = NOW() for an actively running job."""
        await self.conn.execute(
            "UPDATE jobs SET last_heartbeat_at = NOW() WHERE job_id = $1 AND status = 'running'",
            job_id,
        )

    async def claim_oldest_pending(self) -> JobState | None:
        """Atomically claim the oldest pending job as running.

        Uses ``FOR UPDATE SKIP LOCKED`` so concurrent workers never double-claim.
        Returns the claimed ``JobState`` or ``None`` if no pending jobs exist.
        """
        from datetime import UTC, datetime

        row = await self.conn.fetchrow(
            """
            WITH claimed AS (
                SELECT id FROM jobs
                WHERE status = 'pending'
                ORDER BY created_at ASC
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            UPDATE jobs SET status='running', started_at=$1
            FROM claimed
            WHERE jobs.id = claimed.id
            RETURNING jobs.*
            """,
            datetime.now(UTC),
        )
        return _row_to_job_state(row) if row else None

    async def mark_stale_running_failed(self, stale_seconds: int = 120) -> builtins.list[JobState]:
        """Mark running jobs as failed only when their heartbeat has gone stale.

        A job is considered orphaned only when its ``last_heartbeat_at`` has
        not been updated for more than ``stale_seconds`` (default 120 s), or
        when no heartbeat has ever been written and ``started_at`` is older
        than ``stale_seconds``.  Jobs whose heartbeat is fresh are left alone
        — they are still executing in another (or the same) process.
        """
        rows = await self.conn.fetch(
            """
            UPDATE jobs
            SET status='failed',
                completed_at=NOW(),
                error='Job orphaned: process restarted while job was running'
            WHERE status = 'running'
              AND (
                last_heartbeat_at < NOW() - ($1 * INTERVAL '1 second')
                OR (last_heartbeat_at IS NULL
                    AND started_at < NOW() - ($1 * INTERVAL '1 second'))
              )
            RETURNING *
            """,
            stale_seconds,
        )
        return [_row_to_job_state(r) for r in rows]

    async def exists(self, job_id: str) -> bool:
        """Check if a job exists."""
        val = await self.conn.fetchval("SELECT 1 FROM jobs WHERE job_id = $1", job_id)
        return val is not None


# ---------------------------------------------------------------------------
# Pipeline operations
# ---------------------------------------------------------------------------


class PipelineRepository:
    """Database operations for pipeline runs."""

    def __init__(self, conn: asyncpg.Connection | asyncpg.Pool):
        """Initialize with an asyncpg connection or pool."""
        self.conn = conn

    async def create(self, run: PipelineRun) -> PipelineRun:
        """Insert a new pipeline run with its steps atomically."""
        async with self.conn.transaction():
            await self.conn.execute(
                """INSERT INTO pipeline_runs (pipeline_run_id, preset, status, params, created_at, completed_at)
                   VALUES ($1, $2, $3, $4, $5, $6)""",
                run.pipeline_run_id,
                run.preset.value if hasattr(run.preset, "value") else str(run.preset),
                run.status.value,
                json.dumps(run.params),
                run.created_at,
                run.completed_at,
            )
            for step in run.steps:
                await self.conn.execute(
                    """INSERT INTO pipeline_steps (pipeline_run_id, step, job_type, job_id, status)
                       VALUES ($1, $2, $3, $4, $5)""",
                    run.pipeline_run_id,
                    step.step,
                    step.job_type.value if hasattr(step.job_type, "value") else str(step.job_type),
                    step.job_id,
                    step.status.value,
                )
        return run

    async def get(self, pipeline_run_id: str) -> PipelineRun | None:
        """Fetch a pipeline run by its UUID, including steps."""
        row = await self.conn.fetchrow(
            "SELECT * FROM pipeline_runs WHERE pipeline_run_id = $1",
            pipeline_run_id,
        )
        if row is None:
            return None
        step_rows = await self.conn.fetch(
            "SELECT * FROM pipeline_steps WHERE pipeline_run_id = $1 ORDER BY step",
            pipeline_run_id,
        )
        return _row_to_pipeline_run(row, step_rows)

    async def list(
        self,
        status: str | JobStatus | None = None,
        *,
        limit: int | None = None,
        offset: int = 0,
    ) -> tuple[list[PipelineRun], int]:
        """List pipeline runs, newest first. Returns (runs, total_count)."""
        conditions = []
        params: list = []
        idx = 1

        if status:
            status_val = status.value if isinstance(status, JobStatus) else status
            conditions.append(f"status = ${idx}")
            params.append(status_val)
            idx += 1

        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""

        total = await self.conn.fetchval(f"SELECT COUNT(*) FROM pipeline_runs{where}", *params)

        query = f"SELECT * FROM pipeline_runs{where} ORDER BY created_at DESC"
        if limit is not None:
            query += f" LIMIT ${idx}"
            params.append(limit)
            idx += 1
        if offset:
            query += f" OFFSET ${idx}"
            params.append(offset)
            idx += 1

        rows = await self.conn.fetch(query, *params)
        if not rows:
            return [], total or 0

        # Batch-fetch all steps for the listed pipelines (avoids N+1)
        run_ids = [row["pipeline_run_id"] for row in rows]
        all_step_rows = await self.conn.fetch(
            "SELECT * FROM pipeline_steps WHERE pipeline_run_id = ANY($1) ORDER BY pipeline_run_id, step",
            run_ids,
        )
        steps_by_run: dict[str, list] = {rid: [] for rid in run_ids}
        for step_row in all_step_rows:
            steps_by_run[step_row["pipeline_run_id"]].append(step_row)

        runs = [_row_to_pipeline_run(row, steps_by_run[row["pipeline_run_id"]]) for row in rows]
        return runs, total or 0

    async def update(self, run: PipelineRun) -> PipelineRun:
        """Update a pipeline run's status and completion time, and sync steps atomically."""
        async with self.conn.transaction():
            await self.conn.execute(
                "UPDATE pipeline_runs SET status=$1, completed_at=$2 WHERE pipeline_run_id=$3",
                run.status.value,
                run.completed_at,
                run.pipeline_run_id,
            )
            for step in run.steps:
                await self.conn.execute(
                    """UPDATE pipeline_steps SET job_id=$1, status=$2
                       WHERE pipeline_run_id=$3 AND step=$4""",
                    step.job_id,
                    step.status.value,
                    run.pipeline_run_id,
                    step.step,
                )
        return run

    async def update_step(
        self,
        pipeline_run_id: str,
        step: int,
        *,
        job_id: str | None = None,
        status: str | None = None,
    ) -> None:
        """Update a single pipeline step."""
        sets = []
        params: list = []
        idx = 1

        if job_id is not None:
            sets.append(f"job_id = ${idx}")
            params.append(job_id)
            idx += 1
        if status is not None:
            sets.append(f"status = ${idx}")
            params.append(status)
            idx += 1

        if sets:
            params.extend([pipeline_run_id, step])
            await self.conn.execute(
                f"UPDATE pipeline_steps SET {', '.join(sets)} WHERE pipeline_run_id = ${idx} AND step = ${idx + 1}",
                *params,
            )

    async def delete(self, pipeline_run_id: str) -> bool:
        """Delete a pipeline run and its steps (CASCADE)."""
        result = await self.conn.execute(
            "DELETE FROM pipeline_runs WHERE pipeline_run_id = $1",
            pipeline_run_id,
        )
        return bool(result == "DELETE 1")
