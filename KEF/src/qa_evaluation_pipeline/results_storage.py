#!/usr/bin/env python3
"""
Results Storage and Metrics Calculation

Handles saving evaluation results, calculating aggregate metrics, and generating
comprehensive performance reports according to the design specification.
"""

from __future__ import annotations

import json
import logging
import math
import statistics
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from src.qa_evaluation_pipeline.retrieval_metrics import RetrievalMetricsCalculator
from src.qa_evaluation_pipeline.document_metrics import calculate_document_level_metrics
from src.utils.models import BatchEvaluationResultModel

if TYPE_CHECKING:
    from src.job_platform.storage import StorageBackend

# LLM judge score keys used for legacy partial-failure detection.
_JUDGE_SCORE_KEYS = (
    "llm_judge_accuracy",
    "llm_judge_completeness",
    "llm_judge_relevance",
    "llm_judge_clarity",
)

logger = logging.getLogger(__name__)

_EMPTY_STATS: dict = {
    "mean": 0.0,
    "median": 0.0,
    "std": 0.0,
    "min": 0.0,
    "max": 0.0,
    "count": 0,
    "ci_lower": 0.0,
    "ci_upper": 0.0,
}


def _compute_stats(values: list[float]) -> dict:
    """Compute descriptive statistics with confidence interval for a list of values."""
    if not values:
        return dict(_EMPTY_STATS)
    ci_lower, ci_upper = _confidence_interval(values)
    return {
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "std": statistics.stdev(values) if len(values) > 1 else 0.0,
        "min": min(values),
        "max": max(values),
        "count": len(values),
        "ci_lower": ci_lower,
        "ci_upper": ci_upper,
    }


def _confidence_interval(values: list[float], confidence: float = 0.95) -> tuple[float, float]:
    """Calculate a confidence interval for the given values using the t-distribution.

    Uses t-distribution for small samples (n < 30) and normal approximation
    for large samples.

    Args:
        values: Sample values.
        confidence: Confidence level (default 0.95 for 95% CI).

    Returns:
        Tuple of (lower, upper) bounds. Returns (0.0, 0.0) for empty input
        and (value, value) for a single-element input.
    """
    if not values:
        return (0.0, 0.0)
    n = len(values)
    if n == 1:
        return (values[0], values[0])
    from scipy import stats as sp_stats

    mean = statistics.mean(values)
    se = statistics.stdev(values) / math.sqrt(n)
    if n < 30:
        t_crit = sp_stats.t.ppf((1 + confidence) / 2, n - 1)
    else:
        t_crit = sp_stats.norm.ppf((1 + confidence) / 2)
    margin = t_crit * se
    return (mean - margin, mean + margin)


# Score components used for per-category and per-component analysis.
_SCORE_COMPONENTS = [
    "groundedness_score",
    "answer_quality_score",
    "groundedness_normalized",
    "answer_quality_normalized",
    "semantic_similarity",
    "llm_judge_accuracy",
    "llm_judge_completeness",
    "llm_judge_relevance",
    "llm_judge_clarity",
    "composite_score",
    "source_document_recall",
]

_SOURCE_MISS_SAMPLE_LIMIT = 25
_SOURCE_MISS_RETRIEVED_SOURCE_LIMIT = 8
_SOURCE_MISS_PATTERN_LIMIT = 10
_SOURCE_MISS_PATTERN_RETRIEVED_LIMIT = 5


