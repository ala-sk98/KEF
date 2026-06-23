"""Common utility functions to eliminate code duplication."""

import json
import logging
import os
import re
import ssl
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def create_ssl_context(cert_path: str | Path | None = None) -> ssl.SSLContext:
    """
    Create an isolated SSL context that trusts only the provided CA bundle.

    Uses ``ssl.SSLContext`` directly instead of ``ssl.create_default_context()``
    to avoid inheriting a system CA store that may contain expired
    intermediate certificates that cause
    ``CERTIFICATE_VERIFY_FAILED`` even when the project CA bundle is clean.

    Args:
        cert_path: Path to a PEM CA bundle to trust.  If ``None`` or the file
                   does not exist the function falls back to the ``certifi``
                   bundle so that public TLS connections still work.

    Returns:
        A fully configured :class:`ssl.SSLContext` ready for use with
        ``httpx.AsyncClient(verify=ctx)`` or similar.
    """
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = True
    ctx.verify_mode = ssl.CERT_REQUIRED

    resolved = Path(cert_path) if cert_path else None
    if resolved and resolved.exists():
        ctx.load_verify_locations(str(resolved))
        logger.debug(f"SSL context loaded from project bundle: {resolved}")
    else:
        import certifi

        ctx.load_verify_locations(certifi.where())
        logger.debug("SSL context loaded from certifi bundle (fallback)")

    return ctx


def ensure_directory(path: str | Path) -> Path:
    """
    Ensure a directory exists, creating it if necessary.

    Args:
        path: Directory path to ensure exists

    Returns:
        Path object for the directory
    """
    path = Path(path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def ensure_directories(*paths: str | Path) -> list[Path]:
    """
    Ensure multiple directories exist, creating them if necessary.

    Args:
        *paths: Variable number of directory paths

    Returns:
        List of Path objects for the directories
    """
    return [ensure_directory(path) for path in paths]


def get_safe_filename(name: str, max_length: int = 255) -> str:
    """
    Convert a string to a safe filename by removing/replacing invalid characters.

    Args:
        name: String to convert to safe filename
        max_length: Maximum filename length (default: 255)

    Returns:
        Safe filename string
    """
    # Remove or replace invalid characters
    safe_name = re.sub(r'[<>:"/\\|?*]', "_", name)
    # Remove leading/trailing whitespace and dots
    safe_name = safe_name.strip(". ")
    # Limit length
    if len(safe_name) > max_length:
        safe_name = safe_name[:max_length]
    return safe_name


def read_json_file(file_path: str | Path) -> dict | list:
    """
    Read and parse a JSON file.

    Args:
        file_path: Path to JSON file

    Returns:
        Parsed JSON data (dict or list)

    Raises:
        FileNotFoundError: If file doesn't exist
        json.JSONDecodeError: If file is not valid JSON
    """
    with open(file_path) as f:
        return json.load(f)  # type: ignore[no-any-return]


def write_json_file(file_path: str | Path, data: Any, indent: int = 2) -> None:
    """
    Write data to a JSON file.

    Args:
        file_path: Path to write JSON file
        data: Data to serialize to JSON
        indent: Indentation level (default: 2)
    """
    # Ensure parent directory exists
    file_path = Path(file_path)
    file_path.parent.mkdir(parents=True, exist_ok=True)

    with open(file_path, "w") as f:
        json.dump(data, f, indent=indent, default=str)


def file_exists(file_path: str | Path) -> bool:
    """
    Check if a file exists.

    Args:
        file_path: Path to check

    Returns:
        True if file exists, False otherwise
    """
    return Path(file_path).exists()


def get_file_size(file_path: str | Path) -> int:
    """
    Get the size of a file in bytes.

    Args:
        file_path: Path to file

    Returns:
        File size in bytes

    Raises:
        FileNotFoundError: If file doesn't exist
    """
    return Path(file_path).stat().st_size


def list_files_in_directory(directory: str | Path, pattern: str = "*", recursive: bool = False) -> list[Path]:
    """
    List files in a directory matching a pattern.

    Args:
        directory: Directory to search
        pattern: Glob pattern to match (default: "*")
        recursive: If True, search recursively (default: False)

    Returns:
        List of Path objects for matching files
    """
    directory = Path(directory)
    if not directory.exists():
        return []

    if recursive:
        return [p for p in directory.rglob(pattern) if p.is_file()]
    return [p for p in directory.glob(pattern) if p.is_file()]


def get_chronicle_id_from_filename(filename: str | Path) -> str:
    """
    Extract chronicle ID from a filename.

    Args:
        filename: Filename or path

    Returns:
        Chronicle ID (filename stem without extension)
    """
    return Path(filename).stem


def build_output_filename(
    chronicle_id: str, suffix: str = "qa_pairs", extension: str = "json", timestamp: int | None = None
) -> str:
    """
    Build a standardized output filename.

    Args:
        chronicle_id: Chronicle ID for the document
        suffix: Filename suffix (default: "qa_pairs")
        extension: File extension without dot (default: "json")
        timestamp: Optional timestamp to include

    Returns:
        Formatted filename
    """
    if timestamp:
        return f"{chronicle_id}_{suffix}_{timestamp}.{extension}"
    return f"{chronicle_id}_{suffix}.{extension}"


def count_files_in_directory(directory: str | Path, pattern: str = "*") -> int:
    """
    Count files in a directory matching a pattern.

    Args:
        directory: Directory to search
        pattern: Glob pattern to match (default: "*")

    Returns:
        Number of matching files
    """
    return len(list_files_in_directory(directory, pattern))
