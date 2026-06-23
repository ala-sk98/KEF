"""Document metadata helpers for the Air Canada RAG corpus."""

from pathlib import Path


def detect_document_type(filename: str) -> str:
    """Return the current corpus document type for a filename."""
    return "air_canada"


def extract_document_id_from_filename(filename: str) -> str:
    """Return a stable document id from a filename or path."""
    return Path(filename).stem


def get_document_metadata(filename: str) -> dict[str, str | None]:
    """Extract normalized metadata from a source document filename."""
    return {
        "document_type": detect_document_type(filename),
        "filename": filename,
        "document_id": extract_document_id_from_filename(filename),
    }
