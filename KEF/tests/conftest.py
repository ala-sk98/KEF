"""Pytest configuration and shared fixtures."""

import logging
import os
import sys
from pathlib import Path

# Add project root to sys.path so 'from src.utils...' imports work
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest

# Unit tests should not require cloud credentials. Force local storage backend.
os.environ.setdefault("STORAGE_BACKEND", "local")

from src.utils.logging_config import setup_logging
from tests.test_utils.fixtures import TempTestDirectory, get_project_root


@pytest.fixture(scope="session", autouse=True)
def configure_logging():
    """Configure logging once for the entire test session."""
    setup_logging(level="INFO")


@pytest.fixture
def project_root() -> Path:
    """Get the project root directory."""
    return get_project_root()


@pytest.fixture
def temp_test_dir():
    """Provide a temporary directory for tests."""
    with TempTestDirectory() as temp_dir:
        yield temp_dir


@pytest.fixture
def temp_output_dir():
    """Provide a temporary output directory for tests."""
    with TempTestDirectory(prefix="test_output_") as temp_dir:
        yield temp_dir


@pytest.fixture
def temp_docs_dir():
    """Provide a temporary documents directory for tests."""
    with TempTestDirectory(prefix="test_docs_") as temp_dir:
        yield temp_dir
