"""Entry point for running the API server: python -m src.api."""

import uvicorn

from src.api.app import create_asgi_app
from src.utils.config import settings
from src.utils.logging_config import setup_logging


def main() -> None:
    """Start the uvicorn server."""
    # Configure root logger and suppress verbose SDK request/response dumps.
    setup_logging(level="INFO", use_rich=False, suppress_noisy=True)
    uvicorn.run(
        "src.api.app:create_asgi_app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=settings.ENVIRONMENT == "local",
        factory=True,
    )


if __name__ == "__main__":
    main()
