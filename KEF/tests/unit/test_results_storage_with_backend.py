"""
Unit tests for ResultsStorage with StorageBackend integration.

TDD Cycle 4: Tests that ResultsStorage uses StorageBackend for all file I/O.
"""

import json
import os
import sys
from datetime import datetime

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../src")))

import pytest

from src.job_platform.storage import LocalStorageBackend
from src.qa_evaluation_pipeline.results_storage import ResultsStorage


@pytest.fixture
def backend(tmp_path):
    """Create a LocalStorageBackend with a temp directory."""
    return LocalStorageBackend(tmp_path)


@pytest.fixture
def sample_results():
    """Sample evaluation results for testing."""
    return [
        {
            "question_id": "doc1_q1",
            "document_id": "doc1",
            "original_question": "What is this?",
            "ground_truth_answer": "A test document.",
            "rag_answer": "This is a test document.",
            "evaluation_scores": {
                "semantic_similarity": 0.85,
                "llm_judge_accuracy": 0.90,
                "llm_judge_completeness": 0.80,
                "llm_judge_relevance": 0.88,
                "llm_judge_clarity": 0.82,
                "composite_score": 0.85,
            },
            "status": "success",
            "timestamp": datetime.now().isoformat(),
        }
    ]


@pytest.fixture
def sample_metadata():
    """Sample evaluation metadata."""
    return {
        "timestamp": datetime.now().isoformat(),
        "evaluation_model": "gpt-5.5",
        "embedding_model": "text-embedding-004",
    }


class TestResultsStorageWithBackend:
    """Test ResultsStorage using a StorageBackend."""

    def test_save_responses_writes_via_backend(self, backend, sample_results, sample_metadata):
        """save_responses writes responses.json through the backend."""
        storage = ResultsStorage(output_dir="eval_run_1", storage=backend)
        result_path = storage.save_responses(sample_results, sample_metadata)

        assert result_path is not None
        # Verify file exists via backend
        assert backend.file_exists("eval_run_1/responses.json")
        # Verify content
        data = backend.read_json("eval_run_1/responses.json")
        assert "individual_results" in data
        assert len(data["individual_results"]) == 1

    def test_save_metrics_writes_via_backend(self, backend):
        """save_metrics writes metrics.json through the backend."""
        storage = ResultsStorage(output_dir="eval_run_2", storage=backend)
        metrics = {"summary": {"total_questions": 5, "average_composite_score": 0.82}}
        result_path = storage.save_metrics(metrics)

        assert result_path is not None
        assert backend.file_exists("eval_run_2/metrics.json")
        data = backend.read_json("eval_run_2/metrics.json")
        assert data["summary"]["total_questions"] == 5

    def test_load_previous_results_reads_via_backend(self, backend):
        """load_previous_results reads from backend."""
        # Pre-write a responses.json
        responses_data = {
            "evaluation_metadata": {"total_questions_evaluated": 3},
            "individual_results": [{"question_id": "q1"}, {"question_id": "q2"}, {"question_id": "q3"}],
        }
        backend.write_json("eval_run_3/responses.json", responses_data)

        storage = ResultsStorage(output_dir="eval_run_3", storage=backend)
        loaded = storage.load_previous_results()
        assert loaded is not None
        assert len(loaded["individual_results"]) == 3

    def test_load_previous_metrics_reads_via_backend(self, backend):
        """load_previous_metrics reads from backend."""
        metrics_data = {"summary": {"average_composite_score": 0.75}}
        backend.write_json("eval_run_4/metrics.json", metrics_data)

        storage = ResultsStorage(output_dir="eval_run_4", storage=backend)
        loaded = storage.load_previous_metrics()
        assert loaded is not None
        assert loaded["summary"]["average_composite_score"] == 0.75

    def test_load_previous_results_returns_none_when_missing(self, backend):
        """load_previous_results returns None when no file exists."""
        storage = ResultsStorage(output_dir="empty_run", storage=backend)
        assert storage.load_previous_results() is None

    def test_load_previous_metrics_returns_none_when_missing(self, backend):
        """load_previous_metrics returns None when no file exists."""
        storage = ResultsStorage(output_dir="empty_run", storage=backend)
        assert storage.load_previous_metrics() is None

    def test_backward_compat_no_storage_param(self, tmp_path):
        """ResultsStorage(output_dir=path) still works without storage param."""
        output_dir = tmp_path / "compat_test"
        storage = ResultsStorage(output_dir=output_dir)

        metrics = {"summary": {"total_questions": 1}}
        storage.save_metrics(metrics)

        assert (output_dir / "metrics.json").exists()
        with open(output_dir / "metrics.json") as f:
            data = json.load(f)
        assert data["summary"]["total_questions"] == 1
