"""
Unit tests for QADataLoader with StorageBackend integration.

TDD Cycle 5: Tests that QADataLoader can use StorageBackend for file I/O.
"""

import json
import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../src")))

import pytest

from src.job_platform.storage import LocalStorageBackend
from src.qa_evaluation_pipeline.data_loader import QADataLoader
from src.qa_evaluation_pipeline.datasets import DATASET_SCHEMA_VERSION


@pytest.fixture
def backend(tmp_path):
    """Create a LocalStorageBackend with a temp directory."""
    return LocalStorageBackend(tmp_path)


def _make_qa_json(questions_count=2):
    """Create a sample Q&A JSON structure."""
    return {
        "final_qa_pairs": [
            {
                "question": f"What is question {i}?",
                "answer": f"Answer to question {i} with enough detail.",
                "quality_score": 0.9,
            }
            for i in range(1, questions_count + 1)
        ]
    }


class TestQADataLoaderWithBackend:
    """Test QADataLoader using a StorageBackend."""

    def test_load_qa_data_uses_backend(self, backend):
        """Loads Q&A files written through the backend."""
        # Write sample QA files via backend
        backend.write_json("generated_qa/doc1_qa_pairs_20260101.json", _make_qa_json(2))
        backend.write_json("generated_qa/doc2_qa_pairs_20260101.json", _make_qa_json(3))

        loader = QADataLoader(storage=backend)
        items = loader.load_qa_data("generated_qa")
        assert len(items) == 5  # 2 + 3

    def test_load_qa_data_no_files(self, backend):
        """Returns empty list when no Q&A files exist."""
        loader = QADataLoader(storage=backend)
        items = loader.load_qa_data("empty_dir")
        assert items == []

    def test_backward_compat_no_storage_param(self, tmp_path):
        """QADataLoader() still works with filesystem paths."""
        # Write a Q&A file directly to filesystem
        qa_dir = tmp_path / "generated_qa"
        qa_dir.mkdir()
        qa_file = qa_dir / "doc1_qa_pairs_20260101.json"
        with open(qa_file, "w") as f:
            json.dump(_make_qa_json(2), f)

        loader = QADataLoader()
        items = loader.load_qa_data(str(qa_dir))
        assert len(items) == 2

    def test_load_normalized_dataset_file_from_filesystem(self, tmp_path):
        """Loads normalized evaluation dataset JSON artifacts."""
        dataset_file = tmp_path / "faq_silver_set.json"
        dataset_file.write_text(
            json.dumps(
                {
                    "schema_version": DATASET_SCHEMA_VERSION,
                    "dataset_id": "faq_silver_set",
                    "dataset_source": "manual_curated",
                    "doc_type": "air_canada",
                    "items": [
                        {
                            "question_id": "q1",
                            "document_id": "checked",
                            "question": "What is checked baggage?",
                            "answer": "Checked baggage depends on itinerary.",
                            "expected_sources": ["https://www.aircanada.com/checked.html"],
                            "question_number": 1,
                            "provenance": {"dataset_source": "manual_curated", "dataset_id": "faq_silver_set"},
                            "metadata": {"source_row_number": 2},
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )

        items = QADataLoader().load_qa_data(str(dataset_file), doc_type="air_canada")

        assert len(items) == 1
        assert items[0]["question_id"] == "q1"
        assert items[0]["document_id"] == "checked"
        assert items[0]["expected_sources"] == ["https://www.aircanada.com/checked.html"]
        assert items[0]["dataset_source"] == "manual_curated"
        assert items[0]["provenance"] == {"dataset_source": "manual_curated", "dataset_id": "faq_silver_set"}

    def test_load_normalized_dataset_file_from_backend(self, backend):
        """Loads normalized evaluation dataset JSON through StorageBackend."""
        backend.write_json(
            "evaluation_sets/manual_curated/faq_silver_set.json",
            {
                "schema_version": DATASET_SCHEMA_VERSION,
                "dataset_id": "faq_silver_set",
                "dataset_source": "manual_curated",
                "doc_type": "air_canada",
                "items": [
                    {
                        "question_id": "q1",
                        "document_id": "checked",
                        "question": "What is checked baggage?",
                        "answer": "Checked baggage depends on itinerary.",
                        "expected_sources": ["https://www.aircanada.com/checked.html"],
                    }
                ],
            },
        )

        loader = QADataLoader(storage=backend)
        items = loader.load_qa_data("evaluation_sets/manual_curated/faq_silver_set.json")

        assert len(items) == 1
        assert items[0]["dataset_id"] == "faq_silver_set"

    def test_load_mixed_dataset_preserves_row_provenance(self, backend):
        """Mixed evaluation datasets retain row-level source provenance."""
        backend.write_json(
            "evaluation_sets/mixed/combined_baseline.json",
            {
                "schema_version": DATASET_SCHEMA_VERSION,
                "dataset_id": "combined_baseline",
                "dataset_source": "mixed",
                "doc_type": "air_canada",
                "items": [
                    {
                        "question_id": "q1",
                        "document_id": "checked",
                        "question": "What is checked baggage?",
                        "answer": "Checked baggage depends on itinerary.",
                        "provenance": {"dataset_source": "manual_curated", "dataset_id": "faq_silver_set"},
                    },
                    {
                        "question_id": "q2",
                        "document_id": "refunds",
                        "question": "Where does the refund go?",
                        "answer": "Refunds go to the original payment method.",
                        "provenance": {"dataset_source": "agent_generated", "dataset_id": "multi_doc_probe"},
                    },
                ],
            },
        )

        items = QADataLoader(storage=backend).load_qa_data("evaluation_sets/mixed/combined_baseline.json")

        assert len(items) == 2
        assert items[0]["dataset_source"] == "mixed"
        assert items[0]["provenance"]["dataset_source"] == "manual_curated"
        assert items[1]["provenance"]["dataset_source"] == "agent_generated"


class TestDeduplicatedBankPreference:
    """QADataLoader should prefer deduplicated_qa_bank.json when present."""

    def test_filesystem_prefers_deduplicated_bank(self, tmp_path):
        """When deduplicated_qa_bank.json exists, load it instead of individual files."""
        qa_dir = tmp_path / "generated_qa"
        qa_dir.mkdir()

        # Write source files (should be ignored)
        source_file = qa_dir / "doc1_qa_pairs_20260101.json"
        with open(source_file, "w") as f:
            json.dump(_make_qa_json(2), f)

        # Write deduplicated bank (should be preferred)
        bank_data = {
            "doc_type": "air_canada",
            "qa_pairs": [
                {
                    "question": "Deduped Q?",
                    "answer": "Deduped A with enough detail.",
                    "source_document_id": "source_doc_1",
                    "cluster_id": 0,
                    "cluster_topic": "Test Topic",
                    "quality_score": 0.95,
                }
            ],
        }
        bank_file = qa_dir / "deduplicated_qa_bank.json"
        with open(bank_file, "w") as f:
            json.dump(bank_data, f)

        loader = QADataLoader()
        items = loader.load_qa_data(str(qa_dir), doc_type="air_canada")

        assert len(items) == 1
        assert items[0]["question"] == "Deduped Q?"

    def test_filesystem_falls_back_to_individual_files(self, tmp_path):
        """Without deduplicated bank, loads individual files as usual."""
        qa_dir = tmp_path / "generated_qa"
        qa_dir.mkdir()

        source_file = qa_dir / "doc1_qa_pairs_20260101.json"
        with open(source_file, "w") as f:
            json.dump(_make_qa_json(3), f)

        loader = QADataLoader()
        items = loader.load_qa_data(str(qa_dir))
        assert len(items) == 3

    def test_backend_prefers_deduplicated_bank(self, backend):
        """Storage backend should also prefer deduplicated bank."""
        # Write source file
        backend.write_json("qa/doc1_qa_pairs_20260101.json", _make_qa_json(2))

        # Write deduplicated bank
        bank_data = {
            "doc_type": "air_canada",
            "qa_pairs": [
                {
                    "question": "Deduped Q?",
                    "answer": "Deduped A with enough detail here.",
                    "source_document_id": "source_doc_1",
                    "cluster_id": 0,
                    "cluster_topic": "Test",
                    "quality_score": 0.9,
                }
            ],
        }
        backend.write_json("qa/deduplicated_qa_bank.json", bank_data)

        loader = QADataLoader(storage=backend)
        items = loader.load_qa_data("qa", doc_type="air_canada")

        assert len(items) == 1
        assert items[0]["question"] == "Deduped Q?"

    def test_dedup_bank_preserves_source_metadata(self, tmp_path):
        """Deduplicated bank items should preserve source document metadata."""
        qa_dir = tmp_path / "generated_qa"
        qa_dir.mkdir()

        bank_data = {
            "doc_type": "air_canada",
            "qa_pairs": [
                {
                    "question": "What is the checked baggage allowance?",
                    "answer": "The allowance depends on itinerary, fare brand, and status.",
                    "source_document_id": "baggage_policy",
                    "cluster_id": 0,
                    "cluster_topic": "Baggage",
                    "quality_score": 0.9,
                }
            ],
        }
        bank_file = qa_dir / "deduplicated_qa_bank.json"
        with open(bank_file, "w") as f:
            json.dump(bank_data, f)

        loader = QADataLoader()
        items = loader.load_qa_data(str(qa_dir), doc_type="air_canada")

        assert len(items) == 1
        assert items[0]["document_id"] == "baggage_policy"
        assert items[0]["cluster_topic"] == "Baggage"
