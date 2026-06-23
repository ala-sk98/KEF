#!/usr/bin/env python3
"""
Retrieval Metrics Calculator

Implements information retrieval evaluation metrics including Precision@K, Recall@K,
Mean Average Precision (MAP), Mean Reciprocal Rank (MRR), and Normalized
Discounted Cumulative Gain (NDCG) for evaluating RAG search quality.
"""

import logging
import math
import re
from typing import Any

from src.qa_evaluation_pipeline.source_matching import (
    canonicalize_source_ids,
    extract_result_source_ids,
    normalize_source_id,
)

logger = logging.getLogger(__name__)


class RetrievalMetricsCalculator:
    """
    Calculates retrieval-specific metrics for evaluating RAG search performance.

    Implements standard information retrieval metrics based on Weaviate research
    and established IR evaluation practices.
    """

    def __init__(self):
        """Initialize the retrieval metrics calculator."""
        pass

    def calculate_metrics(
        self,
        search_results_or_events: list[Any] | None,
        ground_truth: str,
        k_values: list[int] = [1, 3],
    ) -> dict[str, float]:
        """
        Calculate retrieval metrics from search results or RAG events.

        Args:
        search_results_or_events: Either structured search results or raw events from a RAG query
            ground_truth: Expected correct answer for relevance assessment
            k_values: List of K values for Precision@K and Recall@K calculations

        Returns:
            Dictionary containing calculated retrieval metrics
        """
        try:
            logger.debug(f"Retrieval metrics input type: {type(search_results_or_events)}")
            logger.debug(
                f"Retrieval metrics input length: {len(search_results_or_events) if hasattr(search_results_or_events, '__len__') else 'N/A'}"
            )
            search_results = self._coerce_search_results(search_results_or_events)

            if not search_results:
                logger.warning("No search results found")
                return self._get_empty_metrics(k_values)

            # Assess relevance of each result
            relevance_scores = self._assess_relevance(search_results, ground_truth)

            # Calculate metrics
            metrics = {}

            # Precision@K, Recall@K, and NDCG@K for each K value
            for k in k_values:
                precision_k = self._calculate_precision_at_k(relevance_scores, k)
                recall_k = self._calculate_recall_at_k(relevance_scores, k)
                ndcg_k = self._calculate_ndcg(relevance_scores, k)

                metrics[f"precision_at_{k}"] = precision_k
                metrics[f"recall_at_{k}"] = recall_k
                metrics[f"ndcg_at_{k}"] = ndcg_k

            # Core ranking metrics — AP@K computed per K value
            for k in k_values:
                metrics[f"ap_at_{k}"] = self._calculate_ap(relevance_scores, k)
            metrics["mrr"] = self._calculate_mrr(relevance_scores)

            # Overall retrieval precision (for composite scoring)
            max_k = max(k_values) if k_values else 0
            metrics["retrieval_precision_k"] = metrics.get(f"precision_at_{max_k}", 0.0)

            logger.debug(f"Calculated retrieval metrics: {metrics}")

            return metrics

        except Exception as e:
            logger.error(f"Error calculating retrieval metrics: {e}")
            return self._get_empty_metrics(k_values)

    def calculate_expected_source_metrics(
        self,
        search_results_or_events: list[Any] | None,
        expected_sources: list[str],
        k_values: list[int] = [1, 3],
    ) -> dict[str, float]:
        """Calculate retrieval metrics against expected source URLs.

        Product-team curated datasets usually identify the required Air Canada
        source URL. When that ground truth is available, source recall is the
        retrieval signal we care about most; text-overlap with the expected
        answer is only a fallback for rows without source URLs.
        """
        search_results = self._coerce_search_results(search_results_or_events)
        expected_source_ids = {source_id for source in expected_sources if (source_id := normalize_source_id(source))}
        canonical_expected_source_ids = canonicalize_source_ids(expected_source_ids)
        metrics = {**self._get_empty_metrics(k_values), **self._get_empty_source_metrics(k_values)}
        metrics["expected_source_count"] = float(len(expected_source_ids))

        if not search_results or not expected_source_ids:
            return metrics

        result_source_ids = [self._extract_result_source_ids(result) for result in search_results]
        canonical_result_source_ids = [canonicalize_source_ids(source_ids) for source_ids in result_source_ids]
        exact_relevance_scores = self._first_unique_source_relevance(result_source_ids, expected_source_ids)
        relevance_scores = self._first_unique_source_relevance(
            canonical_result_source_ids, canonical_expected_source_ids
        )

        for k in k_values:
            top_sources = result_source_ids[:k]
            canonical_top_sources = canonical_result_source_ids[:k]
            retrieved_exact_expected = set().union(*(source_ids & expected_source_ids for source_ids in top_sources))
            retrieved_expected = set().union(
                *(source_ids & canonical_expected_source_ids for source_ids in canonical_top_sources)
            )
            retrieved_sources = set().union(*top_sources) if top_sources else set()
            retrieved_canonical_sources = set().union(*canonical_top_sources) if canonical_top_sources else set()

            exact_precision = len(retrieved_exact_expected) / len(retrieved_sources) if retrieved_sources else 0.0
            exact_recall = len(retrieved_exact_expected) / len(expected_source_ids)
            precision = (
                len(retrieved_expected) / len(retrieved_canonical_sources) if retrieved_canonical_sources else 0.0
            )
            recall = len(retrieved_expected) / len(canonical_expected_source_ids)
            ndcg = self._calculate_source_ndcg(relevance_scores, k, len(canonical_expected_source_ids))
            required_term_coverage = self._calculate_required_term_coverage(
                search_results[:k], expected_source_ids
            )

            metrics[f"precision_at_{k}"] = precision
            metrics[f"source_precision_at_{k}"] = precision
            metrics[f"recall_at_{k}"] = recall
            metrics[f"source_url_recall_at_{k}"] = recall
            metrics[f"canonical_source_recall_at_{k}"] = recall
            metrics[f"exact_source_url_recall_at_{k}"] = exact_recall
            metrics[f"exact_source_precision_at_{k}"] = exact_precision
            metrics[f"multi_source_coverage_at_{k}"] = recall
            metrics[f"unique_source_count_at_{k}"] = float(len(retrieved_sources))
            metrics[f"required_term_coverage_at_{k}"] = required_term_coverage
            metrics[f"ap_at_{k}"] = self._calculate_source_ap(
                canonical_result_source_ids, canonical_expected_source_ids, k
            )
            metrics[f"exact_source_ap_at_{k}"] = self._calculate_source_ap(result_source_ids, expected_source_ids, k)
            metrics[f"ndcg_at_{k}"] = ndcg
            metrics[f"exact_source_ndcg_at_{k}"] = self._calculate_source_ndcg(
                exact_relevance_scores, k, len(expected_source_ids)
            )

        metrics["mrr"] = self._calculate_mrr(relevance_scores)
        max_k = max(k_values) if k_values else 0
        metrics["retrieval_precision_k"] = metrics.get(f"precision_at_{max_k}", 0.0)
        return metrics

    @staticmethod
    def _first_unique_source_relevance(
        result_source_ids: list[set[str]],
        expected_source_ids: set[str],
    ) -> list[float]:
        """Mark only the first retrieved instance of each expected source as relevant."""
        seen_expected: set[str] = set()
        relevance_scores: list[float] = []
        for source_ids in result_source_ids:
            newly_found = (source_ids & expected_source_ids) - seen_expected
            relevance_scores.append(1.0 if newly_found else 0.0)
            seen_expected.update(newly_found)
        return relevance_scores

    def _coerce_search_results(self, search_results_or_events: list[Any] | None) -> list[dict]:
        """Normalize structured results and raw RAG events into search result dicts."""
        search_results: list[dict] = []
        if not search_results_or_events:
            return search_results

        if isinstance(search_results_or_events, list) and isinstance(search_results_or_events[0], dict):
            # Check if it is a nested knowledge-result format.
            if "knowledge" in search_results_or_events[0]:
                for item in search_results_or_events:
                    knowledge = item.get("knowledge", {})
                    content = knowledge.get("embedding_text", str(knowledge))
                    score = item.get("cosine_score", item.get("score", 0.0)) or 0.0
                    metadata = knowledge.get("metadata", {})

                    search_results.append(
                        {
                            "content": content,
                            "score": score,
                            "rank": len(search_results) + 1,
                            "metadata": metadata,
                        }
                    )
                logger.debug(f"Converted {len(search_results)} nested knowledge results")
                return search_results

            if "content" in search_results_or_events[0]:
                logger.debug(f"Using {len(search_results_or_events)} pre-structured search results")
                return search_results_or_events

        return self._extract_search_results(search_results_or_events)

    @staticmethod
    def _normalize_source_id(source: Any) -> str:
        """Normalize source URLs so http/https, query strings, and casing do not affect matching."""
        return normalize_source_id(source)

    @classmethod
    def _extract_result_source_ids(cls, result: dict) -> set[str]:
        """Extract canonical source identifiers from a normalized search result."""
        return extract_result_source_ids(result)

    @staticmethod
    def _calculate_source_ap(result_source_ids: list[set[str]], expected_source_ids: set[str], k: int) -> float:
        """Calculate AP@K against unique expected source URLs."""
        if not result_source_ids or not expected_source_ids or k <= 0:
            return 0.0

        seen_expected: set[str] = set()
        precision_sum = 0.0
        for index, source_ids in enumerate(result_source_ids[:k], start=1):
            newly_found = (source_ids & expected_source_ids) - seen_expected
            if newly_found:
                seen_expected.update(newly_found)
                precision_sum += len(seen_expected) / index

        return precision_sum / len(expected_source_ids)

    @staticmethod
    def _calculate_source_ndcg(relevance_scores: list[float], k: int, expected_source_count: int) -> float:
        """Calculate binary NDCG@K for expected source matches."""
        if not relevance_scores or k <= 0 or expected_source_count <= 0:
            return 0.0

        top_k_scores = relevance_scores[:k]
        dcg = sum(score / math.log2(index + 1) for index, score in enumerate(top_k_scores, start=1))
        ideal_hits = min(expected_source_count, k)
        idcg = sum(1.0 / math.log2(index + 1) for index in range(1, ideal_hits + 1))
        return dcg / idcg if idcg else 0.0

    @classmethod
    def _calculate_required_term_coverage(cls, search_results: list[dict], expected_source_ids: set[str]) -> float:
        """Measure how many expected source URL path terms appear in top-k source metadata or content."""
        terms = {
            term
            for source_id in expected_source_ids
            for term in re.split(r"[^a-z0-9]+", source_id.lower())
            if len(term) > 2 and term not in {"com", "www", "html", "htm", "aircanada"}
        }
        if not terms:
            return 0.0

        haystack_parts: list[str] = []
        for result in search_results:
            haystack_parts.append(str(result.get("content") or ""))
            metadata = result.get("metadata") if isinstance(result.get("metadata"), dict) else {}
            haystack_parts.extend(str(value) for value in metadata.values() if value is not None)
            haystack_parts.extend(cls._extract_result_source_ids(result))

        haystack = " ".join(haystack_parts).lower()
        matched = sum(1 for term in terms if term in haystack)
        return matched / len(terms)

    def _extract_search_results(self, raw_events: list[Any]) -> list[dict]:
        """
        Extract search results from raw RAG query events.

        Args:
            raw_events: Raw events from RAG execution

        Returns:
            List of search result dictionaries
        """
        search_results = []

        try:
            for event in raw_events:
                if hasattr(event, "type") and event.type == "function_response":
                    # Try to parse the function response content
                    content = getattr(event, "content", "")

                    if isinstance(content, str):
                        # Try to parse as JSON if it looks like structured data
                        import json

                        try:
                            parsed_content = json.loads(content)
                            if isinstance(parsed_content, dict):
                                # Look for search results in various possible structures
                                results = self._extract_results_from_content(parsed_content)
                                search_results.extend(results)
                        except json.JSONDecodeError:
                            # Content is not JSON, treat as single text result
                            if content.strip():
                                search_results.append(
                                    {
                                        "content": content,
                                        "score": 1.0,  # Default score
                                        "rank": len(search_results) + 1,
                                    }
                                )

                    elif isinstance(content, dict):
                        # Content is already a dictionary
                        results = self._extract_results_from_content(content)
                        search_results.extend(results)

            # Ensure results have proper ranking
            for i, result in enumerate(search_results):
                if "rank" not in result:
                    result["rank"] = i + 1

            logger.debug(f"Extracted {len(search_results)} search results from events")

        except Exception as e:
            logger.error(f"Error extracting search results: {e}")

        return search_results

    def _extract_results_from_content(self, content: dict) -> list[dict]:
        """Extract search results from structured content."""
        results = []

        # Common patterns for search results in RAG responses
        possible_keys = ["results", "documents", "items", "data", "matches"]

        for key in possible_keys:
            if key in content and isinstance(content[key], list):
                for i, item in enumerate(content[key]):
                    if isinstance(item, dict):
                        result = {
                            "content": item.get("content", item.get("text", str(item))),
                            "score": item.get("score", item.get("similarity", 1.0)) or 0.0,
                            "rank": i + 1,
                            "metadata": item.get("metadata", {}),
                        }
                        results.append(result)
                    else:
                        # Item is not a dict, treat as text content
                        result = {"content": str(item), "score": 1.0, "rank": i + 1, "metadata": {}}
                        results.append(result)
                break

        # If no structured results found, treat entire content as single result
        if not results and content:
            results.append({"content": str(content), "score": 1.0, "rank": 1, "metadata": {}})

        return results

    def _assess_relevance(self, search_results: list[dict], ground_truth: str) -> list[float]:
        """
        Assess relevance of search results against ground truth.

        Args:
            search_results: List of search result dictionaries
            ground_truth: Expected correct answer

        Returns:
            List of relevance scores (0.0 to 1.0) for each result
        """
        relevance_scores = []

        # Normalize ground truth for comparison
        ground_truth_normalized = self._normalize_text(ground_truth)
        ground_truth_terms = set(ground_truth_normalized.split())

        for result in search_results:
            content = result.get("content", "")
            content_normalized = self._normalize_text(content)
            content_terms = set(content_normalized.split())

            # Use retriever similarity score if available (primary signal)
            retriever_score = result.get("score", 0.0) or 0.0

            # Calculate text-based relevance as secondary signal
            text_relevance = self._calculate_text_relevance(
                ground_truth_terms, content_terms, ground_truth_normalized, content_normalized
            )

            # Combine retriever score with text relevance.
            if retriever_score > 0.0:
                combined_relevance = (retriever_score * 0.8) + (text_relevance * 0.2)
            else:
                # Fallback to text relevance only
                combined_relevance = text_relevance

            relevance_scores.append(min(1.0, combined_relevance))

            logger.debug(
                "Relevance assessment - retriever: %.3f, text: %.3f, combined: %.3f",
                retriever_score,
                text_relevance,
                combined_relevance,
            )

        return relevance_scores

    def _normalize_text(self, text: str) -> str:
        """Normalize text for comparison."""
        if not text:
            return ""

        import re

        # Convert to lowercase
        normalized = text.lower()

        # Remove punctuation and extra whitespace
        normalized = re.sub(r"[^\w\s]", " ", normalized)
        normalized = re.sub(r"\s+", " ", normalized)

        return normalized.strip()

    def _calculate_text_relevance(
        self, ground_truth_terms: set, content_terms: set, ground_truth_text: str, content_text: str
    ) -> float:
        """Calculate relevance score between ground truth and content."""

        if not ground_truth_terms or not content_terms:
            return 0.0

        # Jaccard similarity (term overlap)
        intersection = len(ground_truth_terms & content_terms)
        union = len(ground_truth_terms | content_terms)
        jaccard_score = intersection / union if union > 0 else 0.0

        # Length-based similarity (penalize very short or very long content)
        length_ratio = min(len(content_text), len(ground_truth_text)) / max(
            len(content_text), len(ground_truth_text), 1
        )
        length_score = length_ratio if length_ratio > 0.1 else 0.1  # Minimum threshold

        # Combined relevance score
        relevance = (jaccard_score * 0.8) + (length_score * 0.2)

        return min(1.0, relevance)

    def _calculate_precision_at_k(self, relevance_scores: list[float], k: int) -> float:
        """Calculate Precision@K metric."""
        if not relevance_scores or k <= 0:
            return 0.0

        # Take top K results
        top_k_scores = relevance_scores[:k]

        # Use a conservative relevance threshold for normalized retriever scores.
        threshold = 0.7
        relevant_count = sum(1 for score in top_k_scores if score >= threshold)

        logger.debug(
            f"Precision@{k}: {relevant_count}/{len(top_k_scores)} docs above {threshold} threshold. Scores: {[f'{s:.3f}' for s in top_k_scores]}"
        )

        return relevant_count / len(top_k_scores)

    def _calculate_recall_at_k(self, relevance_scores: list[float], k: int) -> float:
        """
        Calculate Recall@K metric over the returned result set.

        Note: The denominator is the count of relevant items in the full
        *returned* result set, not the total relevant documents in the entire
        corpus, which is unknown from a single RAG response. This means the
        metric measures "fraction of relevant
        returned results found in top K" and will overestimate true
        corpus-level recall when the retriever omits relevant documents
        from its response.

        Args:
            relevance_scores: Relevance scores for all returned results.
            k: Number of top results to consider.

        Returns:
            Recall@K score (relevant in top-K / total relevant in returned set).
        """
        if not relevance_scores or k <= 0:
            return 0.0

        # Use same threshold as precision (0.7)
        threshold = 0.7
        total_relevant = sum(1 for score in relevance_scores if score >= threshold)

        if total_relevant == 0:
            return 0.0

        # Relevant results in top K
        top_k_scores = relevance_scores[:k]
        relevant_in_k = sum(1 for score in top_k_scores if score >= threshold)

        logger.debug(f"Recall@{k}: {relevant_in_k}/{total_relevant} relevant docs found in top {k}")

        return relevant_in_k / total_relevant

    def _calculate_ap(self, relevance_scores: list[float], k: int) -> float:
        """Calculate Average Precision (AP@K) for a single query."""
        if not relevance_scores or k <= 0:
            return 0.0

        # Take top K results
        top_k_scores = relevance_scores[:k]

        # Calculate average precision
        relevant_count = 0
        precision_sum = 0.0

        threshold = 0.7
        for i, score in enumerate(top_k_scores):
            if score >= threshold:  # Relevant document
                relevant_count += 1
                precision_sum += relevant_count / (i + 1)

        logger.debug(f"AP@{k}: {relevant_count} relevant docs, precision_sum: {precision_sum:.3f}")

        return precision_sum / max(1, relevant_count)

    def _calculate_mrr(self, relevance_scores: list[float]) -> float:
        """Calculate Mean Reciprocal Rank (MRR)."""
        if not relevance_scores:
            return 0.0

        # Find rank of first relevant result
        threshold = 0.7
        for i, score in enumerate(relevance_scores):
            if score >= threshold:  # Relevant threshold
                logger.debug(f"MRR: First relevant doc at rank {i + 1} with score {score:.3f}")
                return 1.0 / (i + 1)

        return 0.0  # No relevant results found

    def _calculate_ndcg(self, relevance_scores: list[float], k: int) -> float:
        """Calculate Normalized Discounted Cumulative Gain (NDCG@K)."""
        if not relevance_scores or k <= 0:
            return 0.0

        # Take top K results
        top_k_scores = relevance_scores[:k]

        # Calculate DCG
        dcg = 0.0
        for i, score in enumerate(top_k_scores):
            if i == 0:
                dcg += score
            else:
                dcg += score / math.log2(i + 1)

        # Calculate IDCG (ideal DCG with perfect ranking)
        ideal_scores = sorted(top_k_scores, reverse=True)
        idcg = 0.0
        for i, score in enumerate(ideal_scores):
            if i == 0:
                idcg += score
            else:
                idcg += score / math.log2(i + 1)

        if idcg == 0:
            return 0.0

        return dcg / idcg

    def _get_empty_metrics(self, k_values: list[int]) -> dict[str, float]:
        """Get empty metrics when calculation fails."""
        metrics = {}

        # Precision@K, Recall@K, and NDCG@K
        for k in k_values:
            metrics[f"precision_at_{k}"] = 0.0
            metrics[f"recall_at_{k}"] = 0.0
            metrics[f"ndcg_at_{k}"] = 0.0

        # Core ranking metrics — AP@K computed per K value
        for k in k_values:
            metrics[f"ap_at_{k}"] = 0.0

        metrics.update(
            {
                "mrr": 0.0,
                "retrieval_precision_k": 0.0,
            }
        )

        return metrics

    def _get_empty_source_metrics(self, k_values: list[int]) -> dict[str, float]:
        """Get empty source-grounded metrics when source URL ground truth is unavailable."""
        metrics = {"expected_source_count": 0.0}
        for k in k_values:
            metrics[f"source_precision_at_{k}"] = 0.0
            metrics[f"source_url_recall_at_{k}"] = 0.0
            metrics[f"canonical_source_recall_at_{k}"] = 0.0
            metrics[f"exact_source_url_recall_at_{k}"] = 0.0
            metrics[f"exact_source_precision_at_{k}"] = 0.0
            metrics[f"multi_source_coverage_at_{k}"] = 0.0
            metrics[f"unique_source_count_at_{k}"] = 0.0
            metrics[f"required_term_coverage_at_{k}"] = 0.0
            metrics[f"exact_source_ap_at_{k}"] = 0.0
            metrics[f"exact_source_ndcg_at_{k}"] = 0.0
        return metrics


