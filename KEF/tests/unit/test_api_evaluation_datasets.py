"""Tests for normalized evaluation dataset artifact endpoints."""

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.dependencies import get_job_manager, get_storage
from src.qa_evaluation_pipeline.datasets import DATASET_SCHEMA_VERSION


@pytest.fixture
def client(storage):
    from unittest.mock import MagicMock

    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_manager] = lambda: MagicMock()
    with TestClient(app) as c:
        yield c


def _dataset(dataset_source: str = "manual_curated", dataset_id: str = "faq_silver_set", display_name: str = "FAQ Silver Set"):
    return {
        "schema_version": DATASET_SCHEMA_VERSION,
        "dataset_id": dataset_id,
        "dataset_source": dataset_source,
        "display_name": display_name,
        "doc_type": "air_canada",
        "created_at": "2026-05-27T12:00:00Z",
        "question_count": 1,
        "source_file": "data/questions.csv",
        "skipped_count": 0,
        "skipped_rows": [],
        "items": [
            {
                "question_id": "q1",
                "document_id": "checked",
                "question": "What is checked baggage?",
                "answer": "Checked baggage depends on itinerary.",
                "expected_sources": ["https://www.aircanada.com/checked.html"],
                "question_number": 1,
                "document_type": "air_canada",
                "provenance": {"dataset_source": dataset_source, "dataset_id": dataset_id},
                "metadata": {"source_row_number": 2},
            }
        ],
    }


def test_list_evaluation_datasets(client, storage):
    storage.write_json("evaluation_sets/manual_curated/faq_silver_set.json", _dataset())

    resp = client.get("/api/v1/artifacts/evaluation-datasets")

    assert resp.status_code == 200
    data = resp.json()
    assert data["datasets"] == [
        {
            "dataset_source": "manual_curated",
            "dataset_id": "faq_silver_set",
            "display_name": "FAQ Silver Set",
            "doc_type": "air_canada",
            "question_count": 1,
            "created_at": "2026-05-27T12:00:00Z",
            "path": "evaluation_sets/manual_curated/faq_silver_set.json",
            "schema_version": DATASET_SCHEMA_VERSION,
        }
    ]


def test_get_evaluation_dataset_detail(client, storage):
    storage.write_json("evaluation_sets/manual_curated/faq_silver_set.json", _dataset())

    resp = client.get("/api/v1/artifacts/evaluation-datasets/manual_curated/faq_silver_set")

    assert resp.status_code == 200
    data = resp.json()
    assert data["dataset_id"] == "faq_silver_set"
    assert data["rows"][0]["question"] == "What is checked baggage?"
    assert data["rows"][0]["expected_sources"] == ["https://www.aircanada.com/checked.html"]
    assert data["rows"][0]["provenance"] == {"dataset_source": "manual_curated", "dataset_id": "faq_silver_set"}
    assert data["skipped_count"] == 0


def test_mixed_evaluation_dataset_is_listed_and_readable(client, storage):
    storage.write_json(
        "evaluation_sets/mixed/combined_baseline.json",
        _dataset(dataset_source="mixed", dataset_id="combined_baseline", display_name="Combined Baseline"),
    )

    list_resp = client.get("/api/v1/artifacts/evaluation-datasets")
    detail_resp = client.get("/api/v1/artifacts/evaluation-datasets/mixed/combined_baseline")

    assert list_resp.status_code == 200
    assert list_resp.json()["datasets"][0]["dataset_source"] == "mixed"
    assert detail_resp.status_code == 200
    assert detail_resp.json()["dataset_source"] == "mixed"


def test_get_evaluation_dataset_rejects_unknown_source(client):
    resp = client.get("/api/v1/artifacts/evaluation-datasets/unknown/faq_silver_set")

    assert resp.status_code == 422
    assert "dataset_source" in resp.json()["message"]
