"""Tests for the Air Canada evaluation source catalog."""

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from src.utils.evaluation_config import DOCUMENT_TYPES, EvaluationConfigLoader, is_document_type


class TestEvaluationConfigLoader:
    def test_loads_air_canada_definition(self):
        loader = EvaluationConfigLoader()
        all_defs = loader.get_all()
        assert set(all_defs) == {"air_canada"}
        assert all_defs["air_canada"].label == "Air Canada Corpus"
        assert all_defs["air_canada"].source_type == "document"

    def test_get_source_returns_single_definition(self):
        loader = EvaluationConfigLoader()
        definition = loader.get_source("air_canada")
        assert definition is not None
        assert definition.doc_type == "air_canada"

    def test_get_document_keys(self):
        assert EvaluationConfigLoader().get_document_keys() == ["air_canada"]

    def test_only_document_sources_are_configured(self):
        loader = EvaluationConfigLoader()
        assert loader.get_sources() == loader.get_all()
        assert loader.is_document("air_canada") is True


class TestDocumentTypesConstant:
    def test_document_types_contains_air_canada(self):
        assert DOCUMENT_TYPES == frozenset({"air_canada"})

    def test_is_document_type_helper(self):
        assert is_document_type("air_canada") is True
        assert is_document_type("unknown") is False


class TestDocTypesEndpoint:
    @pytest.fixture
    def client(self):
        from src.api.app import create_app
        from src.api.dependencies import get_job_manager, get_storage
        from src.job_platform.storage import LocalStorageBackend

        app = create_app()
        app.dependency_overrides[get_storage] = lambda: LocalStorageBackend(Path("/tmp/test-eval-config"))
        app.dependency_overrides[get_job_manager] = lambda: MagicMock()
        with TestClient(app) as c:
            yield c

    def test_returns_air_canada_source(self, client):
        resp = client.get("/api/v1/config/doc-types")
        assert resp.status_code == 200
        data = resp.json()
        assert data["doc_types"] == ["air_canada"]
        assert data["groups"] == {"documents": {"label": "RAG Corpus", "types": ["air_canada"]}}
