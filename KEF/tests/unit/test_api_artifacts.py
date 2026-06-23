"""Tests for artifact browsing endpoints."""

import json

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.dependencies import get_job_manager, get_storage
from src.api.routers import artifacts
from src.qa_evaluation_pipeline.source_matching import normalize_source_id


@pytest.fixture
def client(storage):
    """Create a test client with dependency overrides."""
    from unittest.mock import MagicMock

    app = create_app()
    app.dependency_overrides[get_storage] = lambda: storage
    app.dependency_overrides[get_job_manager] = lambda: MagicMock()
    with TestClient(app) as c:
        yield c


# ---------------------------------------------------------------------------
# GET /api/v1/artifacts/documents
# ---------------------------------------------------------------------------


class TestListDocuments:
    """Tests for GET /api/v1/artifacts/documents."""

    def test_list_documents_returns_files(self, client, storage):
        """Documents are listed from storage."""
        storage.write_file("documents/policy/doc1.pdf", b"pdf-content")
        storage.write_file("documents/policy/doc2.html", b"<html></html>")
        resp = client.get("/api/v1/artifacts/documents?doc_type=policy")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["files"]) == 2

    def test_list_documents_filters_by_type(self, client, storage):
        """Only documents of the requested doc_type are returned."""
        storage.write_file("documents/policy/doc1.pdf", b"pdf")
        storage.write_file("documents/procedure/doc2.pdf", b"pdf")
        resp = client.get("/api/v1/artifacts/documents?doc_type=policy")
        data = resp.json()
        assert len(data["files"]) == 1
        assert "policy" in data["files"][0]

    def test_list_documents_empty(self, client):
        """Empty doc directory returns empty list."""
        resp = client.get("/api/v1/artifacts/documents?doc_type=nonexistent")
        assert resp.status_code == 200
        assert resp.json()["files"] == []


# ---------------------------------------------------------------------------
# GET /api/v1/artifacts/documents/{doc_type}/{filename}
# ---------------------------------------------------------------------------


class TestGetDocumentContent:
    """Tests for GET /api/v1/artifacts/documents/{doc_type}/{filename}."""

    def test_get_pdf_returns_bytes_with_correct_content_type(self, client, storage):
        """PDF document is returned with application/pdf content type."""
        storage.write_file("documents/policy/report.pdf", b"%PDF-1.4 fake pdf content")
        resp = client.get("/api/v1/artifacts/documents/policy/report.pdf")
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "application/pdf"
        assert resp.content == b"%PDF-1.4 fake pdf content"

    def test_get_html_returns_bytes_with_correct_content_type(self, client, storage):
        """HTML document is returned with text/html content type."""
        html = b"<html><body>Hello</body></html>"
        storage.write_file("documents/procedure/page.html", html)
        resp = client.get("/api/v1/artifacts/documents/procedure/page.html")
        assert resp.status_code == 200
        assert "text/html" in resp.headers["content-type"]
        assert resp.content == html

    def test_get_document_sets_inline_disposition(self, client, storage):
        """Content-Disposition is set to inline for in-browser display."""
        storage.write_file("documents/policy/doc.pdf", b"pdf-bytes")
        resp = client.get("/api/v1/artifacts/documents/policy/doc.pdf")
        assert resp.status_code == 200
        assert "inline" in resp.headers["content-disposition"]

    def test_get_document_not_found_returns_404(self, client):
        """Missing document returns 404."""
        resp = client.get("/api/v1/artifacts/documents/policy/nonexistent.pdf")
        assert resp.status_code == 404

    def test_get_document_unknown_extension_defaults_to_octet_stream(self, client, storage):
        """Unknown file extension falls back to application/octet-stream."""
        storage.write_file("documents/policy/data.zzzzz", b"unknown data")
        resp = client.get("/api/v1/artifacts/documents/policy/data.zzzzz")
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "application/octet-stream"


# ---------------------------------------------------------------------------
# GET /api/v1/artifacts/corpus-exports
# ---------------------------------------------------------------------------