class ResultsStorage:
    """
    Manages storage of evaluation results and calculation of aggregate metrics.

    Implements the output format specified in the design document with
    individual results and comprehensive metrics calculation.

    Supports an optional StorageBackend for file I/O abstraction.
    When no backend is provided, falls back to direct filesystem access
    for backward compatibility.
    """

    def __init__(self, output_dir: Path | str, storage: StorageBackend | None = None) -> None:
        """
        Initialize the results storage manager.

        Args:
            output_dir: Directory to save evaluation results. When storage is provided,
                       this is a relative prefix within the backend.
            storage: Optional StorageBackend for file I/O. If None, uses local filesystem.
        """
        if storage is not None:
            self._storage = storage
            self._rel_prefix = str(output_dir)
            self.output_dir = Path(output_dir)
        else:
            from src.job_platform.storage import LocalStorageBackend

            self.output_dir = Path(output_dir)
            self._storage = LocalStorageBackend(base_dir=self.output_dir)
            self._rel_prefix = ""
            # Ensure dir exists for backward compat
            self.output_dir.mkdir(parents=True, exist_ok=True)

        # Define output file paths (relative to prefix)
        prefix = f"{self._rel_prefix}/" if self._rel_prefix else ""
        self._responses_path = f"{prefix}responses.json"
        self._metrics_path = f"{prefix}metrics.json"

        # Keep legacy attributes for any direct callers
        self.responses_file = self.output_dir / "responses.json"
        self.metrics_file = self.output_dir / "metrics.json"

        logger.info(f"Results storage initialized: {self.output_dir}")

    def save_responses(self, evaluation_results: list[dict], metadata: dict) -> Path:
        """
        Save individual evaluation results to responses.json file.

        Args:
            evaluation_results: List of individual evaluation result dictionaries
            metadata: Evaluation metadata (timestamp, model info, etc.)

        Returns:
            Path to the saved responses file
        """
        try:
            # Prepare responses data structure
            responses_data = {
                "evaluation_metadata": {
                    "timestamp": metadata.get("timestamp", datetime.now().isoformat()),
                    "total_questions_evaluated": len(evaluation_results),
                    "evaluation_model": metadata.get("evaluation_model", "unknown"),
                    "embedding_model": metadata.get("embedding_model", "unknown"),
                    "rag_endpoint": metadata.get("rag_endpoint", "unknown"),
                    "successful_evaluations": sum(1 for r in evaluation_results if r.get("status") == "success"),
                    "failed_evaluations": sum(1 for r in evaluation_results if r.get("status") == "error"),
                },
                "individual_results": evaluation_results,
                # Reproducibility fields (populated by orchestrator.get_run_metadata).
                # Top-level on BatchEvaluationResultModel so they survive a Pydantic
                # round-trip and are queryable without descending into a dict blob.
                "llm_judge_model_name": metadata.get("llm_judge_model_name"),
                "llm_judge_model_version": metadata.get("llm_judge_model_version"),
                "prompt_hash": metadata.get("prompt_hash"),
                "config_snapshot": metadata.get("config_snapshot"),
            }
            # Checking Pydantic validation for response_data, not breaking the flow, will show as warning
            try:
                BatchEvaluationResultModel.model_validate(responses_data)
            except Exception as e:
                logger.warning(f"Pydantic Validation Failed {e}")

            # Save via storage backend
            result_path = self._storage.write_json(self._responses_path, responses_data)

            logger.info(f"Saved {len(evaluation_results)} evaluation results to {result_path}")

            return Path(result_path)

        except Exception as e:
            logger.error(f"Error saving responses: {e}")
            raise

    def save_metrics(self, metrics: dict) -> Path:
        """
        Save aggregate metrics to metrics.json file.

        Args:
            metrics: Dictionary containing calculated aggregate metrics

        Returns:
            Path to the saved metrics file
        """
        try:
            # Add timestamp to metrics
            metrics["generated_at"] = datetime.now().isoformat()

            # Save via storage backend
            result_path = self._storage.write_json(self._metrics_path, metrics)

            logger.info(f"Saved aggregate metrics to {result_path}")

            return Path(result_path)

        except Exception as e:
            logger.error(f"Error saving metrics: {e}")
            raise

    def calculate_aggregate_metrics(self, evaluation_results: list[dict]) -> dict:
        """
        Calculate comprehensive aggregate metrics from evaluation results.

        Only includes results where ALL evaluation steps succeeded to avoid
        skewing metrics with partial failures that have 0.0 scores.

        Args:
            evaluation_results: List of individual evaluation results

        Returns:
            Dictionary containing aggregate metrics
        """
        try:
            # Filter for COMPLETE successes only - all steps must have succeeded
            # This excludes partial failures that would skew metrics with 0.0 scores
            complete_success_results = []
            partial_failure_results = []
            complete_failure_results = []

            for result in evaluation_results:
                if result.get("status") == "success":
                    # Check if this is a complete success (all steps succeeded) or partial failure
                    if "step_results" in result:
                        # New format with step tracking
                        # "skipped" steps are acceptable (e.g., source_document_recall for API evals)
                        all_steps_succeeded = all(
                            step.get("status") in ("success", "skipped") for step in result["step_results"].values()
                        )
                        if all_steps_succeeded:
                            complete_success_results.append(result)
                        else:
                            partial_failure_results.append(result)
                    else:
                        # Legacy format - no step_results available
                        # Detect judge failure: all LLM judge scores are None/missing
                        # while semantic similarity is present (numeric).
                        # This indicates the judge step failed, not a genuinely bad answer.
                        scores = result.get("evaluation_scores", {})
                        all_judge_none = all(scores.get(k) is None for k in _JUDGE_SCORE_KEYS)
                        semantic_present = isinstance(scores.get("semantic_similarity"), int | float)

                        if all_judge_none and semantic_present:
                            # Judge failed but semantic succeeded -> partial failure
                            partial_failure_results.append(result)
                        else:
                            # Either all scores are numeric (genuinely bad answer),
                            # or no semantic either (complete failure handled above).
                            complete_success_results.append(result)
                else:
                    # status == 'error' - complete failure
                    complete_failure_results.append(result)

            logger.info(
                f"Metrics calculation: {len(complete_success_results)} complete successes, "
                f"{len(partial_failure_results)} partial failures, "
                f"{len(complete_failure_results)} complete failures"
            )

            if not complete_success_results:
                logger.warning("No complete successful evaluations to calculate metrics from")
                return self._get_empty_metrics(
                    len(evaluation_results),
                    len(partial_failure_results),
                    len(complete_failure_results),
                )

            # Calculate summary metrics using only complete successes
            summary = self._calculate_summary_metrics(
                evaluation_results,
                complete_success_results,
                len(partial_failure_results),
                len(complete_failure_results),
            )

            # Calculate retrieval metrics using only complete successes
            retrieval_metrics = self._calculate_retrieval_metrics(complete_success_results)

            # Calculate component score statistics using only complete successes
            component_scores = self._calculate_component_scores(complete_success_results)

            # Calculate error analysis including partial failures
            error_analysis = self._calculate_error_analysis(evaluation_results, partial_failure_results)

            # Calculate per-category breakdowns
            category_metrics = self._calculate_category_metrics(complete_success_results)

            # Combine all metrics
            aggregate_metrics = {
                "summary": summary,
                "retrieval_metrics": retrieval_metrics,
                "source_miss_summary": self._calculate_source_miss_summary(complete_success_results),
                "component_scores": component_scores,
                "error_analysis": error_analysis,
                "score_distribution": self._calculate_score_distribution(complete_success_results),
                "document_level_metrics": self._calculate_document_level_metrics(complete_success_results),
                "step_failure_analysis": self._calculate_step_failure_analysis(evaluation_results),
                "category_metrics": category_metrics,
            }

            logger.info(
                f"Calculated aggregate metrics for {len(evaluation_results)} total evaluations "
                f"({len(complete_success_results)} complete successes used for scoring)"
            )

            return aggregate_metrics

        except Exception as e:
            logger.error(f"Error calculating aggregate metrics: {e}")
            return self._get_empty_metrics(len(evaluation_results), 0, 0)

    def _calculate_summary_metrics(
        self,
        all_results: list[dict],
        successful_results: list[dict],
        partial_failures: int,
        complete_failures: int,
    ) -> dict:
        """Calculate summary-level metrics."""

        # Extract composite scores. Drop ``None`` rather than coercing to 0.0;
        # a missing composite is "no signal," not "zero signal."
        composite_scores = [
            s for r in successful_results if (s := r.get("evaluation_scores", {}).get("composite_score")) is not None
        ]

        # Composite score over fully-scored rows only (score_completeness == 1.0).
        # Compared against the all-rows mean above so consumers can spot when
        # partial-failure rows are silently depressing the headline number.
        # Same None-drop rule as above.
        fully_scored = [
            s
            for r in successful_results
            if r.get("evaluation_scores", {}).get("score_completeness_percent") == 1.0
            and (s := r.get("evaluation_scores", {}).get("composite_score")) is not None
        ]

        # Mean of score_completeness_percent across all successful rows.
        completeness_values = [
            float(c)
            for r in successful_results
            if isinstance((c := r.get("evaluation_scores", {}).get("score_completeness_percent")), int | float)
        ]

        if not composite_scores:
            empty: dict[str, Any] = {
                "total_questions": len(all_results),
                "successfully_evaluated": 0,
                "failed_evaluations": len(all_results),
                "partial_failures": partial_failures,
                "complete_failures": complete_failures,
                "average_composite_score": 0.0,
                "average_composite_score_fully_scored": 0.0,
                "fully_scored_count": 0,
                "average_score_completeness_percent": 0.0,
                "pass_rate_threshold_0_7": 0.0,
                "pass_rate_threshold_0_8": 0.0,
                "pass_rate_threshold_0_9": 0.0,
            }
            return empty

        # Calculate pass rates for different thresholds
        n = len(composite_scores)
        pass_rate_0_7 = sum(1 for s in composite_scores if s >= 0.7) / n
        pass_rate_0_8 = sum(1 for s in composite_scores if s >= 0.8) / n
        pass_rate_0_9 = sum(1 for s in composite_scores if s >= 0.9) / n

        ci_lower, ci_upper = _confidence_interval(composite_scores)

        return {
            "total_questions": len(all_results),
            "successfully_evaluated": len(successful_results),
            "failed_evaluations": len(all_results) - len(successful_results),
            "partial_failures": partial_failures,
            "complete_failures": complete_failures,
            "average_composite_score": statistics.mean(composite_scores),
            # Mean over rows where every component scored (score_completeness == 1.0).
            # Pair this with the all-rows mean above to spot whether partial
            # failures are dragging the headline number.
            "average_composite_score_fully_scored": (statistics.mean(fully_scored) if fully_scored else 0.0),
            "fully_scored_count": len(fully_scored),
            "average_score_completeness_percent": (
                statistics.mean(completeness_values) if completeness_values else 0.0
            ),
            "median_composite_score": statistics.median(composite_scores),
            "std_composite_score": statistics.stdev(composite_scores) if len(composite_scores) > 1 else 0.0,
            "min_composite_score": min(composite_scores),
            "max_composite_score": max(composite_scores),
            "ci_lower_composite_score": ci_lower,
            "ci_upper_composite_score": ci_upper,
            "pass_rate_threshold_0_7": pass_rate_0_7,
            "pass_rate_threshold_0_8": pass_rate_0_8,
            "pass_rate_threshold_0_9": pass_rate_0_9,
        }

    def _calculate_retrieval_metrics(self, successful_results: list[dict]) -> dict:
        """Calculate aggregate retrieval metrics."""

        retrieval_metrics: dict[str, list[float]] = {
            "ap_at_1": [],
            "ap_at_3": [],
            "ap_at_4": [],
            "ap_at_8": [],
            "mrr": [],
            "precision_at_1": [],
            "precision_at_3": [],
            "precision_at_4": [],
            "precision_at_8": [],
            "retrieval_precision_k": [],
            "recall_at_1": [],
            "recall_at_3": [],
            "recall_at_4": [],
            "recall_at_8": [],
            "ndcg_at_1": [],
            "ndcg_at_3": [],
            "ndcg_at_4": [],
            "ndcg_at_8": [],
            "source_precision_at_1": [],
            "source_precision_at_3": [],
            "source_precision_at_4": [],
            "source_precision_at_8": [],
            "source_url_recall_at_1": [],
            "source_url_recall_at_3": [],
            "source_url_recall_at_4": [],
            "source_url_recall_at_8": [],
            "canonical_source_recall_at_1": [],
            "canonical_source_recall_at_3": [],
            "exact_source_url_recall_at_1": [],
            "exact_source_url_recall_at_3": [],
            "exact_source_precision_at_1": [],
            "exact_source_precision_at_3": [],
            "exact_source_ap_at_1": [],
            "exact_source_ap_at_3": [],
            "exact_source_ndcg_at_1": [],
            "exact_source_ndcg_at_3": [],
            "multi_source_coverage_at_1": [],
            "multi_source_coverage_at_3": [],
            "multi_source_coverage_at_4": [],
            "multi_source_coverage_at_8": [],
            "unique_source_count_at_1": [],
            "unique_source_count_at_3": [],
            "unique_source_count_at_4": [],
            "unique_source_count_at_8": [],
            "required_term_coverage_at_1": [],
            "required_term_coverage_at_3": [],
            "required_term_coverage_at_4": [],
            "required_term_coverage_at_8": [],
            "expected_source_count": [],
        }

        # Collect retrieval metrics from all results
        for result in successful_results:
            eval_scores = result.get("evaluation_scores", {})
            retrieval_data = eval_scores.get("retrieval_metrics", {})

            for metric_name in retrieval_metrics.keys():
                if metric_name in retrieval_data:
                    value = retrieval_data[metric_name]
                    if isinstance(value, int | float):
                        retrieval_metrics[metric_name].append(float(value))

        return {name: _compute_stats(values) for name, values in retrieval_metrics.items()}

    def _calculate_source_miss_summary(self, successful_results: list[dict]) -> dict[str, Any]:
        """Summarize rows where expected source URLs were not fully retrieved."""
        rows_with_expected_sources = 0
        full_source_hits = 0
        partial_source_hits = 0
        no_source_hits = 0
        examples: list[dict[str, Any]] = []
        expected_source_totals: Counter[str] = Counter()
        expected_source_misses: Counter[str] = Counter()
        expected_source_display: dict[str, str] = {}
        retrieved_source_counts_by_expected: dict[str, Counter[str]] = {}
        retrieved_source_titles: dict[str, str | None] = {}

        for result in successful_results:
            expected_sources = self._extract_expected_sources(result)
            if not expected_sources:
                continue

            rows_with_expected_sources += 1
            unique_expected_sources = self._unique_expected_sources(expected_sources)
            for source_id, source in unique_expected_sources.items():
                expected_source_totals[source_id] += 1
                expected_source_display.setdefault(source_id, source)

            retrieved_sources = self._extract_retrieved_sources(result)
            source_recall = self._extract_source_recall(result)
            retrieved_source_ids = self._extract_retrieved_source_ids(result)
            if source_recall >= 1.0:
                full_source_hits += 1
                continue
            if source_recall > 0.0:
                partial_source_hits += 1
            else:
                no_source_hits += 1

            missing_source_ids = [source_id for source_id in unique_expected_sources if source_id not in retrieved_source_ids]
            for source_id in missing_source_ids:
                expected_source_misses[source_id] += 1
                retrieved_counts = retrieved_source_counts_by_expected.setdefault(source_id, Counter())
                for retrieved_source in retrieved_sources:
                    retrieved_url = retrieved_source.get("source_url")
                    if not isinstance(retrieved_url, str) or not retrieved_url.strip():
                        continue
                    retrieved_counts[retrieved_url] += 1
                    retrieved_source_titles.setdefault(retrieved_url, retrieved_source.get("title"))

            if len(examples) < _SOURCE_MISS_SAMPLE_LIMIT:
                examples.append(
                    {
                        "question_id": result.get("question_id", "unknown"),
                        "document_id": result.get("document_id", "unknown"),
                        "question": result.get("original_question", ""),
                        "expected_sources": expected_sources,
                        "retrieved_sources": retrieved_sources,
                        "source_document_recall": source_recall,
                    }
                )

        strict_source_misses = partial_source_hits + no_source_hits
        return {
            "rows_with_expected_sources": rows_with_expected_sources,
            "full_source_hits": full_source_hits,
            "partial_source_hits": partial_source_hits,
            "no_source_hits": no_source_hits,
            "strict_source_misses": strict_source_misses,
            "strict_source_miss_rate": (
                strict_source_misses / rows_with_expected_sources if rows_with_expected_sources else 0.0
            ),
            "sample_limit": _SOURCE_MISS_SAMPLE_LIMIT,
            "expected_source_misses": self._build_expected_source_misses(
                expected_source_totals,
                expected_source_misses,
                expected_source_display,
                retrieved_source_counts_by_expected,
                retrieved_source_titles,
            ),
            "examples": examples,
        }

    @staticmethod
    def _unique_expected_sources(expected_sources: list[str]) -> dict[str, str]:
        unique_sources: dict[str, str] = {}
        for source in expected_sources:
            source_id = RetrievalMetricsCalculator._normalize_source_id(source)
            if source_id:
                unique_sources.setdefault(source_id, source)
        return unique_sources

    @staticmethod
    def _build_expected_source_misses(
        expected_source_totals: Counter[str],
        expected_source_misses: Counter[str],
        expected_source_display: dict[str, str],
        retrieved_source_counts_by_expected: dict[str, Counter[str]],
        retrieved_source_titles: dict[str, str | None],
    ) -> list[dict[str, Any]]:
        miss_items = sorted(expected_source_misses.items(), key=lambda item: (-item[1], expected_source_display[item[0]]))
        patterns: list[dict[str, Any]] = []
        for source_id, miss_count in miss_items[:_SOURCE_MISS_PATTERN_LIMIT]:
            total_count = expected_source_totals[source_id]
            retrieved_counts = retrieved_source_counts_by_expected.get(source_id, Counter())
            patterns.append(
                {
                    "source_url": expected_source_display[source_id],
                    "miss_count": miss_count,
                    "total_count": total_count,
                    "miss_rate": miss_count / total_count if total_count else 0.0,
                    "top_retrieved_sources": [
                        {
                            "source_url": retrieved_url,
                            "title": retrieved_source_titles.get(retrieved_url),
                            "count": count,
                        }
                        for retrieved_url, count in retrieved_counts.most_common(_SOURCE_MISS_PATTERN_RETRIEVED_LIMIT)
                    ],
                }
            )
        return patterns

    @staticmethod
    def _extract_expected_sources(result: dict[str, Any]) -> list[str]:
        expected_sources = result.get("expected_sources")
        if not isinstance(expected_sources, list):
            return []
        return [source for source in expected_sources if isinstance(source, str) and source.strip()]

    @staticmethod
    def _extract_source_recall(result: dict[str, Any]) -> float:
        scores = result.get("evaluation_scores", {})
        source_recall = scores.get("source_document_recall")
        if isinstance(source_recall, int | float):
            return float(source_recall)

        retrieval_metrics = scores.get("retrieval_metrics", {})
        if isinstance(retrieval_metrics, dict):
            for key in ("source_url_recall_at_3", "recall_at_3", "source_url_recall_at_8", "recall_at_8"):
                recall = retrieval_metrics.get(key)
                if isinstance(recall, int | float):
                    return float(recall)
        return 0.0

    @staticmethod
    def _extract_retrieved_source_ids(result: dict[str, Any]) -> set[str]:
        search_results = result.get("search_results")
        if not isinstance(search_results, list):
            return set()
        source_ids: set[str] = set()
        for search_result in search_results:
            if isinstance(search_result, dict):
                source_ids.update(RetrievalMetricsCalculator._extract_result_source_ids(search_result))
        return source_ids

    @classmethod
    def _extract_retrieved_sources(cls, result: dict[str, Any]) -> list[dict[str, Any]]:
        search_results = result.get("search_results")
        if not isinstance(search_results, list):
            return []

        retrieved_sources: list[dict[str, Any]] = []
        seen_sources: set[str] = set()
        for index, search_result in enumerate(search_results, start=1):
            if not isinstance(search_result, dict):
                continue
            source_url = cls._string_from_result(
                search_result,
                [
                    "source_url",
                    "url",
                    "source",
                    "uri",
                    "href",
                    "canonical_url",
                    "page_url",
                    "document_url",
                ],
            )
            title = cls._string_from_result(search_result, ["title", "document_title", "name"])
            if not source_url or source_url in seen_sources:
                continue
            seen_sources.add(source_url)
            rank = search_result.get("rank")
            retrieved_sources.append(
                {
                    "rank": rank if isinstance(rank, int | float) else index,
                    "source_url": source_url,
                    "title": title,
                }
            )
            if len(retrieved_sources) >= _SOURCE_MISS_RETRIEVED_SOURCE_LIMIT:
                break
        return retrieved_sources

    @staticmethod
    def _string_from_result(result: dict[str, Any], keys: list[str]) -> str | None:
        metadata = result.get("metadata") if isinstance(result.get("metadata"), dict) else {}
        for container in (result, metadata):
            for key in keys:
                value = container.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
        return None

    def _calculate_component_scores(self, successful_results: list[dict]) -> dict:
        """Calculate statistics for individual evaluation components."""
        component_stats = {}
        for component in _SCORE_COMPONENTS:
            scores = [
                float(s)
                for r in successful_results
                if (s := r.get("evaluation_scores", {}).get(component)) is not None and isinstance(s, int | float)
            ]
            component_stats[component] = _compute_stats(scores)
        return component_stats

    def _calculate_error_analysis(self, all_results: list[dict], partial_failure_results: list[dict]) -> dict:
        """Calculate error analysis metrics."""

        error_counts = {
            "no_results_found": 0,
            "low_quality_results": 0,
            "processing_failures": 0,
            "total_errors": 0,
        }

        error_details = []

        for result in all_results:
            if result.get("status") == "error":
                error_counts["total_errors"] += 1

                error_msg = result.get("error_message", "").lower()

                if "no valid RAG response" in error_msg or "no results" in error_msg:
                    error_counts["no_results_found"] += 1
                elif "processing" in error_msg or "failed" in error_msg:
                    error_counts["processing_failures"] += 1

                error_details.append(
                    {
                        "question_id": result.get("question_id", "unknown"),
                        "document_id": result.get("document_id", "unknown"),
                        "error_message": result.get("error_message", "unknown"),
                        "timestamp": result.get("timestamp", "unknown"),
                    }
                )

            elif result.get("status") == "success":
                # Check for low quality results
                composite_score = result.get("evaluation_scores", {}).get("composite_score", 0.0)
                if composite_score < 0.5:
                    error_counts["low_quality_results"] += 1

        return {
            **error_counts,
            "error_rate": error_counts["total_errors"] / len(all_results) if all_results else 0.0,
            "error_details": error_details[:10],
            "total_partial_failures": len(partial_failure_results),
            "partial_failure_details": [
                {
                    "question_id": r.get("question_id", "unknown"),
                    "document_id": r.get("document_id", "unknown"),
                    "error_message": r.get("error_message", "unknown"),
                    "timestamp": r.get("timestamp", "unknown"),
                }
                for r in partial_failure_results
            ],
        }

    def _calculate_score_distribution(self, successful_results: list[dict]) -> dict:
        """Calculate score distribution statistics."""
        # Drop None composites; see ``_calculate_summary_metrics`` for the rationale.
        composite_scores = [
            s for r in successful_results if (s := r.get("evaluation_scores", {}).get("composite_score")) is not None
        ]
        if not composite_scores:
            return {"bins": [], "counts": []}

        bins = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
        counts = [0] * (len(bins) - 1)
        for score in composite_scores:
            idx = min(int(score * 10), len(counts) - 1)
            counts[idx] += 1

        n = len(composite_scores)
        return {
            "bins": [f"{bins[i]:.1f}-{bins[i + 1]:.1f}" for i in range(len(bins) - 1)],
            "counts": counts,
            "percentages": [c / n * 100 for c in counts],
        }

    def _calculate_document_level_metrics(self, successful_results: list[dict]) -> dict:
        """Calculate metrics aggregated by document."""
        return calculate_document_level_metrics(successful_results)

    def _calculate_step_failure_analysis(self, evaluation_results: list[dict]) -> dict:
        """Calculate step failure analysis metrics."""
        counts: Counter[str] = Counter()
        for result in evaluation_results:
            for step_name, step_result in result.get("step_results", {}).items():
                if step_result.get("status") == "error":
                    counts[step_name] += 1
        return dict(counts)

    def _calculate_category_metrics(self, successful_results: list[dict]) -> dict:
        """Calculate per-category breakdowns by grouping results by document_type or document_source.

        Groups individual results by their ``document_type`` field (falling back
        to ``document_source`` if ``document_type`` is absent) and computes
        per-category averages for all score components.

        Args:
            successful_results: List of fully-successful evaluation result dicts.

        Returns:
            Dictionary keyed by category name, each containing question_count
            and average scores for every component.
        """
        category_counts: Counter[str] = Counter()
        category_scores: dict[str, dict[str, list[float]]] = {}

        for result in successful_results:
            category = result.get("document_type") or result.get("document_source") or "unknown"
            category_counts[category] += 1
            if category not in category_scores:
                category_scores[category] = {comp: [] for comp in _SCORE_COMPONENTS}

            eval_scores = result.get("evaluation_scores", {})
            for comp in _SCORE_COMPONENTS:
                score = eval_scores.get(comp)
                if score is not None and isinstance(score, int | float):
                    category_scores[category][comp].append(float(score))

        return {
            category: {
                "question_count": category_counts[category],
                **{f"avg_{comp}": statistics.mean(vals) if vals else 0.0 for comp, vals in components.items()},
            }
            for category, components in category_scores.items()
        }

    def _get_empty_metrics(self, total_count: int, partial_failures: int, complete_failures: int) -> dict:
        """Get empty metrics structure when calculation fails."""
        return {
            "summary": {
                "total_questions": total_count,
                "successfully_evaluated": 0,
                "failed_evaluations": total_count,
                "partial_failures": partial_failures,
                "complete_failures": complete_failures,
                "average_composite_score": 0.0,
                "pass_rate_threshold_0_7": 0.0,
            },
            "retrieval_metrics": {},
            "source_miss_summary": {
                "rows_with_expected_sources": 0,
                "full_source_hits": 0,
                "partial_source_hits": 0,
                "no_source_hits": 0,
                "strict_source_misses": 0,
                "strict_source_miss_rate": 0.0,
                "sample_limit": _SOURCE_MISS_SAMPLE_LIMIT,
                "expected_source_misses": [],
                "examples": [],
            },
            "component_scores": {},
            "error_analysis": {"total_errors": total_count, "error_rate": 1.0},
            "score_distribution": {"bins": [], "counts": []},
            "document_level_metrics": {"total_documents": 0},
            "category_metrics": {},
        }

    def load_previous_results(self) -> dict | None:
        """Load previously saved evaluation results."""
        try:
            if self._storage.file_exists(self._responses_path):
                data: dict = self._storage.read_json(self._responses_path)
                return data
            return None
        except Exception as e:
            logger.error(f"Error loading previous results: {e}")
            return None

    def load_previous_metrics(self) -> dict | None:
        """Load previously calculated metrics."""
        try:
            if self._storage.file_exists(self._metrics_path):
                data: dict = self._storage.read_json(self._metrics_path)
                return data
            return None
        except Exception as e:
            logger.error(f"Error loading previous metrics: {e}")
            return None


