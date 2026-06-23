"""
Centralized logging configuration for the Air Canada RAG Evaluation Framework.

Provides standardized logging setup for all modules.
"""

import logging
import sys
from datetime import datetime
from pathlib import Path

from rich.console import Console
from rich.logging import RichHandler

from src.utils.pii_redaction import PiiRedactionFilter
from utils.config import (
    DEFAULT_LOG_DATE_FORMAT,
    DEFAULT_LOG_FORMAT,
    DEFAULT_LOG_LEVEL,
    LOGS_DIR,
    NOISY_LOGGERS,
)

# Logger namespaces that belong to this application.  Records from these
# namespaces are allowed through at the configured level (INFO by default).
# Everything else (third-party libraries) must reach ERROR to pass through.
_APP_PREFIXES: tuple[str, ...] = (
    "src",
    "libs",
    "api",
    "qa_evaluation_pipeline",
    "qa_generation",
    "job_platform",
    "__main__",
)


class _AppOnlyFilter(logging.Filter):
    """Gate library noise at the handler level.

    Records from application namespaces pass through at any level. Records
    from *all other* namespaces (third-party libraries) are dropped unless
    they are at ERROR or above.  This is more robust than setting per-logger
    levels because some libraries explicitly set INFO on their child loggers
    after we've already configured the parent.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        name = record.name
        for prefix in _APP_PREFIXES:
            if name == prefix or name.startswith(prefix + "."):
                return True
        return record.levelno >= logging.ERROR


def setup_logging(
    level: str = DEFAULT_LOG_LEVEL,
    log_file: str | None = None,
    use_rich: bool = True,
    suppress_noisy: bool = True,
    timestamp: bool = False,
) -> tuple[logging.Logger, Path | None]:
    """
    Configure standardized logging for the application.

    Args:
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Optional log file path. If None, logs to console only
        use_rich: Use Rich formatting for console output
        suppress_noisy: Suppress verbose logs from external libraries
        timestamp: Add timestamp to log filename

    Returns:
        Tuple of (Configured logger instance, Path to log file if created)

    Example:
        from utils.logging_config import setup_logging, get_logger

        # In main script
        root_logger, log_path = setup_logging(level="INFO", log_file="app.log", timestamp=True)

        # In any module
        logger = get_logger(__name__)
        logger.info("Starting process")
    """
    # Ensure logs directory exists
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    # Convert string level to logging constant
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    # Clear any existing handlers
    root_logger = logging.getLogger()
    root_logger.handlers.clear()

    # Route Python warnings through the logging framework so they respect our filters.
    logging.captureWarnings(True)

    app_filter = _AppOnlyFilter()
    # PII redaction must run on every handler so console, Rich, and file
    # sinks are uniformly protected.  See src/utils/pii_redaction.py for
    # the patterns covered (customer IDs, emails, SSN, phone).
    pii_filter = PiiRedactionFilter()

    # Create handlers list
    handlers: list[logging.Handler] = []

    # Console handler
    if use_rich:
        console_handler: logging.Handler = RichHandler(
            # Cloud Logging maps stderr stream entries to ERROR severity.
            # Route app logs to stdout so INFO/WARNING severities are preserved.
            console=Console(stderr=False),
            show_time=True,
            show_path=False,
            rich_tracebacks=True,
            tracebacks_show_locals=False,
        )
        console_handler.setLevel(numeric_level)
        console_handler.addFilter(app_filter)
        console_handler.addFilter(pii_filter)
        handlers.append(console_handler)
    else:
        # Keep plain-text console logs on stdout for correct Cloud Logging severity mapping.
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(numeric_level)
        console_handler.setFormatter(logging.Formatter(DEFAULT_LOG_FORMAT, DEFAULT_LOG_DATE_FORMAT))
        console_handler.addFilter(app_filter)
        console_handler.addFilter(pii_filter)
        handlers.append(console_handler)

    log_path_result = None

    # File handler (if specified)
    if log_file:
        log_path = LOGS_DIR / log_file if not Path(log_file).is_absolute() else Path(log_file)

        if timestamp:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            log_path = log_path.with_name(f"{log_path.stem}_{ts}{log_path.suffix}")

        # Ensure directory exists (recursively)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path_result = log_path

        file_handler = logging.FileHandler(log_path, mode="a")
        file_handler.setLevel(logging.DEBUG)  # Log everything to file
        file_handler.setFormatter(logging.Formatter(DEFAULT_LOG_FORMAT, DEFAULT_LOG_DATE_FORMAT))
        file_handler.addFilter(app_filter)
        file_handler.addFilter(pii_filter)
        handlers.append(file_handler)

    # Configure root logger at DEBUG so all records reach the handlers;
    # the _AppOnlyFilter on each handler is the actual gate for library noise.
    logging.basicConfig(
        level=logging.DEBUG,
        handlers=handlers,
        force=True,
    )

    # Belt-and-suspenders: also set known noisy loggers to ERROR so their
    # records are discarded before even reaching the handler filter.
    if suppress_noisy:
        suppress_noisy_loggers()

    return root_logger, log_path_result


class NoisyWarningsFilter(logging.Filter):
    """Filter to suppress specific noisy log messages that cannot be silenced by level alone."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        if "there are non-text parts in the response" in msg:
            return False
        return True


def suppress_noisy_loggers(level: int = logging.ERROR) -> None:
    """
    Suppress verbose logging from external libraries.

    Args:
        level: Logging level to set for noisy loggers (default: ERROR)
    """
    for logger_name in NOISY_LOGGERS:
        logging.getLogger(logger_name).setLevel(level)

    # Keep this hook available for future noisy library filters.


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance for the given name.

    Args:
        name: Logger name (typically __name__)

    Returns:
        Logger instance

    Example:
        logger = get_logger(__name__)
        logger.info("Starting process")
    """
    return logging.getLogger(name)
