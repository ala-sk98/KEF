"""Tests for deduplicated QA bank handling in artifacts API."""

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


def _make_dedup_bank(storage, doc_type="air_canada"):
    """Write a deduplicated QA bank file to storage."""
    bank_data = {
        "doc_type": doc_type,
        "deduplicated_at": 1712400000,
        "total_original_questions": 50,
        "total_deduplicated_questions": 15,
        "deduplication_ratio": 0.70,
        "num_clusters": 5,
        "clusters": [
            {"cluster_id": 0, "cluster_topic": "Baggage", "original_count": 20, "selected_count": 5},
            {"cluster_id": 1, "cluster_topic": "Flight Changes", "original_count": 15, "selected_count": 5},
        ],
        "qa_pairs": [
            {
                "question": "What is the checked baggage allowance?",
                "answer": "The allowance depends on itinerary, fare brand, and status.",
                "source_document_id": "baggage_policy",
                "cluster_id": 0,
                "cluster_topic": "Baggage",
                "quality_score": 0.95,
                "category": "good",
            },
            {
                "question": "How can a customer change a flight?",
                "answer": "Eligible bookings can be changed online, in the app, or by contacting Air Canada.",
                "source_document_id": "flight_changes",
                "cluster_id": 1,
                "cluster_topic": "Flight Changes",
                "quality_score": 0.90,
                "category": "good",
            },
        ],
        "quality_metrics": {"average_quality": 0.925, "total_pairs": 2},
    }
    storage.write_json(f"generated_qa/{doc_type}/deduplicated_qa_bank.json", bank_data)
    return bank_data


class TestListQaFilesWithDedup:
    """list_qa_files should include deduplicated bank with extra metadata."""

    def test_dedup_bank_listed_with_flag(self, client, storage):
        """Deduplicated bank file should appear in list with is_deduplicated flag."""
        _make_dedup_bank(storage)
        resp = client.get("/api/v1/artifacts/qa-pairs")
        assert resp.status_code == 200
        files = resp.json()["files"]
        dedup_files = [f for f in files if f.get("is_deduplicated")]
        assert len(dedup_files) == 1
        assert dedup_files[0]["num_clusters"] == 5
        assert dedup_files[0]["qa_count"] == 2


class TestGetQaFileWithDedup:
    """get_qa_file should include cluster metadata for deduplicated bank."""

    def test_dedup_bank_returns_clusters(self, client, storage):
        """Getting a deduplicated bank should include clusters in metadata."""
        _make_dedup_bank(storage)
        resp = client.get("/api/v1/artifacts/qa-pairs/air_canada/deduplicated_qa_bank.json")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["pairs"]) == 2
        assert data["pairs"][0]["source_document_id"] == "baggage_policy"
        assert data["pairs"][0]["cluster_topic"] == "Baggage"
        assert "clusters" in data["metadata"]
        assert len(data["metadata"]["clusters"]) == 2
