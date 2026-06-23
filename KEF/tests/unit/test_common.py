"""Unit tests for utils/common.py utilities."""

import json
from pathlib import Path

import pytest

from src.utils.common import (
    build_output_filename,
    count_files_in_directory,
    ensure_directories,
    ensure_directory,
    file_exists,
    get_chronicle_id_from_filename,
    get_file_size,
    get_safe_filename,
    list_files_in_directory,
    read_json_file,
    write_json_file,
)


class TestDirectoryUtilities:
    """Test directory management utilities."""

    def test_ensure_directory_creates_new_directory(self, tmp_path):
        """Test creating a new directory."""
        test_dir = tmp_path / "test_directory"
        assert not test_dir.exists()

        result = ensure_directory(test_dir)

        assert test_dir.exists()
        assert test_dir.is_dir()
        assert result == test_dir

    def test_ensure_directory_with_existing_directory(self, tmp_path):
        """Test with directory that already exists."""
        test_dir = tmp_path / "existing_dir"
        test_dir.mkdir()

        result = ensure_directory(test_dir)

        assert test_dir.exists()
        assert result == test_dir

    def test_ensure_directory_creates_nested_directories(self, tmp_path):
        """Test creating nested directories."""
        nested_dir = tmp_path / "level1" / "level2" / "level3"
        assert not nested_dir.exists()

        result = ensure_directory(nested_dir)

        assert nested_dir.exists()
        assert result == nested_dir

    def test_ensure_directories_creates_multiple(self, tmp_path):
        """Test creating multiple directories at once."""
        dir1 = tmp_path / "dir1"
        dir2 = tmp_path / "dir2"
        dir3 = tmp_path / "dir3"

        results = ensure_directories(dir1, dir2, dir3)

        assert len(results) == 3
        assert all(d.exists() for d in [dir1, dir2, dir3])
        assert results == [dir1, dir2, dir3]


class TestFilenameUtilities:
    """Test filename manipulation utilities."""

    def test_get_safe_filename_removes_invalid_chars(self):
        """Test removing invalid characters from filename."""
        unsafe = 'file<>:"/\\|?*name.txt'
        safe = get_safe_filename(unsafe)

        assert "<" not in safe
        assert ">" not in safe
        assert ":" not in safe
        assert '"' not in safe
        assert "/" not in safe
        assert "\\" not in safe
        assert "|" not in safe
        assert "?" not in safe
        assert "*" not in safe

    def test_get_safe_filename_strips_whitespace_and_dots(self):
        """Test stripping leading/trailing whitespace and dots."""
        assert get_safe_filename("  filename  ") == "filename"
        assert get_safe_filename("..filename..") == "filename"
        assert get_safe_filename("  ..file..  ") == "file"

    def test_get_safe_filename_limits_length(self):
        """Test filename length limiting."""
        long_name = "a" * 300
        safe = get_safe_filename(long_name, max_length=100)

        assert len(safe) == 100

    def test_build_output_filename_without_timestamp(self):
        """Test building filename without timestamp."""
        filename = build_output_filename("doc_123", "qa_pairs", "json")

        assert filename == "doc_123_qa_pairs.json"

    def test_build_output_filename_with_timestamp(self):
        """Test building filename with timestamp."""
        filename = build_output_filename("doc_123", "qa_pairs", "json", timestamp=1234567890)

        assert filename == "doc_123_qa_pairs_1234567890.json"

    def test_get_chronicle_id_from_filename(self):
        """Test extracting chronicle ID from filename."""
        assert get_chronicle_id_from_filename("doc_123.txt") == "doc_123"
        assert get_chronicle_id_from_filename("/path/to/doc_456.json") == "doc_456"
        assert get_chronicle_id_from_filename(Path("doc_789.pdf")) == "doc_789"


