"""
Unit tests for StorageBackend ABC, LocalStorageBackend, and factory.
"""

import inspect
import json
import os
import sys
from unittest.mock import patch

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../src")))

import pytest

from src.job_platform.storage import (
    LocalStorageBackend,
    StorageBackend,
    get_storage_backend,
)

# ============================================================================
# StorageBackend ABC
# ============================================================================


class TestStorageBackendABC:
    """Test that StorageBackend is a proper ABC."""

    def test_cannot_instantiate_abc(self):
        """StorageBackend() raises TypeError."""
        with pytest.raises(TypeError):
            StorageBackend()

    def test_defines_required_methods(self):
        """ABC defines all 8 required abstract methods."""
        abstract_methods = {
            name for name, m in inspect.getmembers(StorageBackend) if getattr(m, "__isabstractmethod__", False)
        }
        expected = {
            "read_file",
            "write_file",
            "read_json",
            "write_json",
            "list_files",
            "list_dirs",
            "file_exists",
            "delete_file",
        }
        assert abstract_methods == expected


# ============================================================================
# LocalStorageBackend — Write/Read (bytes)
# ============================================================================


class TestLocalStorageBackendWriteReadBytes:
    """Test LocalStorageBackend raw byte read/write."""

    def test_write_file_and_read_file(self, storage):
        """Bytes round-trip through write_file and read_file."""
        data = b"hello world"
        result_path = storage.write_file("test.bin", data)
        assert isinstance(result_path, str)
        assert storage.read_file("test.bin") == data

    def test_read_file_missing_raises(self, storage):
        """Reading a non-existent file raises FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            storage.read_file("nonexistent.bin")

    def test_write_file_creates_parent_dirs(self, storage):
        """Writing to nested/path/file.txt auto-creates parent directories."""
        storage.write_file("a/b/c/deep.txt", b"deep content")
        assert storage.read_file("a/b/c/deep.txt") == b"deep content"


# ============================================================================
# LocalStorageBackend — Write/Read (JSON)
# ============================================================================


class TestLocalStorageBackendWriteReadJSON:
    """Test LocalStorageBackend JSON read/write."""

    def test_write_json_and_read_json(self, storage):
        """Dict round-trip through write_json and read_json."""
        data = {"key": "value", "nested": {"a": 1}}
        storage.write_json("data.json", data)
        assert storage.read_json("data.json") == data

    def test_read_json_missing_raises(self, storage):
        """Reading a non-existent JSON file raises FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            storage.read_json("nonexistent.json")

    def test_write_json_creates_parent_dirs(self, storage):
        """Write JSON to nested path auto-creates parents."""
        storage.write_json("deep/nested/dir/file.json", {"ok": True})
        assert storage.file_exists("deep/nested/dir/file.json")


# ============================================================================
# LocalStorageBackend — Atomic Writes
# ============================================================================


class TestLocalStorageBackendAtomicWrites:
    """Test that write_file and write_json use atomic writes."""

    def test_write_json_atomic_no_partial(self, storage):
        """Written JSON file contains valid, complete JSON — not partial data."""
        data = {"key": "value", "nested": {"a": 1, "list": [1, 2, 3]}}
        storage.write_json("atomic.json", data)
        # Read raw bytes and parse to confirm it's valid JSON
        raw = storage.read_file("atomic.json")
        parsed = json.loads(raw.decode("utf-8"))
        assert parsed == data

    def test_write_file_no_temp_remnants(self, storage):
        """After write_file completes, no temporary files remain in the directory."""
        storage.write_file("clean.bin", b"some data")
        parent_dir = storage._resolve("clean.bin").parent
        all_files = list(parent_dir.iterdir())
        # Only the target file should exist, no tmp files
        assert len(all_files) == 1
        assert all_files[0].name == "clean.bin"

    def test_write_json_preserves_original_on_error(self, storage):
        """If write_json fails mid-write, the original file is preserved."""
        original_data = {"original": True}
        storage.write_json("preserve.json", original_data)

        # Mock os.replace to simulate a failure after temp file is written
        with patch("src.job_platform.storage.os.replace", side_effect=OSError("disk error")):
            with pytest.raises(OSError, match="disk error"):
                storage.write_json("preserve.json", {"corrupted": True})

        # Original data should still be intact
        assert storage.read_json("preserve.json") == original_data

    def test_write_file_preserves_original_on_error(self, storage):
        """If write_file fails mid-write, the original file is preserved."""
        storage.write_file("preserve.bin", b"original")

        with patch("src.job_platform.storage.os.replace", side_effect=OSError("disk error")):
            with pytest.raises(OSError, match="disk error"):
                storage.write_file("preserve.bin", b"corrupted")

        assert storage.read_file("preserve.bin") == b"original"

    def test_write_json_no_temp_remnants(self, storage):
        """After write_json completes, no temporary files remain."""
        storage.write_json("clean.json", {"key": "value"})
        parent_dir = storage._resolve("clean.json").parent
        all_files = list(parent_dir.iterdir())
        assert len(all_files) == 1
        assert all_files[0].name == "clean.json"


