"""Concurrency limiter for per-type job limits."""

from __future__ import annotations

import logging
import threading
from typing import TYPE_CHECKING, Any

from src.api.exceptions import APIError
from src.job_platform.models import JobStatus, JobType
from src.utils.config import settings

if TYPE_CHECKING:
    from src.job_platform.job_manager import LocalJobManager
    from src.job_platform.storage import StorageBackend

logger = logging.getLogger(__name__)

_DEFAULT_LIMITS = {
    JobType.QA_GENERATION: settings.MAX_CONCURRENT_QA_GENERATION,
    JobType.EVALUATION: settings.MAX_CONCURRENT_EVALUATION,
}

_OVERRIDES_PATH = "config/concurrency_overrides.json"


class ConcurrencyLimiter:
    """Enforces per-job-type concurrency limits."""

    def __init__(self, storage: StorageBackend | None = None) -> None:
        self._storage = storage
        self._limits: dict[str, int] = {k.value: v for k, v in _DEFAULT_LIMITS.items()}
        self._lock = threading.Lock()
        self._load_overrides()

    def check(self, job_type: str, job_manager: LocalJobManager) -> None:
        """Raise APIError(429) if the concurrency limit is exceeded.

        .. deprecated:: Use :meth:`check_and_create` to avoid TOCTOU races.
        """
        with self._lock:
            self._check_limit(job_type, job_manager)

    def check_and_create(
        self,
        job_type: str,
        params: dict[str, Any],
        job_manager: LocalJobManager,
    ) -> Any:
        """Atomically check the concurrency limit and create the job.

        Holds the lock across both the count check and job creation so a
        concurrent request cannot slip through between the two steps.

        Returns:
            The new JobState from ``job_manager.create_job``.
        """
        with self._lock:
            self._check_limit(job_type, job_manager)
            return job_manager.create_job(job_type, params)

    def _check_limit(self, job_type: str, job_manager: LocalJobManager) -> None:
        """Raise if the running count meets or exceeds the limit (must hold ``_lock``)."""
        limit = self._limits.get(job_type, 1)
        running = job_manager.list_jobs(status=JobStatus.RUNNING.value, job_type=job_type)
        if len(running) >= limit:
            running_ids = [j.job_id for j in running]
            raise APIError(
                status_code=429,
                error="concurrency_limit_exceeded",
                message=f"Maximum {limit} concurrent {job_type} job(s) allowed. {len(running)} currently running.",
                details={
                    "current_running": len(running),
                    "limit": limit,
                    "job_type": job_type,
                    "running_job_ids": running_ids,
                },
            )

    def get_limits(self) -> dict[str, int]:
        """Return current concurrency limits."""
        return dict(self._limits)

    def update_limits(self, overrides: dict[str, int]) -> dict[str, int]:
        """Update concurrency limits and return the new values.

        Args:
            overrides: Mapping of job_type -> new limit.
        """
        # Validate all values before applying any to avoid partial updates.
        for key, value in overrides.items():
            if key in self._limits and value < 1:
                raise ValueError(f"Concurrency limit for '{key}' must be >= 1, got {value}")
        for key, value in overrides.items():
            if key in self._limits:
                self._limits[key] = value
        self._save_overrides()
        return dict(self._limits)

    # ------------------------------------------------------------------
    # Private helpers for storage persistence
    # ------------------------------------------------------------------

    def _load_overrides(self) -> None:
        """Load persisted overrides from storage if available."""
        if self._storage is None:
            return
        try:
            if self._storage.file_exists(_OVERRIDES_PATH):
                data = self._storage.read_json(_OVERRIDES_PATH)
                for key, value in data.items():
                    if key in self._limits:
                        self._limits[key] = int(value)
                logger.info("Loaded concurrency overrides from %s", _OVERRIDES_PATH)
        except Exception:
            logger.warning("Failed to load concurrency overrides", exc_info=True)

    def _save_overrides(self) -> None:
        """Persist current limits to storage if available."""
        if self._storage is None:
            return
        try:
            self._storage.write_json(_OVERRIDES_PATH, self._limits)
            logger.info("Saved concurrency overrides to %s", _OVERRIDES_PATH)
        except Exception:
            logger.warning("Failed to save concurrency overrides", exc_info=True)
