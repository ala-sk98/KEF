"""
Storage backend abstraction for platform file I/O.

Provides a StorageBackend ABC and a local filesystem implementation. Pipeline
code should use this interface for file operations so tests and local runs share
the same path-safety behavior.
"""

try:
    import fcntl
except ImportError:
    fcntl = None  # type: ignore[assignment]

try:
    import msvcrt
except ImportError:
    msvcrt = None  # type: ignore[assignment]

import json
import logging
import os
import tempfile
from abc import ABC, abstractmethod
from collections.abc import Callable
from pathlib import Path
from typing import IO, Any

logger = logging.getLogger(__name__)


def _lock_file(f: IO[Any], shared: bool = False) -> None:
    """Acquire a file lock in a cross-platform way."""
    if fcntl:
        lock_type = fcntl.LOCK_SH if shared else fcntl.LOCK_EX
        fcntl.flock(f, lock_type)
    elif msvcrt:
        # Windows msvcrt.locking only supports exclusive locking.
        # It locks from the current file position.
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, os.path.getsize(f.name) or 1)  # type: ignore[attr-defined]
        except OSError as e:
            logger.warning(f"Failed to acquire lock on Windows: {e}")
    else:
        logger.debug("No file locking mechanism available on this platform")


def _unlock_file(f: IO[Any]) -> None:
    """Release a file lock in a cross-platform way."""
    if fcntl:
        fcntl.flock(f, fcntl.LOCK_UN)
    elif msvcrt:
        try:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, os.path.getsize(f.name) or 1)  # type: ignore[attr-defined]
        except OSError as e:
            logger.warning(f"Failed to release lock on Windows: {e}")
    else:
        pass


class StorageBackend(ABC):
    """Abstract storage backend for platform file I/O."""

    @abstractmethod
    def read_file(self, path: str) -> bytes:
        """Read a file and return its contents as bytes."""

    @abstractmethod
    def write_file(self, path: str, data: bytes) -> str:
        """Write bytes to the given path. Returns the path written."""

    @abstractmethod
    def read_json(self, path: str) -> Any:
        """Read a JSON file and return its parsed contents."""

    @abstractmethod
    def write_json(self, path: str, data: dict[str, Any] | list[Any]) -> str:
        """Write a dict or list as JSON to the given path. Returns the path written."""

    @abstractmethod
    def list_files(self, prefix: str, extensions: list[str] | None = None) -> list[str]:
        """List files under a prefix, optionally filtering by extension."""

    @abstractmethod
    def list_dirs(self, prefix: str) -> list[str]:
        """List immediate subdirectory names under a prefix."""

    @abstractmethod
    def file_exists(self, path: str) -> bool:
        """Check if a file exists at the given path."""

    @abstractmethod
    def delete_file(self, path: str) -> bool:
        """Delete a file. Returns True if deleted, False if not found."""

    def delete_dir(self, prefix: str) -> int:
        """Delete all files under a prefix. Returns count of files deleted."""
        files = self.list_files(prefix)
        count = 0
        for f in files:
            if self.delete_file(f):
                count += 1
        return count


