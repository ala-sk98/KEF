"""Custom exceptions and FastAPI exception handlers."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.job_platform.models import StateConflictError

logger = logging.getLogger(__name__)

# Re-export StateConflictError so callers can import from here
__all__ = ["APIError", "StateConflictError"]


class APIError(Exception):
    """Application-level error with structured response data."""

    def __init__(
        self,
        status_code: int,
        error: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.status_code = status_code
        self.error = error
        self.message = message
        self.details = details or {}
        super().__init__(message)


def register_exception_handlers(app: FastAPI) -> None:
    """Register all exception handlers on the FastAPI app."""

    @app.exception_handler(APIError)
    async def api_error_handler(_request: Request, exc: APIError) -> JSONResponse:
        """Handle application-level errors."""
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.error, "message": exc.message, "details": exc.details},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        """Handle Pydantic validation errors."""
        return JSONResponse(
            status_code=422,
            content={
                "error": "validation_error",
                "message": "Request validation failed",
                "details": {"errors": [str(e) for e in exc.errors()]},
            },
        )

    @app.exception_handler(FileNotFoundError)
    async def not_found_handler(_request: Request, exc: FileNotFoundError) -> JSONResponse:
        """Handle missing resources."""
        # Sanitize message to avoid leaking internal filesystem paths
        msg = str(exc)
        if "/" in msg or "\\" in msg:
            # Extract just the filename or resource identifier
            msg = "Resource not found"
        return JSONResponse(
            status_code=404,
            content={"error": "not_found", "message": msg, "details": {}},
        )

    @app.exception_handler(StateConflictError)
    async def state_conflict_handler(_request: Request, exc: StateConflictError) -> JSONResponse:
        """Handle state conflict errors (e.g., cancelling an already-completed job)."""
        return JSONResponse(
            status_code=409,
            content={"error": "invalid_state", "message": str(exc), "details": {}},
        )

    @app.exception_handler(Exception)
    async def generic_error_handler(_request: Request, exc: Exception) -> JSONResponse:
        """Handle unexpected errors."""
        logger.exception("Unhandled exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content={"error": "internal_error", "message": "An internal error occurred", "details": {}},
        )