class TestCorpusExports:
    """Tests for read-only exported corpus artifact browsing."""

    def test_list_corpus_export_types(self, client, storage):
        storage.write_file("corpus_exports/air_canada/job-1/doc.txt", b"text")
        storage.write_file("corpus_exports/policy/job-2/doc.txt", b"text")

        resp = client.get("/api/v1/artifacts/corpus-exports/types")

        assert resp.status_code == 200
        assert resp.json()["types"] == ["air_canada", "policy"]

    def test_list_corpus_exports_for_doc_type(self, client, storage):
        storage.write_file("corpus_exports/air_canada/job-1/doc1.txt", b"text")
        storage.write_file("corpus_exports/air_canada/job-1/doc2.txt", b"text")
        storage.write_file("corpus_exports/air_canada/job-2/doc.txt", b"text")

        resp = client.get("/api/v1/artifacts/corpus-exports?doc_type=air_canada")

        assert resp.status_code == 200
        assert resp.json()["exports"] == [
            {
                "doc_type": "air_canada",
                "export_id": "job-1",
                "path": "corpus_exports/air_canada/job-1",
                "file_count": 2,
            },
            {
                "doc_type": "air_canada",
                "export_id": "job-2",
                "path": "corpus_exports/air_canada/job-2",
                "file_count": 1,
            },
        ]

    def test_list_corpus_export_files(self, client, storage):
        storage.write_file("corpus_exports/air_canada/job-1/refunds.txt", b"refunds")

        resp = client.get("/api/v1/artifacts/corpus-exports/air_canada/job-1")

        assert resp.status_code == 200
        assert resp.json()["files"] == ["corpus_exports/air_canada/job-1/refunds.txt"]

    def test_get_corpus_export_content(self, client, storage):
        storage.write_file("corpus_exports/air_canada/job-1/refunds.txt", b"Source: https://example.test")

        resp = client.get("/api/v1/artifacts/corpus-exports/air_canada/job-1/refunds.txt")

        assert resp.status_code == 200
        assert "text/plain" in resp.headers["content-type"]
        assert resp.content == b"Source: https://example.test"

    def test_corpus_export_rejects_path_traversal(self, client):
        resp = client.get("/api/v1/artifacts/corpus-exports/air_canada/..%2Fsecret")

        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# GET/POST/PUT/DELETE /api/v1/artifacts/qa-pairs
# ---------------------------------------------------------------------------


