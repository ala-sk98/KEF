"""Worker loop that polls for pending jobs and executes them.

The primary mode is ``embedded_worker_loop``, which runs as an asyncio
background task inside the FastAPI API process.  It polls PostgreSQL for
``pending`` jobs, atomically claims one via ``FOR UPDATE SKIP LOCKED``,
then executes it via :class:`JobRunner`.

A standalone entry point (``run_worker_loop``) also exists for running as a
separate process (``python -m src.job_platform``), but it is optional because
the embedded loop covers local development.
"""

import asyncio
import logging
import signal
import sys
from pathlib import Path

# Ensure src/ is on sys.path so orchestrator imports resolve
_src_dir = str(Path(__file__).resolve().parent.parent)
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)

from src.db.database import close_db, get_pool, init_db
from src.db.repository import JobRepository
from src.job_platform.job_runner import JobRunner
from src.job_platform.models import JobState
from src.job_platform.storage import get_storage_backend
from src.utils.config import settings
from src.utils.logging_config import setup_logging

logger = logging.getLogger(__name__)

# Default interval between poll cycles (seconds)
_POLL_INTERVAL = 5.0


async def _claim_job_db(db_pool) -> JobState | None:
    """Atomically claim the oldest pending job from the database.

    Uses ``FOR UPDATE SKIP LOCKED`` so multiple workers never double-claim.
    Returns ``None`` when no pending jobs exist.
    """
    async with db_pool.acquire() as conn:
        repo = JobRepository(conn)
        return await repo.claim_oldest_pending()


async def reconcile_stale_running_jobs(db_pool, stale_seconds: int = 120) -> int:
    """Mark RUNNING DB jobs as FAILED only when their heartbeat has gone stale.

    Jobs that are still actively executing write a heartbeat every 30 s.
    Only jobs whose heartbeat (or ``started_at``, if no heartbeat has been
    written yet) is older than ``stale_seconds`` are considered orphaned and
    marked failed.  This prevents a new API pod from killing jobs that are
    still running in a concurrent or previously live pod.
    """
    async with db_pool.acquire() as conn:
        repo = JobRepository(conn)
        stale = await repo.mark_stale_running_failed(stale_seconds=stale_seconds)
    if stale:
        logger.warning(
            "Startup reconciliation marked %d orphaned RUNNING jobs as FAILED",
            len(stale),
        )
    return len(stale)


async def _execute_job(job: JobState, storage, db_pool) -> None:
    """Execute a single job via :class:`JobRunner`."""
    runner = JobRunner(
        job_id=job.job_id,
        job_type=job.job_type.value,
        params=job.params,
        storage=storage,
        db_pool=db_pool,
    )
    await runner.run()


async def embedded_worker_loop(
    storage,
    db_pool,
    poll_interval: float = _POLL_INTERVAL,
) -> None:
    """Embedded worker loop for running inside the API process.

    Polls PostgreSQL for ``pending`` jobs and executes them concurrently.
    Designed to be launched via ``asyncio.create_task()`` in the FastAPI
    lifespan so local development does not need a separate worker process.

    Handles ``CancelledError`` gracefully (raised on app shutdown).
    """
    running_tasks: set[asyncio.Task] = set()
    logger.info("Embedded worker starting — poll interval %.1fs", poll_interval)
    consecutive_idle = 0

    async def _run_job(job: JobState) -> None:
        try:
            await _execute_job(job, storage, db_pool)
            logger.info("Finished job %s", job.job_id[:8])
        except (Exception, BaseExceptionGroup):
            logger.exception("Job %s failed", job.job_id[:8])

    while True:
        try:
            if db_pool is None:
                logger.warning("Embedded worker requires DB pool; skipping claim cycle")
                await asyncio.sleep(poll_interval)
                continue

            job = await _claim_job_db(db_pool)
            if job is None:
                consecutive_idle += 1
                backoff = min(poll_interval * (1 + consecutive_idle * 0.5), poll_interval * 4)
                await asyncio.sleep(backoff)
                continue
            consecutive_idle = 0
            logger.info("Claimed job %s (%s)", job.job_id[:8], job.job_type)
            task = asyncio.create_task(_run_job(job), name=f"job-{job.job_id[:8]}")
            running_tasks.add(task)
            task.add_done_callback(running_tasks.discard)
        except asyncio.CancelledError:
            logger.info("Embedded worker shutting down, waiting for %d running jobs...", len(running_tasks))
            for t in running_tasks:
                t.cancel()
            await asyncio.gather(*running_tasks, return_exceptions=True)
            raise
        except Exception:
            logger.exception("Unexpected error in embedded worker loop")
            await asyncio.sleep(poll_interval)


async def run_worker_loop(poll_interval: float = _POLL_INTERVAL) -> None:
    """Poll for pending jobs and execute them sequentially.

    The loop runs until a SIGTERM/SIGINT is received.
    """
    shutdown = asyncio.Event()

    def _signal_handler():
        logger.info("Received shutdown signal, finishing current job...")
        shutdown.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, _signal_handler)

    settings.initialize()
    setup_logging(level="INFO", log_file="platform/worker.log", timestamp=True)
    logger.info("Worker starting — poll interval %.1fs", poll_interval)

    # Initialize DB
    db_pool = None
    try:
        await init_db()
        db_pool = get_pool()
        logger.info("Database initialized for worker")
    except Exception as e:
        logger.warning("Database initialization failed: %s", e)

    storage = get_storage_backend()

    consecutive_idle = 0
    while not shutdown.is_set():
        try:
            if db_pool is None:
                logger.error("Standalone worker requires database; exiting")
                break
            job = await _claim_job_db(db_pool)
            if job is None:
                consecutive_idle += 1
                backoff = min(poll_interval * (1 + consecutive_idle * 0.5), poll_interval * 4)
                try:
                    await asyncio.wait_for(shutdown.wait(), timeout=backoff)
                    break  # shutdown signalled
                except TimeoutError:
                    continue
            consecutive_idle = 0
            logger.info("Claimed job %s (%s)", job.job_id[:8], job.job_type)
            await _execute_job(job, storage, db_pool)
            logger.info("Finished job %s", job.job_id[:8])
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Unexpected error in worker loop")
            try:
                await asyncio.wait_for(shutdown.wait(), timeout=poll_interval)
                break
            except TimeoutError:
                continue

    logger.info("Worker shutting down")
    try:
        await close_db()
    except Exception:
        pass


def main() -> None:
    """Entry point for ``python -m src.job_platform.worker``."""
    asyncio.run(run_worker_loop())


if __name__ == "__main__":
    main()
