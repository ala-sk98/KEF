"""Tests for artifact delete endpoints."""

import json
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.dependencies import get_job_manager, get_storage


@pytest.fixture()
def client(storage):
    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_manager] = lambda: MagicMock()
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# DELETE /artifacts/documents/{doc_type}/{filename} — single document
# ---------------------------------------------------------------------------


class TestDeleteSingleDocument:
    def test_deletes_existing_file(self, client, storage):
        storage.write_file("documents/air_canada/policy1.txt", b"content")
        resp = client.delete("/api/v1/artifacts/documents/air_canada/policy1.txt")
        assert resp.status_code == 200
        assert resp.json()["status"] == "deleted"
        assert not storage.file_exists("documents/air_canada/policy1.txt")

    def test_returns_404_for_missing_file(self, client):
        resp = client.delete("/api/v1/artifacts/documents/air_canada/nonexistent.txt")
        assert resp.status_code == 404

    def test_rejects_path_traversal_in_doc_type(self, client):
        resp = client.delete("/api/v1/artifacts/documents/..%2Fetc/passwd")
        assert resp.status_code == 400

    def test_rejects_path_traversal_in_filename(self, client):
        resp = client.delete("/api/v1/artifacts/documents/air_canada/..%2F..%2Fetc%2Fpasswd")
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# DELETE /artifacts/documents/{doc_type} — all documents for a type
# ---------------------------------------------------------------------------


class TestDeleteDocumentType:
    def test_deletes_all_files_in_category(self, client, storage):
        storage.write_file("documents/air_canada/file1.txt", b"a")
        storage.write_file("documents/air_canada/file2.txt", b"b")
        storage.write_file("documents/air_canada/file3.txt", b"c")
        # Keep other files untouched
        storage.write_file("documents/reference/keep.txt", b"keep")

        resp = client.delete("/api/v1/artifacts/documents/air_canada")
        assert resp.status_code == 200
        body = resp.json()
        assert body["status"] == "deleted"
        assert body["count"] == 3

        assert storage.list_files("documents/air_canada") == []
        assert storage.file_exists("documents/reference/keep.txt")

    def test_returns_zero_count_for_empty_category(self, client):
        resp = client.delete("/api/v1/artifacts/documents/air_canada")
        assert resp.status_code == 200
        assert resp.json()["count"] == 0

    def test_rejects_path_traversal(self, client):
        resp = client.delete("/api/v1/artifacts/documents/..%2Fetc")
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# DELETE /artifacts/generated-qa/{file_id} — single QA file
# ---------------------------------------------------------------------------


class TestDeleteQaFile:
    def test_deletes_existing_qa_file(self, client, storage):
        storage.write_json("generated_qa/test_qa.json", {"qa_pairs": [{"question": "q", "answer": "a"}]})
        resp = client.delete("/api/v1/artifacts/generated-qa/test_qa.json")
        assert resp.status_code == 200
        assert resp.json()["status"] == "deleted"
        assert not storage.file_exists("generated_qa/test_qa.json")

    def test_returns_404_for_missing_qa_file(self, client):
        resp = client.delete("/api/v1/artifacts/generated-qa/nonexistent.json")
        assert resp.status_code == 404

    def test_rejects_path_traversal(self, client):
        resp = client.delete("/api/v1/artifacts/generated-qa/..passwd")
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# Storage: delete_dir
# ---------------------------------------------------------------------------


class TestStorageDeleteDir:
    def test_deletes_all_files_under_prefix(self, storage):
        storage.write_file("mydir/a.txt", b"a")
        storage.write_file("mydir/b.txt", b"b")

        count = storage.delete_dir("mydir")
        assert count == 2
        assert storage.list_files("mydir") == []

    def test_returns_zero_for_empty_prefix(self, storage):
        count = storage.delete_dir("nonexistent")
        assert count == 0