# Example usage and testing
def test_results_storage():
    """Test the results storage with sample data."""

    # Create test output directory
    test_output_dir = Path("test_output")
    storage = ResultsStorage(test_output_dir)

    # Sample evaluation results
    sample_results = [
        {
            "question_id": "doc1_q1",
            "document_id": "doc1",
            "original_question": "What is this document about?",
            "ground_truth_answer": "This document explains Air Canada baggage rules.",
            "rag_answer": "This document describes Air Canada checked baggage rules.",
            "evaluation_scores": {
                "semantic_similarity": 0.85,
                "llm_judge_accuracy": 0.90,
                "llm_judge_completeness": 0.80,
                "llm_judge_relevance": 0.88,
                "llm_judge_clarity": 0.82,
                "composite_score": 0.85,
                "retrieval_metrics": {
                    "precision_at_5": 0.8,
                    "map_at_5": 0.75,
                    "mrr": 1.0,
                    "ndcg_at_5": 0.85,
                },
            },
            "status": "success",
            "timestamp": datetime.now().isoformat(),
        },
        {
            "question_id": "doc1_q2",
            "document_id": "doc1",
            "original_question": "When does online check-in open?",
            "ground_truth_answer": "Online check-in opens 24 hours before departure.",
            "rag_answer": "Customers can check in online starting 24 hours before departure.",
            "evaluation_scores": {
                "semantic_similarity": 0.70,
                "llm_judge_accuracy": 0.75,
                "llm_judge_completeness": 0.65,
                "llm_judge_relevance": 0.80,
                "llm_judge_clarity": 0.78,
                "composite_score": 0.72,
                "retrieval_metrics": {
                    "precision_at_5": 0.6,
                    "map_at_5": 0.65,
                    "mrr": 0.5,
                    "ndcg_at_5": 0.70,
                },
            },
            "status": "success",
            "timestamp": datetime.now().isoformat(),
        },
    ]

    print("Testing Results Storage:")
    print("=" * 50)

    # Test saving responses
    metadata = {
        "timestamp": datetime.now().isoformat(),
        "evaluation_model": "gpt-5.5",
        "embedding_model": "text-embedding-004",
    }

    responses_file = storage.save_responses(sample_results, metadata)
    print(f"Saved responses to: {responses_file}")

    # Test calculating and saving metrics
    metrics = storage.calculate_aggregate_metrics(sample_results)
    metrics_file = storage.save_metrics(metrics)
    print(f"Saved metrics to: {metrics_file}")

    # Display sample metrics
    print("\nSample Metrics:")
    print(f"  Average Composite Score: {metrics['summary']['average_composite_score']:.3f}")
    print(f"  Pass Rate (>0.7): {metrics['summary']['pass_rate_threshold_0_7']:.3f}")
    print(f"  Total Documents: {metrics['document_level_metrics']['total_documents']}")

    # Cleanup
    import shutil

    if test_output_dir.exists():
        shutil.rmtree(test_output_dir)
    print("\nTest completed and cleaned up.")


if __name__ == "__main__":
    test_results_storage()
