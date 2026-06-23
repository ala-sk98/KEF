"""Tests for full config GET/PUT endpoints with secret redaction."""

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from src.api.app import create_app
from src.api.dependencies import get_job_manager, get_storage
from src.utils.config import settings


@pytest.fixture
def client(storage, monkeypatch):
    """Create a test client with dependency overrides."""
    monkeypatch.setattr(settings, "RAG_CORPUS_DATABASE_URL", SecretStr(""))
    monkeypatch.setattr(settings, "RAG_CORPUS_TABLE", "embeddings")
    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_manager] = lambda: MagicMock()
    with TestClient(app) as c:
        yield c


class TestGetConfig:
    """Tests for GET /api/v1/config."""

    def test_get_config_returns_sections(self, client):
        """Config response includes expected top-level sections."""
        resp = client.get("/api/v1/config")
        assert resp.status_code == 200
        data = resp.json()
        assert "models" in data
        assert "batch" in data
        assert "concurrency" in data
        assert data["corpus"]["RAG_CORPUS_DATABASE_URL_CONFIGURED"] is False
        assert data["corpus"]["RAG_CORPUS_TABLE"] == "embeddings"

    def test_get_config_exposes_active_score_weights(self, client):
        """Config response exposes the active two-judge composite weights only."""
        resp = client.get("/api/v1/config")
        assert resp.status_code == 200
        data = resp.json()

        assert set(data["score_weights"]) == {
            "SCORE_WEIGHT_GROUNDEDNESS",
            "SCORE_WEIGHT_ANSWER_QUALITY",
            "SCORE_WEIGHT_SOURCE_DOCUMENT_RECALL",
        }
        assert "MIN_JUDGE_ACCURACY" not in data["quality_thresholds"]
        assert "SCORE_WEIGHT_LLM_JUDGE_ACCURACY" not in data["score_weights"]

    def test_get_config_redacts_secrets(self, client):
        """Secret fields are redacted in the response."""
        resp = client.get("/api/v1/config")
        data = resp.json()
        # No raw secret values should appear.
        flat = str(data)
        if "secrets" in data:
            for value in data["secrets"].values():
                assert value == "**********" or value == ""
        assert "OPENAI_API_KEY" not in flat


class TestPutConfig:
    """Tests for PUT /api/v1/config."""

    def test_put_config_persists_overrides(self, client, storage):
        """PUT writes overrides to config/overrides.json."""
        resp = client.put("/api/v1/config", json={"batch": {"EVALUATION_BATCH_SIZE": 5}})
        assert resp.status_code == 200
        # Verify persisted in storage
        overrides = storage.read_json("config/overrides.json")
        assert overrides["batch"]["EVALUATION_BATCH_SIZE"] == 5

    def test_put_config_null_removes_override(self, client, storage):
        """PUT with null value removes that override."""
        # First set an override
        client.put("/api/v1/config", json={"batch": {"EVALUATION_BATCH_SIZE": 5}})
        # Then remove it
        resp = client.put("/api/v1/config", json={"batch": {"EVALUATION_BATCH_SIZE": None}})
        assert resp.status_code == 200
        overrides = storage.read_json("config/overrides.json")
        assert "EVALUATION_BATCH_SIZE" not in overrides.get("batch", {})