class TestQAPairs:
    """Tests for QA pair artifact endpoints."""

    def test_list_qa_files(self, client, storage):
        """QA pair JSON files are listed with metadata."""
        storage.write_json(
            "generated_qa/file1.json",
            {
                "qa_pairs": [{"question": "Q", "answer": "A", "quality_score": 0.8}],
                "quality_metrics": {"average_quality": 0.8},
            },
        )
        storage.write_json(
            "generated_qa/file2.json",
            {
                "qa_pairs": [
                    {"question": "Q1", "answer": "A1", "quality_score": 0.6},
                    {"question": "Q2", "answer": "A2", "quality_score": 0.9},
                ],
                "quality_metrics": {"average_quality": 0.75},
            },
        )
        resp = client.get("/api/v1/artifacts/qa-pairs")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["files"]) == 2
        # Files should be objects with name, qa_count, average_quality
        file1 = next(f for f in data["files"] if f["name"] == "file1.json")
        assert file1["qa_count"] == 1
        assert file1["average_quality"] == 0.8
        file2 = next(f for f in data["files"] if f["name"] == "file2.json")
        assert file2["qa_count"] == 2
        assert file2["average_quality"] == 0.75

    def test_list_qa_files_flat_list_format(self, client, storage):
        """Files with flat list format also work."""
        storage.write_json(
            "generated_qa/flat.json",
            [
                {"question": "Q", "answer": "A"},
            ],
        )
        resp = client.get("/api/v1/artifacts/qa-pairs")
        data = resp.json()
        f = data["files"][0]
        assert f["name"] == "flat.json"
        assert f["qa_count"] == 1
        assert f["average_quality"] is None

    def test_get_qa_file_content_with_qa_pairs_key(self, client, storage):
        """Files using 'qa_pairs' key are parsed correctly."""
        storage.write_file("documents/procedure/test_doc.pdf", b"pdf")
        storage.write_json(
            "generated_qa/test.json",
            {
                "source_document_name": "test_doc.pdf",
                "qa_pairs": [
                    {"question": "What is X?", "answer": "X is Y.", "quality_score": 0.9, "category": "good"},
                    {
                        "question": "What is A?",
                        "answer": "A is B.",
                        "quality_score": 0.4,
                        "category": "needs_refinement",
                    },
                ],
                "quality_metrics": {"average_quality": 0.65},
            },
        )
        resp = client.get("/api/v1/artifacts/qa-pairs/test.json")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["pairs"]) == 2
        assert data["pairs"][0]["index"] == 0
        assert data["pairs"][0]["question"] == "What is X?"
        assert data["pairs"][0]["category"] == "good"
        # Metadata should be included
        assert data["metadata"]["qa_count"] == 2
        assert data["metadata"]["average_quality"] == 0.65
        assert data["metadata"]["source_document_name"] == "test_doc.pdf"
        assert data["metadata"]["source_doc_type"] == "procedure"

    def test_get_qa_file_content_flat_list(self, client, storage):
        """Files with flat list format still work."""
        pairs = [
            {"question": "What is X?", "answer": "X is Y."},
            {"question": "What is A?", "answer": "A is B."},
        ]
        storage.write_json("generated_qa/test.json", pairs)
        resp = client.get("/api/v1/artifacts/qa-pairs/test.json")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["pairs"]) == 2
        assert data["pairs"][0]["index"] == 0
        assert data["pairs"][1]["index"] == 1
        assert data["metadata"]["qa_count"] == 2
        assert data["metadata"]["average_quality"] is None

    def test_add_qa_pair_preserves_file_structure(self, client, storage):
        """POST appends a pair and preserves the original file structure."""
        storage.write_json(
            "generated_qa/test.json",
            {
                "qa_pairs": [{"question": "Q1", "answer": "A1"}],
                "quality_metrics": {"average_quality": 0.8},
            },
        )
        new_pair = {"question": "Q2", "answer": "A2"}
        resp = client.post("/api/v1/artifacts/qa-pairs/test.json/pairs", json=new_pair)
        assert resp.status_code == 201
        data = storage.read_json("generated_qa/test.json")
        # Structure should be preserved
        assert "qa_pairs" in data
        assert len(data["qa_pairs"]) == 2
        assert data["qa_pairs"][1]["question"] == "Q2"

    def test_add_qa_pair_flat_list(self, client, storage):
        """POST appends a pair to flat list files."""
        storage.write_json("generated_qa/test.json", [{"question": "Q1", "answer": "A1"}])
        new_pair = {"question": "Q2", "answer": "A2"}
        resp = client.post("/api/v1/artifacts/qa-pairs/test.json/pairs", json=new_pair)
        assert resp.status_code == 201
        data = storage.read_json("generated_qa/test.json")
        assert len(data) == 2
        assert data[1]["question"] == "Q2"

    def test_edit_qa_pair_updates_at_index(self, client, storage):
        """PUT updates a pair at the specified index."""
        storage.write_json(
            "generated_qa/test.json",
            {"qa_pairs": [{"question": "Q1", "answer": "A1"}, {"question": "Q2", "answer": "A2"}]},
        )
        resp = client.put(
            "/api/v1/artifacts/qa-pairs/test.json/pairs/0",
            json={"question": "Q1-updated", "answer": "A1-updated"},
        )
        assert resp.status_code == 200
        data = storage.read_json("generated_qa/test.json")
        assert data["qa_pairs"][0]["question"] == "Q1-updated"

    def test_delete_qa_pair_reindexes(self, client, storage):
        """DELETE removes a pair and the file shrinks."""
        storage.write_json(
            "generated_qa/test.json",
            {"qa_pairs": [{"question": "Q1", "answer": "A1"}, {"question": "Q2", "answer": "A2"}]},
        )
        resp = client.delete("/api/v1/artifacts/qa-pairs/test.json/pairs/0")
        assert resp.status_code == 200
        data = storage.read_json("generated_qa/test.json")
        assert len(data["qa_pairs"]) == 1
        assert data["qa_pairs"][0]["question"] == "Q2"


# ---------------------------------------------------------------------------
# Path Traversal Prevention
# ---------------------------------------------------------------------------


