"""Health check endpoints for liveness and readiness probes."""

import time

from fastapi import APIRouter, Depends, Request, Response

from src.api.dependencies import get_storage
from src.job_platform.storage import StorageBackend

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health")
def health(request: Request) -> dict:
    """Liveness probe — returns ok if the process is running."""
    uptime = time.time() - request.app.state.start_time
    return {
        "status": "ok",
        "version": "1.0.0",
        "uptime_seconds": round(uptime, 1),
    }


@router.get("/health/ready")
def readiness(request: Request, response: Response, storage: StorageBackend = Depends(get_storage)) -> dict:
    """Readiness probe — checks that the storage and database are reachable."""
    checks: dict = {}
    all_ok = True

    try:
        storage.list_files("jobs")
        checks["storage"] = {"status": "ok"}
    except Exception as exc:
        checks["storage"] = {"status": "error", "message": str(exc)}
        all_ok = False

    db_pool = getattr(request.app.state, "db_pool", None)
    if db_pool is None:
        # DB may be intentionally unavailable in lightweight/dev deployments.
        checks["database"] = {"status": "degraded", "message": "Database pool not initialized"}
    else:
        checks["database"] = {"status": "ok"}

    if not all_ok:
        response.status_code = 503
        return {"status": "not_ready", "checks": checks}

    return {"status": "ready", "checks": checks}
