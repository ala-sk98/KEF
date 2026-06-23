"""Job manager — creates, cancels, and lists jobs via storage and DB.

The API server uses this to manage job lifecycle. An embedded worker loop
(running as an asyncio background task) polls for pending jobs and executes
them in-process via JobRunner.
"""

import asyncio
import logging
import traceback
import uuid
from datetime import UTC, datetime
from typing import Any

from src.job_platform.models import JobState, JobStatus, JobType, StateConflictError
from src.job_platform.storage import StorageBackend

logger = logging.getLogger(__name__)


class LocalJobManager:
    """Manages job lifecycle through the DB, with JSON fallback for local mode.

    All reads use synchronous psycopg2 (for sync API endpoints and the
    pipeline monitor) when the DB pool is initialized. When the DB pool is
    unavailable, job state is read from and written to local JSON storage.
    """

    def __init__(self, storage: StorageBackend):
        """Initialize the job manager.

        Args:
            storage: Storage backend used for local-mode job state and artifacts.
        """
        self.storage = storage
        self._local_tasks: dict[str, asyncio.Task] = {}

    @staticmethod
    def _job_path(job_id: str) -> str:
        """Return the storage path for a local job state file."""
        return f"jobs/{job_id}.json"

    @staticmethod
    def _db_pool_initialized() -> bool:
        """Return whether the async DB pool is available for job state."""
        try:
            from src.db.database import get_pool

            get_pool()
            return True
        except RuntimeError:
            return False

    def _write_local_job(self, state: JobState) -> JobState:
        """Persist a job state to local JSON storage."""
        self.storage.write_json(self._job_path(state.job_id), state.model_dump(mode="json"))
        return state

    def _read_local_job(self, job_id: str) -> JobState:
        """Read a job state from local JSON storage."""
        return JobState.model_validate(self.storage.read_json(self._job_path(job_id)))

    def _list_local_jobs(self, status: str | None = None, job_type: str | None = None) -> list[JobState]:
        """List local JSON-backed jobs, newest first."""
        jobs: list[JobState] = []
        for path in self.storage.list_files("jobs", extensions=[".json"]):
            try:
                state = JobState.model_validate(self.storage.read_json(path))
            except Exception:
                logger.warning("Skipping invalid local job state: %s", path, exc_info=True)
                continue
            if status and state.status.value != status:
                continue
            if job_type and state.job_type.value != job_type:
                continue
            jobs.append(state)
        return sorted(jobs, key=lambda job: job.created_at, reverse=True)

    def _resolve_local_job_id(self, job_id_prefix: str) -> str:
        """Resolve a local job ID prefix against JSON-backed jobs."""
        matches = [job.job_id for job in self._list_local_jobs() if job.job_id.startswith(job_id_prefix)]
        if len(matches) == 1:
            return matches[0]
        if not matches:
            raise FileNotFoundError(f"No local job found matching prefix: {job_id_prefix}")
        raise StateConflictError(
            f"Ambiguous prefix {job_id_prefix!r}, matches: {', '.join(match[:8] for match in matches)}"
        )

    def start_local_job(self, state: JobState) -> None:
        """Persist and start a job in-process when no database worker is available."""
        self._write_local_job(state)
        task = asyncio.create_task(
            self._run_local_job(state.job_id, state.job_type.value, state.params),
            name=f"local-job-{state.job_id[:8]}",
        )
        self._local_tasks[state.job_id] = task
        task.add_done_callback(lambda _task: self._local_tasks.pop(state.job_id, None))

    # ------------------------------------------------------------------
    # Internal DB helpers (sync psycopg2)
    # ------------------------------------------------------------------

    @staticmethod
    def _get_dsn() -> str:
        """Return a psycopg2-compatible DSN from settings."""
        from src.utils.config import settings

        return settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")

    @staticmethod
    def _get_schema() -> str:
        """Return the configured DB schema name."""
        from src.utils.config import settings

        return settings.DB_SCHEMA

    def _query_job(self, job_id: str) -> JobState:
        """Fetch a single job row from the DB by exact job_id.

        Raises FileNotFoundError if not found.
        """
        import psycopg2
        import psycopg2.extras

        schema = self._get_schema()
        with psycopg2.connect(self._get_dsn(), connect_timeout=5) as conn:
            conn.autocommit = True
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    f'SELECT * FROM "{schema}"."jobs" WHERE job_id = %s',
                    (job_id,),
                )
                row = cur.fetchone()
        if row is None:
            raise FileNotFoundError(f"No job found: {job_id}")
        return self._row_to_state(dict(row))

    def _query_jobs(self, status: str | None = None, job_type: str | None = None) -> list[JobState]:
        """List jobs from DB with optional filters."""
        import psycopg2
        import psycopg2.extras

        schema = self._get_schema()
        conditions = []
        params: list[str] = []
        if status:
            conditions.append("status = %s")
            params.append(status)
        if job_type:
            conditions.append("job_type = %s")
            params.append(job_type)
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        with psycopg2.connect(self._get_dsn(), connect_timeout=5) as conn:
            conn.autocommit = True
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(
                    f'SELECT * FROM "{schema}"."jobs" {where} ORDER BY created_at DESC',
                    params,
                )
                rows = cur.fetchall()
        return [self._row_to_state(dict(r)) for r in rows]

    @staticmethod
    def _parse_json_field(value: object) -> Any:
        """Parse psycopg2 JSON string fields (asyncpg deserializes automatically)."""
        import json

        if isinstance(value, str):
            try:
                return json.loads(value)
            except Exception:
                return value
        return value

    def _row_to_state(self, row: dict) -> JobState:
        """Convert a psycopg2 row dict to a JobState."""
        return JobState(
            job_id=row["job_id"],
            job_type=JobType(row["job_type"]),
            status=JobStatus(row["status"]),
            params=self._parse_json_field(row.get("params")) or {},
            created_at=row["created_at"],
            started_at=row.get("started_at"),
            completed_at=row.get("completed_at"),
            progress=row.get("progress", 0.0),
            progress_message=row.get("progress_message") or "",
            result=self._parse_json_field(row.get("result")),
            error=row.get("error"),
            logs=row.get("logs"),
            pipeline_run_id=row.get("pipeline_run_id"),
            pipeline_step=row.get("pipeline_step"),
        )

    def create_job(
        self,
        job_type: str,
        params: dict[str, Any],
        *,
        pipeline_run_id: str | None = None,
        pipeline_step: int | None = None,
    ) -> JobState:
        """Create a new job and persist it with ``pending`` status.

        The embedded worker loop will pick this job up and execute it.

        Args:
            job_type: One of qa_generation or evaluation.
            params: Job-type-specific parameters.
            pipeline_run_id: Optional pipeline run ID to link this job to.
            pipeline_step: Optional pipeline step index for this job.

        Returns:
            The created JobState.
        """
        job_id = str(uuid.uuid4())
        state = JobState(
            job_id=job_id,
            job_type=JobType(job_type),
            params=params,
            created_at=datetime.now(UTC),
            pipeline_run_id=pipeline_run_id,
            pipeline_step=pipeline_step,
        )
        return state

    async def _run_local_job(self, job_id: str, job_type: str, params: dict[str, Any]) -> None:
        """Run a job directly in the current process using JobRunner."""
        from src.job_platform.job_runner import JobRunner

        runner = None
        try:
            # Get DB pool so the runner can persist status/result to the DB
            db_pool = None
            try:
                from src.db.database import get_pool

                db_pool = get_pool()
            except RuntimeError:
                logger.warning("Database not initialized; local job will only update JSON storage")

            runner = JobRunner(job_id, job_type, params, self.storage, db_pool=db_pool)
            await runner._update_status(JobStatus.RUNNING)
            logger.info(f"Job {job_id} ({job_type}) started locally")

            result = await runner._dispatch()
            await runner._update_status(JobStatus.COMPLETED, result=result)
            logger.info(f"Job {job_id} completed locally")
        except asyncio.CancelledError:
            logger.info(f"Job {job_id} was cancelled locally")
            try:
                if runner:
                    await runner._update_status(JobStatus.CANCELLED)
                else:
                    state_data = self.storage.read_json(f"jobs/{job_id}.json")
                    state = JobState.model_validate(state_data)
                    state.status = JobStatus.CANCELLED
                    state.completed_at = datetime.now(UTC)
                    self.storage.write_json(f"jobs/{job_id}.json", state.model_dump(mode="json"))
            except Exception:
                logger.warning("Failed to persist cancelled state for job %s", job_id, exc_info=True)
            raise
        except Exception as e:
            error_msg = f"{type(e).__name__}: {e}\n{traceback.format_exc()}"
            try:
                if runner:
                    await runner._update_status(JobStatus.FAILED, error=error_msg)
                else:
                    state_data = self.storage.read_json(f"jobs/{job_id}.json")
                    state = JobState.model_validate(state_data)
                    state.status = JobStatus.FAILED
                    state.error = error_msg
                    state.completed_at = datetime.now(UTC)
                    self.storage.write_json(f"jobs/{job_id}.json", state.model_dump(mode="json"))
            except Exception:
                logger.warning("Failed to persist error state for job %s", job_id, exc_info=True)
            logger.error(f"Job {job_id} failed locally: {e}")

    async def cancel_job(self, job_id: str) -> JobState:
        """Cancel a running or pending job — DB write goes off the event loop.

        The cancel path issues three sequential psycopg2 (synchronous) calls:
        prefix resolution, current-state fetch, and the UPDATE itself. Running
        those inline on an async FastAPI handler parks the event loop on each
        socket round-trip, which under DB pressure blocks every other request
        for the duration of a cancel.

        ``asyncio.to_thread`` hands the whole sync chain to a worker thread so
        the event loop stays responsive while the DB call completes.
        """
        return await asyncio.to_thread(self._cancel_job_sync, job_id)

    def _cancel_job_sync(self, job_id: str) -> JobState:
        """Synchronous body of :meth:`cancel_job` — must NOT be called directly
        from an async context. Use :meth:`cancel_job` instead, which wraps
        this in ``asyncio.to_thread``."""
        job_id = self._resolve_job_id(job_id)
        state = self.get_job(job_id)

        if state.is_terminal:
            raise StateConflictError(f"Job {job_id[:8]} is already {state.status}, cannot cancel")

        from src.utils.config import settings

        schema = settings.DB_SCHEMA
        dsn = settings.DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://")
        try:
            import psycopg2

            with psycopg2.connect(dsn, connect_timeout=5) as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        f'UPDATE "{schema}"."jobs" SET status=%s, completed_at=%s'
                        f" WHERE job_id=%s AND status NOT IN (%s, %s, %s)",
                        (
                            "cancelled",
                            datetime.now(UTC),
                            job_id,
                            "completed",
                            "failed",
                            "cancelled",
                        ),
                    )
                conn.commit()
        except Exception as e:
            raise RuntimeError(f"Failed to cancel job in database: {e}") from e

        state.status = JobStatus.CANCELLED
        state.completed_at = datetime.now(UTC)
        logger.info("Cancelled job %s", job_id[:8])
        return state

    def list_jobs(self, status: str | None = None, job_type: str | None = None) -> list[JobState]:
        """List all jobs from DB, optionally filtered by status and/or type.

        Args:
            status: Filter by job status.
            job_type: Filter by job type.

        Returns:
            List of JobState objects, newest first.
        """
        if not self._db_pool_initialized():
            return self._list_local_jobs(status=status, job_type=job_type)
        try:
            return self._query_jobs(status=status, job_type=job_type)
        except Exception as e:
            logger.warning("list_jobs DB query failed: %s", e)
            return self._list_local_jobs(status=status, job_type=job_type)

    def get_job(self, job_id: str) -> JobState:
        """Get a single job's state from DB.

        Args:
            job_id: Full or prefix of the job UUID.

        Returns:
            The JobState.

        Raises:
            FileNotFoundError: If no matching job exists.
        """
        if not self._db_pool_initialized():
            resolved = self._resolve_local_job_id(job_id)
            return self._read_local_job(resolved)
        try:
            resolved = self._resolve_job_id(job_id)
            return self._query_job(resolved)
        except FileNotFoundError:
            resolved = self._resolve_local_job_id(job_id)
            return self._read_local_job(resolved)

    def cancel_local_job(self, job_id: str) -> JobState:
        """Cancel a local JSON-backed job."""
        resolved = self._resolve_local_job_id(job_id)
        state = self._read_local_job(resolved)
        if state.is_terminal:
            raise StateConflictError(f"Job {resolved[:8]} is already {state.status}, cannot cancel")
        state.status = JobStatus.CANCELLED
        state.completed_at = datetime.now(UTC)
        return self._write_local_job(state)

    def get_job_logs(self, job_id: str, follow: bool = False) -> str:  # noqa: ARG002
        """Return execution logs captured during the job run.

        Args:
            job_id: Full or prefix of the job UUID.
            follow: Ignored (kept for API compatibility).

        Returns:
            Captured log text, or empty string if not yet available.
        """
        resolved = self._resolve_job_id(job_id)  # validates existence
        try:
            state = self._query_job(resolved)
            return state.logs or ""
        except Exception as e:
            return f"Error retrieving logs: {e}"

    def check_stale_jobs(self) -> list[JobState]:
        """Find RUNNING jobs that have exceeded JOB_TIMEOUT_HOURS and mark them FAILED.

        Delegated to DB-level reconciliation at startup; this method is kept
        for API compatibility but performs a lightweight DB scan.

        Returns:
            List of JobState objects that were marked as stale.
        """
        import psycopg2

        from src.utils.config import settings

        schema = self._get_schema()
        timeout_hours = settings.JOB_TIMEOUT_HOURS
        cutoff = datetime.now(UTC) - __import__("datetime").timedelta(hours=timeout_hours)
        stale: list[JobState] = []
        try:
            with psycopg2.connect(self._get_dsn(), connect_timeout=5) as conn:
                conn.autocommit = True
                with conn.cursor() as cur:
                    cur.execute(
                        f"""
                        UPDATE "{schema}"."jobs"
                        SET status='failed', completed_at=NOW(),
                            error='Job timed out after {timeout_hours} hours'
                        WHERE status='running' AND started_at < %s
                        RETURNING job_id
                        """,
                        (cutoff,),
                    )
                    for (job_id,) in cur.fetchall():
                        try:
                            stale.append(self._query_job(job_id))
                        except Exception:
                            pass
        except Exception as e:
            logger.warning("check_stale_jobs DB query failed: %s", e)
        return stale

    def _resolve_job_id(self, job_id_prefix: str) -> str:
        """Resolve a job ID prefix to a full job ID via DB lookup.

        Args:
            job_id_prefix: Full UUID or a unique prefix of one.

        Returns:
            The full job UUID.

        Raises:
            FileNotFoundError: No matching job.
            StateConflictError: Prefix matches multiple jobs.
        """
        import psycopg2

        schema = self._get_schema()
        try:
            with psycopg2.connect(self._get_dsn(), connect_timeout=5) as conn:
                conn.autocommit = True
                with conn.cursor() as cur:
                    cur.execute(
                        f'SELECT job_id FROM "{schema}"."jobs" WHERE job_id LIKE %s ORDER BY created_at DESC',
                        (f"{job_id_prefix}%",),
                    )
                    rows = cur.fetchall()
        except Exception as e:
            raise FileNotFoundError(f"DB lookup failed for {job_id_prefix}: {e}") from e

        matches: list[str] = [str(r[0]) for r in rows]
        if len(matches) == 1:
            return matches[0]
        if len(matches) == 0:
            raise FileNotFoundError(f"No job found matching prefix: {job_id_prefix}")
        raise StateConflictError(f"Ambiguous prefix {job_id_prefix!r}, matches: {', '.join(m[:8] for m in matches)}")
