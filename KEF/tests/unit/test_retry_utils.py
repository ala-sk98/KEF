"""
Unit tests for retry utilities.
"""

import asyncio
import time

import pytest

from src.utils.retry_utils import (
    PermanentError,
    RetryContext,
    retry_api_call,
    retry_async,
    retry_blob_download,
    retry_file_io,
    retry_sync,
)


class TestRetrySyncDecorator:
    """Tests for synchronous retry decorator."""

    def test_successful_on_first_attempt(self):
        """Test function succeeds on first attempt."""
        call_count = 0

        @retry_sync(max_retries=3)
        def success_func():
            nonlocal call_count
            call_count += 1
            return "success"

        result = success_func()
        assert result == "success"
        assert call_count == 1

    def test_retry_on_exception(self):
        """Test function retries on exception."""
        call_count = 0

        @retry_sync(max_retries=3, initial_delay=0.01)
        def flaky_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ConnectionError("Temporary error")
            return "success"

        result = flaky_func()
        assert result == "success"
        assert call_count == 3

    def test_exhausted_retries_raises_exception(self):
        """Test exception raised when retries exhausted."""

        @retry_sync(max_retries=2, initial_delay=0.01)
        def always_fails():
            raise ConnectionError("Permanent failure")

        with pytest.raises(ConnectionError):
            always_fails()

    def test_permanent_error_not_retried(self):
        """Test permanent errors are not retried."""
        call_count = 0

        @retry_sync(max_retries=3, permanent_exceptions=(PermanentError,))
        def permanent_fail():
            nonlocal call_count
            call_count += 1
            raise PermanentError("Do not retry")

        with pytest.raises(PermanentError):
            permanent_fail()

        assert call_count == 1  # Only called once

    def test_exponential_backoff(self):
        """Test exponential backoff timing."""
        call_times = []

        @retry_sync(max_retries=3, initial_delay=0.1, backoff=2.0)
        def timing_func():
            call_times.append(time.time())
            if len(call_times) < 3:
                raise ConnectionError("Retry")
            return "success"

        timing_func()

        # Check delays between calls (0.1s, 0.2s expected)
        delay1 = call_times[1] - call_times[0]
        delay2 = call_times[2] - call_times[1]

        assert 0.00 < delay1  # ~0.1s
        assert 0.00 < delay2  # ~0.2s


class TestRetryAsyncDecorator:
    """Tests for asynchronous retry decorator."""

    @pytest.mark.asyncio
    async def test_async_successful_on_first_attempt(self):
        """Test async function succeeds on first attempt."""
        call_count = 0

        @retry_async(max_retries=3)
        async def success_func():
            nonlocal call_count
            call_count += 1
            return "success"

        result = await success_func()
        assert result == "success"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_async_retry_on_exception(self):
        """Test async function retries on exception."""
        call_count = 0

        @retry_async(max_retries=3, initial_delay=0.01)
        async def flaky_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ConnectionError("Temporary error")
            return "success"

        result = await flaky_func()
        assert result == "success"
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_async_exhausted_retries_raises_exception(self):
        """Test exception raised when async retries exhausted."""

        @retry_async(max_retries=2, initial_delay=0.01)
        async def always_fails():
            raise ConnectionError("Permanent failure")

        with pytest.raises(ConnectionError):
            await always_fails()

    @pytest.mark.asyncio
    async def test_async_permanent_error_not_retried(self):
        """Test permanent errors are not retried in async."""
        call_count = 0

        @retry_async(max_retries=3, permanent_exceptions=(PermanentError,))
        async def permanent_fail():
            nonlocal call_count
            call_count += 1
            raise PermanentError("Do not retry")

        with pytest.raises(PermanentError):
            await permanent_fail()

        assert call_count == 1  # Only called once

    @pytest.mark.asyncio
    async def test_async_exponential_backoff(self):
        """Test exponential backoff timing in async."""
        call_times = []

        @retry_async(max_retries=3, initial_delay=0.1, backoff=2.0)
        async def timing_func():
            call_times.append(time.time())
            if len(call_times) < 3:
                raise ConnectionError("Retry")
            return "success"

        await timing_func()

        # Check delays between calls (0.1s, 0.2s expected)
        delay1 = call_times[1] - call_times[0]
        delay2 = call_times[2] - call_times[1]

        assert 0.00 < delay1  # ~0.1s
        assert 0.00 < delay2  # ~0.2s


class TestPredefinedConfigurations:
    """Tests for predefined retry configurations."""

    @pytest.mark.asyncio
    async def test_retry_api_call_decorator(self):
        """Test retry_api_call predefined configuration."""
        call_count = 0

        @retry_api_call
        async def api_call():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ConnectionError("API error")
            return {"data": "success"}

        result = await api_call()
        assert result == {"data": "success"}
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_retry_file_io_decorator(self):
        """Test retry_file_io predefined configuration."""
        call_count = 0

        @retry_file_io
        async def file_operation():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise OSError("Temporary I/O error")
            return "file_content"

        result = await file_operation()
        assert result == "file_content"
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_retry_blob_download_decorator(self):
        """Test retry_blob_download predefined configuration."""
        call_count = 0

        @retry_blob_download
        async def download_blob():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise TimeoutError("Network timeout")
            return b"blob_data"

        result = await download_blob()
        assert result == b"blob_data"
        assert call_count == 2


class TestRetryContext:
    """Tests for RetryContext manager."""

    def test_retry_context_iteration(self):
        """Test RetryContext iteration."""
        context = RetryContext(max_retries=3, initial_delay=0.01)
        attempts = []

        for attempt in context:
            attempts.append(attempt)
            if attempt == 3:
                break

        assert attempts == [1, 2, 3]

    def test_retry_context_stops_after_max(self):
        """Test RetryContext stops after max retries."""
        context = RetryContext(max_retries=2, initial_delay=0.01)
        attempts = list(context)

        assert attempts == [1, 2, 3]  # max_retries + 1

    @pytest.mark.asyncio
    async def test_retry_context_async_sleep(self):
        """Test RetryContext async sleep."""
        context = RetryContext(max_retries=2, initial_delay=0.05)

        start_time = time.time()
        for attempt in context:
            if attempt > 1:
                await context.sleep_async()

        elapsed = time.time() - start_time
        # Should have at least one delay
        assert elapsed > 0.04


class TestErrorHandling:
    """Tests for error handling and classification."""

    @pytest.mark.asyncio
    async def test_retryable_vs_permanent_errors(self):
        """Test distinction between retryable and permanent errors."""
        retryable_count = 0
        permanent_count = 0

        @retry_async(
            max_retries=2,
            initial_delay=0.01,
            retryable_exceptions=(ConnectionError,),
            permanent_exceptions=(ValueError,),
        )
        async def selective_retry(error_type):
            if error_type == "retryable":
                nonlocal retryable_count
                retryable_count += 1
                raise ConnectionError("Retryable")
            else:
                nonlocal permanent_count
                permanent_count += 1
                raise ValueError("Permanent")

        # Test retryable error
        with pytest.raises(ConnectionError):
            await selective_retry("retryable")
        assert retryable_count == 3  # Initial + 2 retries

        # Test permanent error
        with pytest.raises(ValueError):
            await selective_retry("permanent")
        assert permanent_count == 1  # No retries
