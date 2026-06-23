"""Shared SSL utilities for tests."""

import logging
import os
from pathlib import Path

from src.utils import config

logger = logging.getLogger(__name__)


def _get_project_root() -> Path:
    """Get project root directory."""
    return Path(__file__).parent.parent.parent


def setup_ssl_certificates() -> str | None:
    """
    Setup SSL certificates for HTTPS connections.
    Uses central configuration to respect environment variables.

    Returns:
        Path to certificate file if successful, None otherwise.
    """
    # Use central SSL configuration (respects env variables)
    cert_path_str = config.SSL_CERT_PATH

    if not cert_path_str or not Path(cert_path_str).exists():
        logger.warning(f"Certificate not configured or file not found: {cert_path_str}")

        # Try to find any available certs for debugging
        project_root = _get_project_root()
        certs_dir = project_root / "certs"
        if certs_dir.exists():
            logger.info("Available certificates:")
            for cert_file in certs_dir.rglob("*.crt"):
                logger.info(f"  - {cert_file}")
        return None

    # Set environment variables for SSL verification
    os.environ["SSL_CERT_PATH"] = cert_path_str
    os.environ["OTEL_EXPORTER_OTLP_CERTIFICATE"] = cert_path_str
    os.environ["REQUESTS_CA_BUNDLE"] = cert_path_str
    os.environ["CURL_CA_BUNDLE"] = cert_path_str

    logger.info(f"✅ SSL certificate configured: {cert_path_str}")
    return cert_path_str
