"""FastAPI application factory and lifespan management."""

import asyncio
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

from src.api.concurrency import ConcurrencyLimiter
from src.api.events import EventBus, LogPublishingHandler
from src.api.exceptions import register_exception_handlers
from src.api.pipeline_monitor import PipelineMonitor
from src.api.routers import artifacts, config, health, jobs, pipelines, rag
from src.db.database import close_db, init_db
from src.job_platform.job_manager import LocalJobManager
from src.job_platform.storage import get_storage_backend
from src.job_platform.worker import embedded_worker_loop, reconcile_stale_running_jobs
from src.utils.config import settings
from src.utils.logging_config import _AppOnlyFilter

logger = logging.getLogger(__name__)

_UI_DIR = Path(__file__).parent.parent.parent / "ui" / "dist"


class StripPrefixMiddleware:
    """ASGI middleware that strips a configured URL prefix from every request.

    This keeps local reverse-proxy setups from requiring duplicate route
    definitions when the app is mounted under a path prefix.
    """

    def __init__(self, app: ASGIApp, prefix: str) -> None:
        """Initialize the middleware with the prefix to strip."""
        self.app = app
        self.prefix = prefix.rstrip("/")
        self.prefix_slash = self.prefix + "/"

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Strip prefix from http/websocket scopes; pass everything else through."""
        if scope["type"] in ("http", "websocket"):
            path: str = scope.get("path", "")
            if path == self.prefix or path.startswith(self.prefix_slash):
                new_path = path[len(self.prefix) :] or "/"
                scope = dict(scope)
                scope["path"] = new_path
                raw = scope.get("raw_path", b"")
                prefix_bytes = self.prefix.encode("latin-1")
                scope["raw_path"] = raw[len(prefix_bytes) :] if raw.startswith(prefix_bytes) else raw or b"/"
        await self.app(scope, receive, send)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Initialize shared resources on startup and clean up on shutdown."""
    settings.initialize()

    app.state.start_time = time.time()
    try:
        app.state.db_pool = await init_db()
    except Exception as e:
        logger.error("Database initialization failed — pipeline features unavailable: %s", e)
        app.state.db_pool = None
    app.state.storage = get_storage_backend()

    app.state.job_manager = LocalJobManager(storage=app.state.storage)
    app.state.concurrency_limiter = ConcurrencyLimiter()
    app.state.event_bus = EventBus()

    if app.state.db_pool is not None:
        try:
            await reconcile_stale_running_jobs(app.state.db_pool)
        except Exception:
            logger.exception("Startup reconciliation failed")

    # Add log publishing handler to redirect app logs to event bus
    log_handler = LogPublishingHandler(app.state.event_bus)
    log_handler.addFilter(_AppOnlyFilter())
    logging.getLogger().addHandler(log_handler)

    # Reduce worker/job-platform and third-party job noise to errors only.
    # Individual job logs are captured per-job and stored in the DB.
    for _noisy in (
        "src.job_platform",
        "src.job_platform.worker",
        "src.job_platform.job_runner",
        "qa_evaluation_pipeline",
    ):
        logging.getLogger(_noisy).setLevel(logging.ERROR)

    monitor = PipelineMonitor(
        job_manager=app.state.job_manager,
        concurrency_limiter=app.state.concurrency_limiter,
        event_bus=app.state.event_bus,
    )

    def _monitor_done(task: asyncio.Task) -> None:
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            logger.error("Pipeline monitor crashed: %s", exc, exc_info=exc)

    monitor_task = asyncio.create_task(monitor.run_forever())
    monitor_task.add_done_callback(_monitor_done)

    # Embedded worker: polls for pending jobs and executes them in-process.
    def _worker_done(task: asyncio.Task) -> None:
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            logger.error("Embedded worker crashed: %s", exc, exc_info=exc)

    worker_task = asyncio.create_task(
        embedded_worker_loop(
            storage=app.state.storage,
            db_pool=app.state.db_pool,
        )
    )
    worker_task.add_done_callback(_worker_done)

    yield
    worker_task.cancel()
    monitor_task.cancel()
    try:
        await worker_task
    except asyncio.CancelledError:
        pass
    except Exception:
        logger.exception("Embedded worker error during shutdown")
    try:
        await monitor_task
    except asyncio.CancelledError:
        pass
    except Exception:
        logger.exception("Pipeline monitor error during shutdown")
    logging.getLogger().removeHandler(log_handler)
    await close_db()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="Knowledge Evaluation Platform",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_methods=["*"],
        allow_headers=["*"],
        allow_credentials=True,
    )
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(jobs.router)
    app.include_router(config.router)
    app.include_router(artifacts.router)
    app.include_router(pipelines.router)
    app.include_router(rag.router)

    # Serve React SPA — must be registered AFTER API routes.
    if _UI_DIR.is_dir():
        # Serve compiled static assets (js/css) under /assets with correct MIME types.
        _assets_dir = _UI_DIR / "assets"
        if _assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(_assets_dir)), name="ui-assets")

        # SPA catch-all: serve real files if they exist, otherwise return index.html
        # so that React Router handles client-side navigation for deep links.
        # API paths that reach this catch-all are genuine 404s (all real API
        # routes are registered without trailing slashes above).
        @app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"], include_in_schema=False)
        async def serve_spa(full_path: str) -> FileResponse:
            if full_path.startswith("api/") or full_path == "api":
                return JSONResponse({"detail": "Not Found"}, status_code=404)  # type: ignore[return-value]
            file_path = _UI_DIR / full_path
            if file_path.is_file():
                return FileResponse(str(file_path))
            return FileResponse(str(_UI_DIR / "index.html"))

        logger.info(f"Serving UI from {_UI_DIR}")

    return app


def create_asgi_app() -> ASGIApp:
    """Create the app, optionally wrapped with a path-stripping middleware."""
    fastapi_app = create_app()
    if settings.APP_PATH_PREFIX:
        logger.info("Stripping URL prefix '%s' from all requests (APP_PATH_PREFIX)", settings.APP_PATH_PREFIX)
        return StripPrefixMiddleware(fastapi_app, prefix=settings.APP_PATH_PREFIX)
    return fastapi_app
