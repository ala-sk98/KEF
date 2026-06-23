"""Event bus for SSE broadcasting to subscribers."""

import asyncio
import logging
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Any


class EventBus:
    """Simple pub/sub event bus backed by asyncio.Queue per subscriber."""

    def __init__(self) -> None:
        """Initialize the event bus with an empty subscriber set."""
        self._subscribers: list[asyncio.Queue[tuple[str, dict[str, Any]]]] = []

    async def publish(self, event_type: str, data: dict[str, Any]) -> None:
        """Publish an event to all current subscribers.

        Args:
            event_type: The SSE event type string.
            data: The event payload dictionary.
        """
        for queue in list(self._subscribers):
            if queue.full():
                try:
                    queue.get_nowait()  # Drop oldest event for slow subscribers
                except asyncio.QueueEmpty:
                    pass
            await queue.put((event_type, data))

    async def subscribe(self) -> AsyncIterator[tuple[str, dict[str, Any]]]:
        """Subscribe and yield events as they arrive.

        Yields:
            Tuples of (event_type, data) for each published event.
        """
        queue: asyncio.Queue[tuple[str, dict[str, Any]]] = asyncio.Queue(maxsize=100)
        self._subscribers.append(queue)
        try:
            while True:
                yield await queue.get()
        finally:
            self._subscribers.remove(queue)


class LogPublishingHandler(logging.Handler):
    """Logging handler that publishes log records to an EventBus."""

    def __init__(self, event_bus: EventBus, level: int = logging.INFO) -> None:
        """Initialize the handler with an EventBus.

        Args:
            event_bus: The EventBus instance to publish logs to.
            level: Minimum logging level to publish.
        """
        super().__init__(level)
        self.event_bus = event_bus
        self._loop = asyncio.get_running_loop()

    def emit(self, record: logging.LogRecord) -> None:
        """Publish the log record to the event bus.

        Args:
            record: The logging record to publish.
        """
        try:
            msg = self.format(record)
            data = {
                "timestamp": datetime.fromtimestamp(record.created).strftime("%Y-%m-%d %H:%M:%S"),
                "level": record.levelname,
                "message": msg,
                "module": record.module,
            }
            # Use run_coroutine_threadsafe since logging might happen from different threads
            asyncio.run_coroutine_threadsafe(self.event_bus.publish("log", data), self._loop)
        except Exception:
            self.handleError(record)