class TestFileIOUtilities:
    """Test file I/O utilities."""

    def test_write_and_read_json_file(self, tmp_path):
        """Test writing and reading JSON files."""
        test_file = tmp_path / "test.json"
        test_data = {"key": "value", "number": 42, "list": [1, 2, 3]}

        write_json_file(test_file, test_data)

        assert test_file.exists()

        read_data = read_json_file(test_file)

        assert read_data == test_data

    def test_write_json_creates_parent_directories(self, tmp_path):
        """Test that write_json_file creates parent directories."""
        test_file = tmp_path / "nested" / "dirs" / "test.json"

        write_json_file(test_file, {"test": "data"})

        assert test_file.exists()
        assert test_file.parent.exists()

    def test_read_json_file_raises_on_missing_file(self, tmp_path):
        """Test that read_json_file raises FileNotFoundError."""
        missing_file = tmp_path / "missing.json"

        with pytest.raises(FileNotFoundError):
            read_json_file(missing_file)

    def test_file_exists_returns_true_for_existing_file(self, tmp_path):
        """Test file_exists with existing file."""
        test_file = tmp_path / "existing.txt"
        test_file.write_text("content")

        assert file_exists(test_file) is True

    def test_file_exists_returns_false_for_missing_file(self, tmp_path):
        """Test file_exists with missing file."""
        missing_file = tmp_path / "missing.txt"

        assert file_exists(missing_file) is False

    def test_get_file_size(self, tmp_path):
        """Test getting file size."""
        test_file = tmp_path / "test.txt"
        content = "Hello, World!"
        test_file.write_text(content)

        size = get_file_size(test_file)

        assert size == len(content.encode())

    def test_get_file_size_raises_on_missing_file(self, tmp_path):
        """Test get_file_size raises on missing file."""
        missing_file = tmp_path / "missing.txt"

        with pytest.raises(FileNotFoundError):
            get_file_size(missing_file)


class TestDirectoryListingUtilities:
    """Test directory listing utilities."""

    def test_list_files_in_directory(self, tmp_path):
        """Test listing files in directory."""
        # Create test files
        (tmp_path / "file1.txt").write_text("content")
        (tmp_path / "file2.txt").write_text("content")
        (tmp_path / "file3.json").write_text("{}")

        files = list_files_in_directory(tmp_path, pattern="*")

        assert len(files) == 3
        assert all(f.is_file() for f in files)

    def test_list_files_with_pattern(self, tmp_path):
        """Test listing files with pattern matching."""
        (tmp_path / "file1.txt").write_text("content")
        (tmp_path / "file2.txt").write_text("content")
        (tmp_path / "file3.json").write_text("{}")

        txt_files = list_files_in_directory(tmp_path, pattern="*.txt")

        assert len(txt_files) == 2
        assert all(f.suffix == ".txt" for f in txt_files)

    def test_list_files_recursive(self, tmp_path):
        """Test recursive file listing."""
        # Create nested structure
        (tmp_path / "file1.txt").write_text("content")
        subdir = tmp_path / "subdir"
        subdir.mkdir()
        (subdir / "file2.txt").write_text("content")

        files = list_files_in_directory(tmp_path, pattern="*.txt", recursive=True)

        assert len(files) == 2

    def test_list_files_returns_empty_for_missing_directory(self, tmp_path):
        """Test listing files in non-existent directory."""
        missing_dir = tmp_path / "missing"

        files = list_files_in_directory(missing_dir)

        assert files == []

    def test_count_files_in_directory(self, tmp_path):
        """Test counting files in directory."""
        (tmp_path / "file1.txt").write_text("content")
        (tmp_path / "file2.txt").write_text("content")
        (tmp_path / "file3.json").write_text("{}")

        count = count_files_in_directory(tmp_path, pattern="*.txt")

        assert count == 2

    def test_count_files_returns_zero_for_missing_directory(self, tmp_path):
        """Test counting files in non-existent directory."""
        missing_dir = tmp_path / "missing"

        count = count_files_in_directory(missing_dir)

        assert count == 0