# Example usage and testing
def test_retrieval_metrics():
    """Test the retrieval metrics calculator with sample data."""
    calculator = RetrievalMetricsCalculator()

    # Mock search results
    search_results = [
        {"content": "This document explains Air Canada baggage allowance rules", "score": 0.95, "rank": 1},
        {"content": "Checked bag limits depend on itinerary and fare brand", "score": 0.87, "rank": 2},
        {"content": "Unrelated content about weather", "score": 0.45, "rank": 3},
        {"content": "Another Air Canada document with baggage details", "score": 0.78, "rank": 4},
        {"content": "Completely irrelevant text", "score": 0.23, "rank": 5},
    ]

    ground_truth = "Air Canada baggage allowance depends on itinerary and fare brand"

    # Mock events (simplified)
    mock_events = []

    # Calculate relevance scores directly for testing
    relevance_scores = calculator._assess_relevance(search_results, ground_truth)

    print("Testing Retrieval Metrics Calculator:")
    print("=" * 50)
    print(f"Ground Truth: {ground_truth}")
    print(f"Number of search results: {len(search_results)}")
    print()

    print("Relevance Scores:")
    for i, (result, score) in enumerate(zip(search_results, relevance_scores, strict=False)):
        print(f"  Result {i + 1}: {score:.3f} - {result['content'][:50]}...")
    print()

    # Calculate metrics
    k_values = [1, 3]
    metrics = {}

    for k in k_values:
        precision_k = calculator._calculate_precision_at_k(relevance_scores, k)
        recall_k = calculator._calculate_recall_at_k(relevance_scores, k)
        metrics[f"precision_at_{k}"] = precision_k
        metrics[f"recall_at_{k}"] = recall_k

    for k in k_values:
        metrics[f"ap_at_{k}"] = calculator._calculate_ap(relevance_scores, k)
    metrics["mrr"] = calculator._calculate_mrr(relevance_scores)

    print("Calculated Metrics:")
    for metric, value in metrics.items():
        print(f"  {metric}: {value:.3f}")


if __name__ == "__main__":
    test_retrieval_metrics()