class LocalStorageBackend(StorageBackend):
    """Local filesystem storage backend."""

    def __init__(self, base_dir: str | Path) -> None:
        """Initialize with a base directory for all file operations.

        Args:
            base_dir: Root directory. All paths are resolved relative to this.
        """
        self.base_dir = Path(base_dir).resolve()
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve(self, path: str) -> Path:
        """Resolve a relative path against the base directory.

        Raises:
            ValueError: If the resolved path escapes the base directory.
        """
        resolved = (self.base_dir / path).resolve()
        if not resolved.is_relative_to(self.base_dir):
            raise ValueError(f"Path traversal detected: {path}")
        return resolved

    def read_file(self, path: str) -> bytes:
        """Read a file from the local filesystem as bytes."""
        file_path = self._resolve(path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        return file_path.read_bytes()

    def write_file(self, path: str, data: bytes) -> str:
        """Write bytes to the local filesystem atomically.

        Writes to a temporary file first, then renames to the target path.
        This prevents partial/corrupt files if the process crashes mid-write.
        """
        file_path = self._resolve(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(dir=file_path.parent)
        try:
            os.write(fd, data)
            os.close(fd)
            os.replace(tmp_path, file_path)
        except BaseException:
            try:
                os.close(fd)
            except OSError:
                pass
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise
        return str(file_path)

    def read_json(self, path: str) -> dict[str, Any]:
        """Read a JSON file from the local filesystem with shared lock."""
        file_path = self._resolve(path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        with open(file_path, encoding="utf-8") as f:
            _lock_file(f, shared=True)
            try:
                data: dict[str, Any] = json.load(f)
                return data
            finally:
                _unlock_file(f)

    def write_json(self, path: str, data: dict[str, Any] | list[Any]) -> str:
        """Write a dict or list as JSON to the local filesystem atomically with exclusive lock.

        Acquires an exclusive advisory lock on a sibling .lock file, writes to
        a temporary file, then renames to the target path.  This serialises
        concurrent read-modify-write cycles and prevents partial/corrupt files.
        """
        file_path = self._resolve(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = file_path.with_suffix(file_path.suffix + ".lock")
        with open(lock_path, "w") as lock_f:
            _lock_file(lock_f, shared=False)
            try:
                fd, tmp_path = tempfile.mkstemp(dir=file_path.parent)
                try:
                    with os.fdopen(fd, "w", encoding="utf-8") as f:
                        json.dump(data, f, indent=2, default=str, ensure_ascii=False)
                    os.replace(tmp_path, file_path)
                except BaseException:
                    try:
                        os.unlink(tmp_path)
                    except OSError:
                        pass
                    raise
            finally:
                _unlock_file(lock_f)
        # Clean up the lock file (best-effort)
        try:
            lock_path.unlink(missing_ok=True)
        except OSError:
            pass
        return str(file_path)

    def update_json(self, path: str, updater: Callable[[dict[str, Any]], dict[str, Any]]) -> dict[str, Any]:
        """Atomically read-modify-write a JSON file.

        Holds an exclusive lock across the read, ``updater`` call, and write
        so no other process can interleave.  Returns the updated data.
        """
        file_path = self._resolve(path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = file_path.with_suffix(file_path.suffix + ".lock")
        with open(lock_path, "w") as lock_f:
            _lock_file(lock_f, shared=False)
            try:
                with open(file_path, encoding="utf-8") as f:
                    data = json.load(f)
                data = updater(data)
                fd, tmp_path = tempfile.mkstemp(dir=file_path.parent)
                try:
                    with os.fdopen(fd, "w", encoding="utf-8") as f:
                        json.dump(data, f, indent=2, default=str, ensure_ascii=False)
                    os.replace(tmp_path, file_path)
                except BaseException:
                    try:
                        os.unlink(tmp_path)
                    except OSError:
                        pass
                    raise
            finally:
                _unlock_file(lock_f)
        try:
            lock_path.unlink(missing_ok=True)
        except OSError:
            pass
        return data

    def list_files(self, prefix: str, extensions: list[str] | None = None) -> list[str]:
        """List files under a directory prefix."""
        dir_path = self._resolve(prefix)
        if not dir_path.is_dir():
            return []
        files = []
        for f in dir_path.iterdir():
            if f.is_file():
                if extensions is None or f.suffix in extensions:
                    files.append(f.relative_to(self.base_dir).as_posix())
        return sorted(files)

    def list_dirs(self, prefix: str) -> list[str]:
        """List immediate subdirectory names under a prefix."""
        dir_path = self._resolve(prefix)
        if not dir_path.is_dir():
            return []
        return sorted(d.name for d in dir_path.iterdir() if d.is_dir())

    def file_exists(self, path: str) -> bool:
        """Check if a file exists on the local filesystem."""
        return self._resolve(path).exists()

    def delete_file(self, path: str) -> bool:
        """Delete a file from the local filesystem."""
        try:
            self._resolve(path).unlink()
            return True
        except FileNotFoundError:
            return False


def get_storage_backend(
    backend_type: str | None = None,
    base_dir: str | Path | None = None,
) -> StorageBackend:
    """Factory to create the configured storage backend.

    Args:
        backend_type: Only 'local' is supported. Reads settings.STORAGE_BACKEND if None.
        base_dir: Base directory for local backend. Reads settings.DATA_DIR if None.

    Returns:
        Configured StorageBackend instance.

    Raises:
        ValueError: If backend_type is not recognized.
    """
    from src.utils.config import settings

    if backend_type is None:
        backend_type = settings.STORAGE_BACKEND

    if backend_type == "local":
        if base_dir is None:
            base_dir = settings.DATA_DIR
        return LocalStorageBackend(base_dir)

    raise ValueError(f"Unknown storage backend: {backend_type!r}. Supported: 'local'")
