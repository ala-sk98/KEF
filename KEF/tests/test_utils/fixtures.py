"""Shared test fixtures and test data generators."""

import os
import tempfile
from pathlib import Path


def create_test_document(
    content: str | None = None, filename: str = "test_doc.txt", chronicle_id: str | None = None
) -> dict:
    """
    Create a test document with optional content.

    Args:
        content: Document content. If None, generates default content.
        filename: Name of the test file
        chronicle_id: Chronicle ID for the document. If None, derives from filename.

    Returns:
        Dict with chronicle_id, filename, file_path, and content
    """
    if chronicle_id is None:
        chronicle_id = Path(filename).stem

    if content is None:
        content = f"""
# Test Document: {chronicle_id}

## Introduction
This is a test document for the AIAA Knowledge Evaluation Framework.

## Content Section
This document contains sample information for testing Q&A generation,
evaluation, and processing capabilities.

## Key Points
1. Test point one: Important information for question generation
2. Test point two: Additional context for answer extraction
3. Test point three: Quality validation data

## Conclusion
This test document provides sufficient content for evaluation purposes.
"""

    return {
        "chronicle_id": chronicle_id,
        "filename": filename,
        "content": content,
        "file_path": None,  # Set when actually writing to disk
    }


def write_test_document(test_doc: dict, directory: Path | str) -> dict:
    """
    Write a test document to disk.

    Args:
        test_doc: Test document dict from create_test_document
        directory: Directory to write the file to

    Returns:
        Updated test document dict with file_path set
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)

    file_path = directory / test_doc["filename"]
    with open(file_path, "w") as f:
        f.write(test_doc["content"])

    test_doc["file_path"] = str(file_path)
    return test_doc


class TempTestDirectory:
    """Context manager for temporary test directories."""

    def __init__(self, prefix: str = "test_"):
        self.prefix = prefix
        self.temp_dir = None

    def __enter__(self) -> Path:
        self.temp_dir = tempfile.mkdtemp(prefix=self.prefix)
        return Path(self.temp_dir)

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.temp_dir and os.path.exists(self.temp_dir):
            import shutil

            shutil.rmtree(self.temp_dir, ignore_errors=True)


def get_project_root() -> Path:
    """Get the project root directory."""
    return Path(__file__).parent.parent.parent
