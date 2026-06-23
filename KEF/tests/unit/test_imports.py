"""Test that all required packages can be imported."""

import pytest


def test_utils_imports():
    """Test that utils modules can be imported."""
    from utils import config, logging_config


def test_async_imports():
    """Test async-related package imports."""
    try:
        import asyncio

        import aiofiles
    except ImportError:
        pytest.skip("Async packages not available")
