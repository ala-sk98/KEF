#!/usr/bin/env python3
"""
Retry utilities with exponential backoff.

Provides decorators for retrying operations with configurable
backoff strategies and error handling.
"""

import asyncio
import functools
import logging
import random
import time
from collections.abc import Awaitable, Callable
from typing import TypeVar

from utils.config import (
    DEFAULT_MAX_RETRIES,
    DEFAULT_RETRY_BACKOFF,
    DEFAULT_RETRY_DELAY,
)

logger = logging.getLogger(__name__)

T = TypeVar("T")


class RetryableError(Exception):
    """Base class for errors that should trigger retry."""

    pass


class PermanentError(Exception):
    """Base class for errors that should not be retried."""

    pass


def retry_sync(
    max_retries: int = DEFAULT_MAX_RETRIES,
    initial_delay: float = DEFAULT_RETRY_DELAY,
    backoff: float = DEFAULT_RETRY_BACKOFF,
    retryable_exceptions: tuple[type[Exception], ...] = (Exception,),
    permanent_exceptions: tuple[type[Exception], ...] = (PermanentError,),
):
    """
    Retry decorator for synchronous functions.

    Args:
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay in seconds
        backoff: Backoff multiplier (e.g., 2.0 for exponential)
        retryable_exceptions: Exceptions that trigger retry
        permanent_exceptions: Exceptions that should not be retried

    Example:
        @retry_sync(max_retries=3, initial_delay=1.0, backoff=2.0)
        def my_function():
            # May fail and be retried
            return api_call()
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        """Decorator implementation."""

        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> T:
            """Wrapper implementation."""
            delay = initial_delay
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)

                except permanent_exceptions as e:
                    logger.error(f"{func.__name__} failed with permanent error: {e}")
                    raise

                except retryable_exceptions as e:
                    last_exception = e

                    if attempt < max_retries:
                        logger.warning(
                            f"{func.__name__} failed (attempt {attempt + 1}/{max_retries + 1}): {e}. "
                            f"Retrying in {delay:.1f}s..."
                        )
                        time.sleep(delay)
                        delay *= backoff
                        delay += random.uniform(0, delay * 0.1)  # noqa: S311
                    else:
                        logger.error(f"{func.__name__} failed after {max_retries + 1} attempts")

            # All retries exhausted
            if last_exception:
                raise last_exception

            # Should not be reachable if max_retries >= 0
            raise PermanentError("Retries exhausted (unreachable)")

        return wrapper

    return decorator


def retry_async(
    max_retries: int = DEFAULT_MAX_RETRIES,
    initial_delay: float = DEFAULT_RETRY_DELAY,
    backoff: float = DEFAULT_RETRY_BACKOFF,
    retryable_exceptions: tuple[type[Exception], ...] = (Exception,),
    permanent_exceptions: tuple[type[Exception], ...] = (PermanentError,),
):
    """
    Retry decorator for async functions.

    Args:
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay in seconds
        backoff: Backoff multiplier
        retryable_exceptions: Exceptions that trigger retry
        permanent_exceptions: Exceptions that should not be retried

    Example:
        @retry_async(max_retries=3, initial_delay=1.0, backoff=2.0)
        async def my_async_function():
            return await api_call()
    """

    def decorator(func: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:
        """Decorator implementation."""

        @functools.wraps(func)
        async def wrapper(*args, **kwargs) -> T:
            """Wrapper implementation."""
            delay = initial_delay
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)

                except permanent_exceptions as e:
                    logger.error(f"{func.__name__} failed with permanent error: {e}")
                    raise

                except retryable_exceptions as e:
                    last_exception = e

                    if attempt < max_retries:
                        logger.warning(
                            f"{func.__name__} failed (attempt {attempt + 1}/{max_retries + 1}): {e}. "
                            f"Retrying in {delay:.1f}s..."
                        )
                        await asyncio.sleep(delay)
                        delay *= backoff
                        delay += random.uniform(0, delay * 0.1)  # noqa: S311
                    else:
                        logger.error(f"{func.__name__} failed after {max_retries + 1} attempts")

            # All retries exhausted
            if last_exception:
                raise last_exception

            # Should not be reachable if max_retries >= 0
            raise PermanentError("Retries exhausted (unreachable)")

        return wrapper

    return decorator


# Common retry configurations


def retry_api_call(func: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:  # noqa: UP047
    """Retry decorator configured for API calls."""
    return retry_async(  # type: ignore[no-any-return]
        max_retries=3,
        initial_delay=1.0,
        backoff=2.0,
        retryable_exceptions=(
            TimeoutError,
            ConnectionError,
            OSError,
            RetryableError,
        ),
        permanent_exceptions=(
            ValueError,  # Bad input
            TypeError,
            KeyError,
            PermanentError,
        ),
    )(func)


def retry_rate_limited_api_call(func: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:  # noqa: UP047
    """
    Retry decorator configured for rate-limited API calls.
    Uses longer delays to handle 429 RESOURCE_EXHAUSTED errors.
    """
    return retry_async(  # type: ignore[no-any-return]
        max_retries=5,  # More retries for rate limits
        initial_delay=3.0,  # Longer initial delay
        backoff=2.5,  # Steeper backoff (3s, 7.5s, 18.75s, 46.875s, 117s)
        retryable_exceptions=(
            TimeoutError,
            ConnectionError,
            OSError,
            RetryableError,
        ),
        permanent_exceptions=(
            ValueError,  # Bad input
            TypeError,
            KeyError,
            PermanentError,
        ),
    )(func)


def retry_file_io(func: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:  # noqa: UP047
    """Retry decorator configured for file I/O."""
    # Note: Using retry_async implies func is async.
    # If using with sync file I/O, this should be changed to retry_sync.
    return retry_async(  # type: ignore[no-any-return]
        max_retries=2,
        initial_delay=0.5,
        backoff=2.0,
        retryable_exceptions=(
            IOError,
            OSError,
        ),
        permanent_exceptions=(
            PermissionError,
            FileNotFoundError,  # Don't retry missing files
            PermanentError,
        ),
    )(func)


def retry_blob_download(func: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:  # noqa: UP047
    """Retry decorator configured for object/blob downloads."""
    return retry_async(  # type: ignore[no-any-return]
        max_retries=3,
        initial_delay=2.0,
        backoff=2.0,
        retryable_exceptions=(
            ConnectionError,
            TimeoutError,
            Exception,  # Azure exceptions
        ),
        permanent_exceptions=(
            PermissionError,
            ValueError,
            PermanentError,
        ),
    )(func)


# Context manager for retry logic


class RetryContext:
    """Context manager for manual retry control."""

    def __init__(
        self,
        max_retries: int = DEFAULT_MAX_RETRIES,
        initial_delay: float = DEFAULT_RETRY_DELAY,
        backoff: float = DEFAULT_RETRY_BACKOFF,
    ):
        self.max_retries = max_retries
        self.initial_delay = initial_delay
        self.backoff = backoff
        self.attempt = 0
        self.delay = initial_delay

    def __iter__(self):
        """Return the iterator."""
        return self

    def __next__(self):
        """Return the next attempt number."""
        if self.attempt > self.max_retries:
            raise StopIteration

        if self.attempt > 0:
            logger.info(f"Retry attempt {self.attempt}/{self.max_retries}")
            time.sleep(self.delay)
            self.delay *= self.backoff

        self.attempt += 1
        return self.attempt

    async def sleep_async(self):
        """Async sleep for retry delay."""
        if self.attempt > 1:
            await asyncio.sleep(self.delay)
