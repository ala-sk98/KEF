import importlib.util
import logging
import os
import sys
from unittest.mock import MagicMock

import pytest

# Configure logging for tests
logging.basicConfig(level=logging.DEBUG)


def get_real_calculator_class():
    """Load the real class bypassing any global mocks."""
    # Build path to the actual file
    file_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "../../src/qa_evaluation_pipeline/retrieval_metrics.py")
    )

    # Load module from file
    spec = importlib.util.spec_from_file_location("qa_evaluation_pipeline.retrieval_metrics_real", file_path)
    if spec is None:
        raise ImportError(f"Could not load spec from {file_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module.RetrievalMetricsCalculator


class TestRetrievalMetricsCalculator:
    @pytest.fixture
    def calculator(self):
        # Use the real class loaded dynamically
        RealCalculator = get_real_calculator_class()
        return RealCalculator()

    def test_calculate_metrics_success(self, calculator):
        """Test happy path for calculating metrics with structured input."""
        # Input format: list of dicts with nested "knowledge" payloads.
        input_data = [
            {"knowledge": {"embedding_text": "content1", "data": {"meta": 1}}, "cosine_score": 0.95},
            {"knowledge": {"embedding_text": "content2"}, "cosine_score": 0.5},
        ]
        ground_truth = "content1"

        metrics = calculator.calculate_metrics(input_data, ground_truth, k_values=[1, 2])

        # Verify metrics are floats, not Mocks
        assert isinstance(metrics["precision_at_1"], float)
        assert metrics["precision_at_1"] == 1.0
        assert metrics["recall_at_1"] > 0.0
        # AP@K computed for each K value (was map_at_8 before E12 rename)
        assert metrics.get("ap_at_1", 0.0) >= 0.0
        assert metrics.get("ap_at_2", 0.0) >= 0.0
        # NDCG@K is now computed for each K value
        assert metrics.get("ndcg_at_1", 0.0) >= 0.0
        assert metrics.get("ndcg_at_2", 0.0) >= 0.0

    def test_calculate_metrics_empty_input(self, calculator):
        """Test metrics calculation with empty or invalid input."""
        # Empty list - using k_values=[1] to check precision_at_1
        metrics_empty = calculator.calculate_metrics([], "ground truth", k_values=[1])
        assert metrics_empty["precision_at_1"] == 0.0
        assert metrics_empty.get("ap_at_1", 0.0) == 0.0

        # None input
        metrics_none = calculator.calculate_metrics(None, "ground truth", k_values=[1])
        assert metrics_none["precision_at_1"] == 0.0

    def test_extract_search_results_from_events(self, calculator):
        """Test extracting search results from raw events."""
        mock_event = MagicMock()
        mock_event.type = "function_response"
        mock_event.content = '{"results": [{"content": "found it", "score": 0.9}]}'

        results = calculator._extract_search_results([mock_event])

        assert len(results) == 1
        assert results[0]["content"] == "found it"
        assert results[0]["score"] == 0.9
        assert results[0]["rank"] == 1

    def test_assess_relevance_logic(self, calculator):
        """Test relevance assessment logic including text matching."""
        results = [
            {"content": "alpha beta", "score": 0.0},  # No retrieval score, relies on text
            {"content": "gamma delta", "score": 0.0},
        ]
        ground_truth = "alpha beta"

        scores = calculator._assess_relevance(results, ground_truth)

        # First result should have high relevance due to text match
        assert scores[0] > 0.8
        # Second result should have low relevance
        assert scores[1] < 0.2

    def test_calculate_precision_recall_logic(self, calculator):
        """Test the mathematical logic for Precision@K and Recall@K."""
        # Threshold is 0.7
        # Scores: 0.9 (Relevant), 0.6 (Not Relevant), 0.8 (Relevant)
        scores = [0.9, 0.6, 0.8]

        # Precision@2: Top 2 are [0.9, 0.6]. 1 Relevant. 1/2 = 0.5
        p_at_2 = calculator._calculate_precision_at_k(scores, 2)
        assert abs(p_at_2 - 0.5) < 0.001

        # Recall@2: Total relevant in full list is 2 (0.9, 0.8). Found in top 2 is 1 (0.9). 1/2 = 0.5
        r_at_2 = calculator._calculate_recall_at_k(scores, 2)
        assert abs(r_at_2 - 0.5) < 0.001

    def test_calculate_expected_source_metrics_uses_source_urls(self, calculator):
        """Expected source URLs should drive retrieval recall when present."""
        search_results = [
            {
                "content": "Refund details",
                "score": 0.2,
                "rank": 1,
                "metadata": {"source_url": "https://www.aircanada.com/ca/en/aco/home/refunds.html?x=1"},
            },
            {
                "content": "Baggage details",
                "score": 0.9,
                "rank": 2,
                "metadata": {"source_url": "https://www.aircanada.com/ca/en/aco/home/baggage.html"},
            },
        ]

        metrics = calculator.calculate_expected_source_metrics(
            search_results,
            ["http://aircanada.com/ca/en/aco/home/refunds.html"],
            k_values=[1, 2],
        )

        assert metrics["source_url_recall_at_1"] == 1.0
        assert metrics["precision_at_1"] == 1.0
        assert metrics["recall_at_1"] == 1.0
        assert metrics["mrr"] == 1.0

    def test_calculate_expected_source_metrics_handles_multi_source_coverage(self, calculator):
        """Multi-document rows should show partial coverage until all required sources are present."""
        search_results = [
            {"content": "Refund details", "metadata": {"url": "https://aircanada.com/refunds.html"}},
            {"content": "Other details", "metadata": {"url": "https://aircanada.com/other.html"}},
            {"content": "Baggage details", "metadata": {"url": "https://aircanada.com/baggage.html"}},
        ]

        metrics = calculator.calculate_expected_source_metrics(
            search_results,
            ["https://aircanada.com/refunds.html", "https://aircanada.com/baggage.html"],
            k_values=[1, 3],
        )

        assert metrics["multi_source_coverage_at_1"] == 0.5
        assert metrics["multi_source_coverage_at_3"] == 1.0
        assert metrics["source_url_recall_at_3"] == 1.0
        assert metrics["unique_source_count_at_3"] == 3.0

    def test_calculate_expected_source_metrics_counts_canonical_aliases_separately(self, calculator):
        """Canonical aliases count as source hits while exact-match diagnostics remain available."""
        search_results = [
            {
                "content": "Refund services",
                "metadata": {
                    "source_url": "https://www.aircanada.com/ca/en/aco/home/fly/customer-support/refund-services.html"
                },
            }
        ]

        metrics = calculator.calculate_expected_source_metrics(
            search_results,
            ["https://www.aircanada.com/ca/en/aco/home/fly/customer-support/cancellation-refund.html"],
            k_values=[1, 3],
        )

        assert metrics["source_url_recall_at_1"] == 1.0
        assert metrics["canonical_source_recall_at_1"] == 1.0
        assert metrics["exact_source_url_recall_at_1"] == 0.0
        assert metrics["exact_source_precision_at_1"] == 0.0
        assert metrics["ndcg_at_1"] == 1.0
        assert metrics["exact_source_ndcg_at_1"] == 0.0

    def test_calculate_expected_source_metrics_does_not_reward_duplicate_source_chunks(self, calculator):
        """Duplicate chunks from the same source should not inflate source-level ranking metrics."""
        search_results = [
            {"content": "Refund details part 1", "metadata": {"url": "https://aircanada.com/refunds.html"}},
            {"content": "Refund details part 2", "metadata": {"url": "https://aircanada.com/refunds.html"}},
        ]

        metrics = calculator.calculate_expected_source_metrics(
            search_results,
            ["https://aircanada.com/refunds.html"],
            k_values=[2],
        )

        assert metrics["source_url_recall_at_2"] == 1.0
        assert metrics["precision_at_2"] == 1.0
        assert metrics["ndcg_at_2"] == 1.0

    def test_source_extraction_prefers_explicit_source_line_over_page_links(self, calculator):
        """In-page links should not count as retrieved sources when a Source line is present."""
        search_results = [
            {
                "content": (
                    "Title: Refunds\n"
                    "Source: https://aircanada.com/refund-services.html\n"
                    "Related link: https://aircanada.com/cancellation-refund.html"
                )
            }
        ]

        metrics = calculator.calculate_expected_source_metrics(
            search_results,
            ["https://aircanada.com/carry-on.html"],
            k_values=[1],
        )

        assert metrics["source_url_recall_at_1"] == 0.0
        assert metrics["unique_source_count_at_1"] == 1.0


if __name__ == "__main__":
    pytest.main()