class TestPathTraversalPrevention:
    """Tests that path traversal attempts are rejected with 400."""

    def test_artifact_document_filename_traversal(self, client, storage):
        """filename with '..' in document content endpoint returns 400."""
        # The :path capture in {filename:path} will receive the full suffix
        resp = client.get("/api/v1/artifacts/documents/policy/..%2F..%2Fetc%2Fpasswd")
        assert resp.status_code == 400

    def test_artifact_document_doc_type_traversal(self, client, storage):
        """doc_type query param with '..' is rejected."""
        resp = client.get("/api/v1/artifacts/documents?doc_type=../../../etc")
        assert resp.status_code == 400

    def test_artifact_qa_file_id_traversal(self, client, storage):
        """file_id with '..' in QA pairs endpoint is rejected."""
        resp = client.get("/api/v1/artifacts/qa-pairs/..passwd")
        assert resp.status_code == 400

    def test_artifact_evaluation_run_id_traversal(self, client, storage):
        """run_id with '..' in evaluations metrics endpoint is rejected."""
        resp = client.get("/api/v1/artifacts/evaluations/..evil/metrics")
        assert resp.status_code == 400

    def test_artifact_document_doc_type_path_param_traversal(self, client, storage):
        """doc_type path param with '..' in document content endpoint returns 400."""
        resp = client.get("/api/v1/artifacts/documents/..evil/file.pdf")
        assert resp.status_code == 400


# ---------------------------------------------------------------------------
# GET /api/v1/artifacts/evaluations
# ---------------------------------------------------------------------------


