"""Integration coverage for expected-source retrieval scoring."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from src.qa_evaluation_pipeline.datasets import DATASET_SCHEMA_VERSION
from src.qa_evaluation_pipeline.evaluation_orchestrator import EvaluationOrchestrator


@pytest.mark.asyncio
async def test_curated_dataset_expected_sources_drive_retrieval_metrics(tmp_path):
    dataset_path = tmp_path / "faq_silver_set.json"
    expected_url = "https://www.aircanada.com/ca/en/aco/home/refunds.html"
    dataset_path.write_text(
        json.dumps(
            {
                "schema_version": DATASET_SCHEMA_VERSION,
                "dataset_id": "faq_silver_set",
                "dataset_source": "manual_curated",
                "display_name": "FAQ Silver Set",
                "doc_type": "air_canada",
                "created_at": datetime.now(UTC).isoformat(),
                "question_count": 1,
                "items": [
                    {
                        "question_id": "faq_1",
                        "document_id": "refunds",
                        "question": "Where does a refund go?",
                        "answer": "Refunds go to the original form of payment.",
                        "expected_sources": [expected_url],
                        "question_number": 1,
                        "document_type": "air_canada",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    orchestrator = EvaluationOrchestrator(
        "http://localhost:9000/rag/search",
        output_dir=str(tmp_path / "runs"),
        run_id="source-metrics",
        enable_semantic_evaluation=False,
        enable_llm_judge=False,
        enable_retrieval_metrics=True,
    )

    async def fake_query_rag(_question: str):
        return (
            "Refunds are returned to the original form of payment.",
            [
                {
                    "content": "Refund policy chunk",
                    "score": 0.1,
                    "rank": 1,
                    "metadata": {"source_url": expected_url},
                }
            ],
        )

    orchestrator.query_rag = fake_query_rag

    result = await orchestrator.run_full_evaluation(str(dataset_path), batch_size=1)

    assert result["successful_evaluations"] == 1
    response_data = json.loads(Path(result["results_file"]).read_text(encoding="utf-8"))
    row_scores = response_data["individual_results"][0]["evaluation_scores"]
    assert row_scores["source_document_recall"] == 1.0
    assert row_scores["score_completeness_percent"] == 1.0
    assert row_scores["retrieval_metrics"]["source_url_recall_at_3"] == 1.0
    assert row_scores["retrieval_metrics"]["recall_at_3"] == 1.0
    assert result["metrics"]["summary"]["average_score_completeness_percent"] == 1.0
    assert result["metrics"]["retrieval_metrics"]["source_url_recall_at_3"]["mean"] == 1.0


@pytest.mark.asyncio
async def test_curated_dataset_source_misses_are_summarized(tmp_path):
    dataset_path = tmp_path / "faq_silver_set.json"
    expected_url = "https://www.aircanada.com/ca/en/aco/home/refunds.html"
    retrieved_url = "https://www.aircanada.com/ca/en/aco/home/fly/customer-support/refund-services.html"
    dataset_path.write_text(
        json.dumps(
            {
                "schema_version": DATASET_SCHEMA_VERSION,
                "dataset_id": "faq_silver_set",
                "dataset_source": "manual_curated",
                "display_name": "FAQ Silver Set",
                "doc_type": "air_canada",
                "created_at": datetime.now(UTC).isoformat(),
                "question_count": 1,
                "items": [
                    {
                        "question_id": "faq_1",
                        "document_id": "refunds",
                        "question": "Where does a refund go?",
                        "answer": "Refunds go to the original form of payment.",
                        "expected_sources": [expected_url],
                        "question_number": 1,
                        "document_type": "air_canada",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    orchestrator = EvaluationOrchestrator(
        "http://localhost:9000/rag/search",
        output_dir=str(tmp_path / "runs"),
        run_id="source-miss-summary",
        enable_semantic_evaluation=False,
        enable_llm_judge=False,
        enable_retrieval_metrics=True,
    )

    async def fake_query_rag(_question: str):
        return (
            "Refunds are returned to the original form of payment.",
            [
                {
                    "content": "Refund services chunk",
                    "score": 0.1,
                    "rank": 1,
                    "metadata": {"source_url": retrieved_url, "title": "Refund Services"},
                }
            ],
        )

    orchestrator.query_rag = fake_query_rag

    result = await orchestrator.run_full_evaluation(str(dataset_path), batch_size=1)

    assert result["successful_evaluations"] == 1
    source_miss_summary = result["metrics"]["source_miss_summary"]
    assert source_miss_summary["rows_with_expected_sources"] == 1
    assert source_miss_summary["strict_source_misses"] == 1
    assert source_miss_summary["no_source_hits"] == 1
    assert source_miss_summary["examples"][0]["expected_sources"] == [expected_url]
    assert source_miss_summary["examples"][0]["retrieved_sources"] == [
        {"rank": 1, "source_url": retrieved_url, "title": "Refund Services"}
    ]
    assert source_miss_summary["expected_source_misses"] == [
        {
            "source_url": expected_url,
            "miss_count": 1,
            "total_count": 1,
            "miss_rate": 1.0,
            "top_retrieved_sources": [
                {"source_url": retrieved_url, "title": "Refund Services", "count": 1},
            ],
        }
    ]