# ============================================================================
# LocalStorageBackend — List Files
# ============================================================================


class TestLocalStorageBackendListFiles:
    """Test LocalStorageBackend file listing."""

    def test_list_files_returns_all(self, storage):
        """Lists all files under a prefix directory."""
        storage.write_json("data/a.json", {"a": 1})
        storage.write_json("data/b.json", {"b": 2})
        storage.write_json("data/c.json", {"c": 3})
        storage.write_file("data/readme.txt", b"hi")

        files = storage.list_files("data")
        assert len(files) == 4

    def test_list_files_empty_dir(self, storage):
        """Returns empty list for nonexistent prefix."""
        assert storage.list_files("nonexistent") == []

    def test_list_files_with_extensions_filter(self, storage):
        """Filters by extensions when provided."""
        storage.write_json("data/a.json", {"a": 1})
        storage.write_json("data/b.json", {"b": 2})
        storage.write_file("data/readme.txt", b"hi")

        json_files = storage.list_files("data", extensions=[".json"])
        assert len(json_files) == 2
        assert all(f.endswith(".json") for f in json_files)


# ============================================================================
# LocalStorageBackend — Exists/Delete
# ============================================================================


class TestLocalStorageBackendExistsDelete:
    """Test LocalStorageBackend existence checks and deletion."""

    def test_file_exists_true(self, storage):
        """Returns True for existing file."""
        storage.write_file("exists.txt", b"yes")
        assert storage.file_exists("exists.txt") is True

    def test_file_exists_false(self, storage):
        """Returns False for non-existent file."""
        assert storage.file_exists("nope.txt") is False

    def test_delete_file_removes(self, storage):
        """Deleting a file removes it and returns True."""
        storage.write_file("to_delete.txt", b"bye")
        assert storage.delete_file("to_delete.txt") is True
        assert storage.file_exists("to_delete.txt") is False

    def test_delete_file_missing_returns_false(self, storage):
        """Deleting a non-existent file returns False."""
        assert storage.delete_file("missing.txt") is False


# ============================================================================
# LocalStorageBackend — Path safety
# ============================================================================


class TestLocalStorageBackendPathSafety:
    """Test that paths resolve within base_dir."""

    def test_resolve_stays_within_base(self, storage):
        """Resolved path starts with base_dir."""
        resolved = storage._resolve("subdir/file.json")
        assert str(resolved).startswith(str(storage.base_dir))

    def test_resolve_rejects_parent_traversal(self, storage):
        """_resolve raises ValueError for paths with '..' that escape base_dir."""
        with pytest.raises(ValueError, match="Path traversal detected"):
            storage._resolve("../../etc/passwd")

    def test_resolve_rejects_absolute_path(self, storage):
        """_resolve raises ValueError for absolute paths outside base_dir."""
        with pytest.raises(ValueError, match="Path traversal detected"):
            storage._resolve("/etc/passwd")

    def test_resolve_allows_normal_paths(self, storage):
        """_resolve works for normal relative paths."""
        resolved = storage._resolve("documents/policy/doc.html")
        expected = (storage.base_dir / "documents" / "policy" / "doc.html").resolve()
        assert resolved == expected

    def test_resolve_allows_nested_paths(self, storage):
        """_resolve works for nested paths like jobs/uuid.json."""
        resolved = storage._resolve("jobs/uuid.json")
        expected = (storage.base_dir / "jobs" / "uuid.json").resolve()
        assert resolved == expected

    def test_resolve_rejects_dotdot_in_middle(self, storage):
        """_resolve rejects paths with '..' that escape even when nested."""
        with pytest.raises(ValueError, match="Path traversal detected"):
            storage._resolve("subdir/../../../etc/passwd")


# ============================================================================
# Factory Function
# ============================================================================


class TestStorageFactory:
    """Test get_storage_backend factory."""

    def test_local_returns_local_backend(self, tmp_path):
        """Factory with 'local' returns LocalStorageBackend."""
        backend = get_storage_backend("local", base_dir=tmp_path)
        assert isinstance(backend, LocalStorageBackend)

    def test_unknown_raises_value_error(self):
        """Factory with unknown type raises ValueError."""
        with pytest.raises(ValueError, match="Unknown storage backend"):
            get_storage_backend("s3")

    def test_default_uses_settings(self, tmp_path, monkeypatch):
        """Factory with no backend_type reads settings.STORAGE_BACKEND."""
        from src.utils.config import settings

        monkeypatch.setattr(settings, "STORAGE_BACKEND", "local")
        backend = get_storage_backend(base_dir=tmp_path)
        assert isinstance(backend, LocalStorageBackend)