class TestEvaluations:
    """Tests for evaluation artifact endpoints."""

    def test_list_evaluation_runs(self, client, storage):
        """Evaluation runs are listed from storage."""
        storage.write_json("evaluations/run-1/metrics.json", {"accuracy": 0.9})
        storage.write_json("evaluations/run-2/metrics.json", {"accuracy": 0.8})
        resp = client.get("/api/v1/artifacts/evaluations")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["runs"]) == 2

    def test_list_nested_curated_baseline_runs(self, client, storage):
        """Nested curated baseline runs are visible to the UI."""
        storage.write_json(
            "rag_evaluations/curated_baselines/smoke_run/metrics.json",
            {
                "doc_type": "air_canada",
                "evaluation_mode": "rag",
                "metadata": {},
                "generated_at": "2026-05-27T12:00:00",
            },
        )

        resp = client.get("/api/v1/artifacts/evaluations")

        assert resp.status_code == 200
        assert resp.json()["runs"] == [
            {
                "run_id": "smoke_run",
                "metrics_path": "rag_evaluations/curated_baselines/smoke_run/metrics.json",
                "doc_type": "air_canada",
                "evaluation_mode": "rag",
                "created_at": "2026-05-27T12:00:00",
            }
        ]

    def test_get_evaluation_metrics(self, client, storage):
        """Metrics for a specific run are returned."""
        metrics = {
            "accuracy": 0.95,
            "completeness": 0.87,
            "source_miss_summary": {"strict_source_misses": 1, "examples": []},
        }
        storage.write_json("evaluations/run-1/metrics.json", metrics)
        resp = client.get("/api/v1/artifacts/evaluations/run-1/metrics")
        assert resp.status_code == 200
        data = resp.json()
        assert data["accuracy"] == 0.95
        assert data["source_miss_summary"]["strict_source_misses"] == 1

    def test_get_evaluation_metrics_enriches_document_metrics_from_all_responses(self, client, storage):
        """Document metrics are aggregated from the full response file, not one UI page."""
        storage.write_json("evaluations/run-1/metrics.json", {"summary": {"total_questions": 3}})
        storage.write_json(
            "evaluations/run-1/responses.json",
            {
                "individual_results": [
                    {
                        "question_id": "q1",
                        "document_id": "doc-a",
                        "status": "success",
                        "evaluation_scores": {
                            "composite_score": 1.0,
                            "source_document_recall": 1.0,
                            "retrieval_metrics": {"precision_at_8": 0.25, "ndcg_at_8": 0.5},
                        },
                    },
                    {
                        "question_id": "q2",
                        "document_id": "doc-a",
                        "status": "success",
                        "evaluation_scores": {
                            "composite_score": 0.0,
                            "source_document_recall": 0.0,
                            "retrieval_metrics": {"precision_at_8": 0.75, "ndcg_at_8": 1.0},
                        },
                    },
                    {
                        "question_id": "q3",
                        "document_id": "doc-b",
                        "status": "success",
                        "evaluation_scores": {"composite_score": 0.25, "source_document_recall": 0.25},
                    },
                ]
            },
        )

        resp = client.get("/api/v1/artifacts/evaluations/run-1/metrics")

        assert resp.status_code == 200
        documents = resp.json()["document_level_metrics"]["documents"]
        assert set(documents) == {"doc-a", "doc-b"}
        assert documents["doc-a"]["question_count"] == 2
        assert documents["doc-a"]["avg_source_document_recall"] == 0.5
        assert documents["doc-a"]["retrieval_metrics"]["precision_at_8"] == 0.5
        assert documents["doc-a"]["retrieval_metrics"]["ndcg_at_8"] == 0.75

    def test_get_evaluation_metrics_enriches_source_match_diagnostics(self, client, storage, monkeypatch):
        """Source diagnostics are computed for older metrics files and merged into document metrics."""
        expected = "https://www.aircanada.com/ca/en/aco/home/fly/customer-support/cancellation-refund.html"
        alias = "https://www.aircanada.com/ca/en/aco/home/fly/customer-support/refund-services.html"
        missing = "https://www.aircanada.com/ca/en/aco/home/missing.html"
        monkeypatch.setattr(artifacts, "_fetch_corpus_source_ids", lambda: {normalize_source_id(expected)})
        storage.write_json("evaluations/run-1/metrics.json", {"summary": {"total_questions": 2}})
        storage.write_json(
            "evaluations/run-1/responses.json",
            {
                "individual_results": [
                    {
                        "question_id": "q-alias",
                        "document_id": "refunds",
                        "status": "success",
                        "original_question": "How do refunds work?",
                        "expected_sources": [expected],
                        "search_results": [{"rank": 1, "metadata": {"source_url": alias}}],
                        "evaluation_scores": {
                            "composite_score": 1.0,
                            "source_document_recall": 1.0,
                            "retrieval_metrics": {"source_url_recall_at_3": 1.0},
                        },
                    },
                    {
                        "question_id": "q-missing",
                        "document_id": "missing",
                        "status": "success",
                        "original_question": "Where is the page?",
                        "expected_sources": [missing],
                        "search_results": [],
                        "evaluation_scores": {
                            "composite_score": 0.0,
                            "source_document_recall": 0.0,
                            "retrieval_metrics": {"source_url_recall_at_3": 0.0},
                        },
                    },
                ]
            },
        )

        resp = client.get("/api/v1/artifacts/evaluations/run-1/metrics")

        assert resp.status_code == 200
        data = resp.json()
        diagnostics = data["source_match_diagnostics"]
        assert diagnostics["canonical_alias_hits"] == 1
        assert diagnostics["expected_source_missing"] == 1
        assert diagnostics["examples_by_category"]["canonical_alias_hit"][0]["question_id"] == "q-alias"
        documents = data["document_level_metrics"]["documents"]
        assert documents["refunds"]["retrieval_metrics"]["canonical_alias_rate"] == 1.0
        assert documents["missing"]["retrieval_metrics"]["expected_source_missing_rate"] == 1.0

    def test_get_nested_curated_baseline_metrics(self, client, storage):
        """Nested curated baseline metrics resolve by final run id."""
        metrics = {"summary": {"total_questions": 1}}
        storage.write_json("rag_evaluations/curated_baselines/smoke_run/metrics.json", metrics)

        resp = client.get("/api/v1/artifacts/evaluations/smoke_run/metrics")

        assert resp.status_code == 200
        assert resp.json() == metrics

    def test_get_evaluation_responses_paginated(self, client, storage):
        """Responses are paginated correctly."""
        responses = [{"question": f"Q{i}", "score": i * 0.1} for i in range(10)]
        storage.write_json("evaluations/run-1/responses.json", responses)
        resp = client.get("/api/v1/artifacts/evaluations/run-1/responses?limit=3&offset=2")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["responses"]) == 3
        assert data["total"] == 10
        assert data["offset"] == 2

    def test_get_evaluation_responses_filter_by_score(self, client, storage):
        """Responses can be filtered by minimum score."""
        responses = [
            {"question": "Q1", "score": 0.3},
            {"question": "Q2", "score": 0.8},
            {"question": "Q3", "score": 0.9},
        ]
        storage.write_json("evaluations/run-1/responses.json", responses)
        resp = client.get("/api/v1/artifacts/evaluations/run-1/responses?min_score=0.5")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["responses"]) == 2
        assert data["total"] == 2
