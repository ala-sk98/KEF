"""Unit tests for ResultsStorage."""

import json
import math
import random
import statistics
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from src.qa_evaluation_pipeline.results_storage import ResultsStorage, _confidence_interval


@pytest.fixture
def results_storage(tmp_path):
    """Create ResultsStorage with a real temp directory."""
    return ResultsStorage(tmp_path)


def test_results_storage_init(tmp_path):
    """Test initialization of ResultsStorage."""
    storage = ResultsStorage(tmp_path)
    assert storage.output_dir == tmp_path
    assert storage.responses_file == tmp_path / "responses.json"
    assert storage.metrics_file == tmp_path / "metrics.json"


def test_save_responses(results_storage):
    """Test saving responses to file."""
    results = [{"id": 1, "status": "success"}]
    metadata = {"timestamp": "2023-01-01T00:00:00"}

    path = results_storage.save_responses(results, metadata)

    assert path.exists()
    with open(path) as f:
        data = json.load(f)
    assert data["individual_results"] == results
    assert data["evaluation_metadata"]["total_questions_evaluated"] == 1


def test_save_metrics(results_storage):
    """Test saving metrics to file."""
    metrics = {"summary": {"score": 0.9}}

    path = results_storage.save_metrics(metrics)

    assert path.exists()
    with open(path) as f:
        data = json.load(f)
    assert "generated_at" in data
    assert data["summary"] == metrics["summary"]


def test_calculate_aggregate_metrics(results_storage):
    """Test calculation of aggregate metrics."""
    result = {
        "question_id": "q1",
        "document_id": "doc1",
        "status": "success",
        "evaluation_scores": {
            "semantic_similarity": 0.85,
            "llm_judge_accuracy": 0.90,
            "llm_judge_completeness": 0.80,
            "llm_judge_relevance": 0.88,
            "llm_judge_clarity": 0.82,
            "composite_score": 0.85,
            "retrieval_metrics": {
                "precision_at_5": 0.8,
            },
        },
    }

    metrics = results_storage.calculate_aggregate_metrics([result])

    assert isinstance(metrics, dict)
    assert metrics["summary"]["total_questions"] == 1
    assert metrics["summary"]["successfully_evaluated"] == 1
    assert metrics["summary"]["average_composite_score"] == 0.85


def test_source_miss_summary_includes_bounded_examples(results_storage):
    """Expected-source misses should be inspectable from aggregate metrics."""
    expected_url = "https://www.aircanada.com/ca/en/aco/home/refunds.html"
    sibling_url = "https://www.aircanada.com/ca/en/aco/home/fly/customer-support/refund-services.html"
    result = {
        "question_id": "q1",
        "document_id": "refunds",
        "original_question": "Where does a refund go?",
        "expected_sources": [expected_url],
        "status": "success",
        "step_results": {"source_document_recall": {"status": "success"}},
        "evaluation_scores": {
            "semantic_similarity": 0.0,
            "composite_score": 0.2,
            "source_document_recall": 0.0,
            "retrieval_metrics": {"source_url_recall_at_8": 0.0},
        },
        "search_results": [
            {
                "rank": 1,
                "content": "Refund services",
                "metadata": {"source_url": sibling_url, "title": "Refund Services"},
            }
        ],
    }

    metrics = results_storage.calculate_aggregate_metrics([result])

    summary = metrics["source_miss_summary"]
    assert summary["rows_with_expected_sources"] == 1
    assert summary["strict_source_misses"] == 1
    assert summary["no_source_hits"] == 1
    assert summary["strict_source_miss_rate"] == 1.0
    assert summary["examples"] == [
        {
            "question_id": "q1",
            "document_id": "refunds",
            "question": "Where does a refund go?",
            "expected_sources": [expected_url],
            "retrieved_sources": [
                {"rank": 1, "source_url": sibling_url, "title": "Refund Services"},
            ],
            "source_document_recall": 0.0,
        }
    ]
    assert summary["expected_source_misses"] == [
        {
            "source_url": expected_url,
            "miss_count": 1,
            "total_count": 1,
            "miss_rate": 1.0,
            "top_retrieved_sources": [
                {"source_url": sibling_url, "title": "Refund Services", "count": 1},
            ],
        }
    ]


def _make_eval_result(
    question_id,
    document_id,
    semantic_similarity,
    composite_score,
    *,
    accuracy=0.8,
    completeness=0.8,
    relevance=0.8,
    clarity=0.8,
    retrieval_metrics=None,
    document_type=None,
    document_source=None,
):
    """Helper to build a realistic evaluation result dict."""
    result = {
        "question_id": question_id,
        "document_id": document_id,
        "original_question": f"Question {question_id}",
        "ground_truth_answer": "Ground truth answer.",
        "rag_answer": "RAG answer.",
        "evaluation_scores": {
            "semantic_similarity": semantic_similarity,
            "llm_judge_accuracy": accuracy,
            "llm_judge_completeness": completeness,
            "llm_judge_relevance": relevance,
            "llm_judge_clarity": clarity,
            "composite_score": composite_score,
            "retrieval_metrics": retrieval_metrics
            or {
                "precision_at_5": 0.8,
                "map_at_5": 0.75,
                "mrr": 1.0,
                "ndcg_at_5": 0.85,
            },
        },
        "status": "success",
        "timestamp": "2025-01-01T00:00:00",
    }
    if document_type is not None:
        result["document_type"] = document_type
    if document_source is not None:
        result["document_source"] = document_source
    return result


def _make_result(scores, status="success", step_results=None):
    """Build a realistic evaluation result dict for partial failure tests."""
    result = {
        "question_id": "q1",
        "document_id": "doc1",
        "original_question": "What is X?",
        "ground_truth_answer": "X is Y.",
        "rag_answer": "X is Y.",
        "evaluation_scores": {
            "semantic_similarity": scores.get("semantic_similarity", 0.0),
            "llm_judge_accuracy": scores.get("llm_judge_accuracy", 0.0),
            "llm_judge_completeness": scores.get("llm_judge_completeness", 0.0),
            "llm_judge_relevance": scores.get("llm_judge_relevance", 0.0),
            "llm_judge_clarity": scores.get("llm_judge_clarity", 0.0),
            "composite_score": scores.get("composite_score", 0.0),
        },
        "status": status,
    }
    if step_results is not None:
        result["step_results"] = step_results
    return result


# ---------------------------------------------------------------------------
# Tests for the standalone _confidence_interval helper (Unit 5)
# ---------------------------------------------------------------------------


class TestConfidenceInterval:
    """Tests for the _confidence_interval helper function."""

    def test_ci_single_value(self):
        """CI lower == CI upper when only 1 value."""
        lower, upper = _confidence_interval([0.75])
        assert lower == upper == 0.75

    def test_ci_empty_list(self):
        """CI should return (0.0, 0.0) for empty list."""
        lower, upper = _confidence_interval([])
        assert lower == 0.0
        assert upper == 0.0

    def test_ci_two_values(self):
        """CI should work with exactly 2 values (minimum for stdev)."""
        lower, upper = _confidence_interval([0.6, 0.8])
        mean = 0.7
        assert lower < mean
        assert upper > mean

    def test_ci_returns_tuple_of_floats(self):
        """CI must return a tuple of two floats."""
        result = _confidence_interval([0.5, 0.6, 0.7, 0.8, 0.9])
        assert isinstance(result, tuple)
        assert len(result) == 2
        assert all(isinstance(v, float) for v in result)

    def test_ci_lower_le_upper(self):
        """CI lower must always be <= upper."""
        values = [0.1, 0.3, 0.5, 0.7, 0.9]
        lower, upper = _confidence_interval(values)
        assert lower <= upper

    def test_ci_narrows_with_more_data(self):
        """CI width with 100 samples should be narrower than with 10 samples."""
        random.seed(42)
        small_sample = [random.gauss(0.75, 0.1) for _ in range(10)]
        large_sample = [random.gauss(0.75, 0.1) for _ in range(100)]

        ci_small = _confidence_interval(small_sample)
        ci_large = _confidence_interval(large_sample)

        width_small = ci_small[1] - ci_small[0]
        width_large = ci_large[1] - ci_large[0]

        assert width_large < width_small

    def test_ci_uses_t_distribution_for_small_samples(self):
        """For n<30, CI should use t-distribution (wider than z-based)."""
        from scipy import stats as sp_stats

        values = [0.5, 0.6, 0.7, 0.8, 0.9]
        n = len(values)
        se = statistics.stdev(values) / math.sqrt(n)

        # z-based 95% CI (would be used for large samples)
        z_width = 2 * 1.96 * se
        # t-based 95% CI (should be used for small samples)
        t_crit = sp_stats.t.ppf(0.975, n - 1)
        t_width = 2 * t_crit * se

        lower, upper = _confidence_interval(values)
        actual_width = upper - lower

        # The actual CI should match t-based, which is wider than z-based
        assert abs(actual_width - t_width) < 1e-10
        assert actual_width > z_width


# ---------------------------------------------------------------------------
# Tests for component_scores containing CI keys (Unit 5)
# ---------------------------------------------------------------------------


class TestComponentScoresHaveCI:
    """Tests that component score dicts include ci_lower and ci_upper."""

    def test_component_scores_have_ci(self, results_storage):
        """Each component in component_scores must have ci_lower and ci_upper."""
        results = [
            _make_eval_result("q1", "doc1", 0.85, 0.85),
            _make_eval_result("q2", "doc1", 0.70, 0.72),
            _make_eval_result("q3", "doc1", 0.90, 0.88),
        ]
        metrics = results_storage.calculate_aggregate_metrics(results)
        component_scores = metrics["component_scores"]

        assert "semantic_similarity" in component_scores
        for component_name, stats_dict in component_scores.items():
            assert "ci_lower" in stats_dict, f"{component_name} missing ci_lower"
            assert "ci_upper" in stats_dict, f"{component_name} missing ci_upper"
            assert isinstance(stats_dict["ci_lower"], float)
            assert isinstance(stats_dict["ci_upper"], float)
            assert stats_dict["ci_lower"] <= stats_dict["ci_upper"]

    def test_component_scores_ci_single_result(self, results_storage):
        """With a single result, ci_lower == ci_upper == mean."""
        results = [_make_eval_result("q1", "doc1", 0.80, 0.80)]
        metrics = results_storage.calculate_aggregate_metrics(results)
        component_scores = metrics["component_scores"]

        ss = component_scores["semantic_similarity"]
        assert ss["ci_lower"] == ss["ci_upper"] == 0.80

    def test_component_scores_ci_zero_count(self, results_storage):
        """Components with 0 scores should have ci_lower == ci_upper == 0.0."""
        result = _make_eval_result("q1", "doc1", 0.80, 0.80)
        metrics = results_storage.calculate_aggregate_metrics([result])
        component_scores = metrics["component_scores"]

        for comp_name in component_scores:
            stats_dict = component_scores[comp_name]
            if stats_dict["count"] == 0:
                assert stats_dict["ci_lower"] == 0.0
                assert stats_dict["ci_upper"] == 0.0


# ---------------------------------------------------------------------------
# Tests for retrieval_metrics containing CI keys (Unit 5)
# ---------------------------------------------------------------------------


class TestRetrievalMetricsHaveCI:
    """Tests that retrieval metric dicts include ci_lower and ci_upper."""

    def test_retrieval_metrics_have_ci(self, results_storage):
        """Each retrieval metric must include ci_lower and ci_upper."""
        results = [
            _make_eval_result(
                "q1",
                "doc1",
                0.85,
                0.85,
                retrieval_metrics={"precision_at_5": 0.8, "map_at_5": 0.75, "mrr": 1.0},
            ),
            _make_eval_result(
                "q2",
                "doc1",
                0.70,
                0.72,
                retrieval_metrics={"precision_at_5": 0.6, "map_at_5": 0.65, "mrr": 0.5},
            ),
        ]
        metrics = results_storage.calculate_aggregate_metrics(results)
        retrieval = metrics["retrieval_metrics"]

        for metric_name, stats_dict in retrieval.items():
            if stats_dict.get("count", 0) > 0:
                assert "ci_lower" in stats_dict, f"{metric_name} missing ci_lower"
                assert "ci_upper" in stats_dict, f"{metric_name} missing ci_upper"


# ---------------------------------------------------------------------------
# Tests for summary metrics containing CI keys (Unit 5)
# ---------------------------------------------------------------------------


class TestSummaryMetricsHaveCI:
    """Tests that summary metrics include composite score CI."""

    def test_summary_has_composite_ci(self, results_storage):
        """Summary should include ci_lower_composite_score and ci_upper_composite_score."""
        results = [
            _make_eval_result("q1", "doc1", 0.85, 0.85),
            _make_eval_result("q2", "doc1", 0.70, 0.72),
            _make_eval_result("q3", "doc2", 0.90, 0.88),
        ]
        metrics = results_storage.calculate_aggregate_metrics(results)
        summary = metrics["summary"]

        assert "ci_lower_composite_score" in summary
        assert "ci_upper_composite_score" in summary
        assert summary["ci_lower_composite_score"] <= summary["average_composite_score"]
        assert summary["ci_upper_composite_score"] >= summary["average_composite_score"]


# ---------------------------------------------------------------------------
# Tests for partial failure heuristic (Unit 7)
# ---------------------------------------------------------------------------


class TestPartialFailureHeuristic:
    """Tests for the partial failure detection logic."""

    def test_legit_bad_answer_not_excluded(self, results_storage):
        """A result with step_results all 'success' but 3 zero scores should be
        classified as a complete success, not a partial failure."""
        result = _make_result(
            scores={
                "semantic_similarity": 0.1,
                "llm_judge_accuracy": 0.0,
                "llm_judge_completeness": 0.0,
                "llm_judge_relevance": 0.0,
                "llm_judge_clarity": 0.2,
                "composite_score": 0.05,
            },
            step_results={
                "semantic_similarity": {"status": "success"},
                "llm_judge": {"status": "success"},
            },
        )

        metrics = results_storage.calculate_aggregate_metrics([result])
        assert metrics["summary"]["successfully_evaluated"] == 1
        assert metrics["summary"]["partial_failures"] == 0

    def test_actual_partial_failure_detected(self, results_storage):
        """A result with step_results showing an error on llm_judge should be
        detected as a partial failure."""
        result = _make_result(
            scores={
                "semantic_similarity": 0.85,
                "llm_judge_accuracy": 0.0,
                "llm_judge_completeness": 0.0,
                "llm_judge_relevance": 0.0,
                "llm_judge_clarity": 0.0,
                "composite_score": 0.17,
            },
            step_results={
                "semantic_similarity": {"status": "success"},
                "llm_judge": {"status": "error", "error": "API timeout"},
            },
        )

        metrics = results_storage.calculate_aggregate_metrics([result])
        assert metrics["summary"]["successfully_evaluated"] == 0
        assert metrics["summary"]["partial_failures"] == 1

    def test_legacy_format_judge_failure(self, results_storage):
        """Legacy result (no step_results) with None judge scores but valid
        semantic similarity indicates judge failure -> partial failure."""
        result = _make_result(
            scores={
                "semantic_similarity": 0.85,
                "composite_score": 0.17,
            },
        )
        # Set judge scores to None to indicate judge failure
        result["evaluation_scores"]["llm_judge_accuracy"] = None
        result["evaluation_scores"]["llm_judge_completeness"] = None
        result["evaluation_scores"]["llm_judge_relevance"] = None
        result["evaluation_scores"]["llm_judge_clarity"] = None

        metrics = results_storage.calculate_aggregate_metrics([result])
        assert metrics["summary"]["partial_failures"] == 1
        assert metrics["summary"]["successfully_evaluated"] == 0

    def test_legacy_format_bad_answer(self, results_storage):
        """Legacy result with all 0.0 scores (genuinely bad answer) should be
        classified as a complete success, not a partial failure."""
        result = _make_result(
            scores={
                "semantic_similarity": 0.0,
                "llm_judge_accuracy": 0.0,
                "llm_judge_completeness": 0.0,
                "llm_judge_relevance": 0.0,
                "llm_judge_clarity": 0.0,
                "composite_score": 0.0,
            },
        )

        metrics = results_storage.calculate_aggregate_metrics([result])
        # All scores are numeric (not None) -- genuinely bad, not a failure
        assert metrics["summary"]["successfully_evaluated"] == 1
        assert metrics["summary"]["partial_failures"] == 0


# ---------------------------------------------------------------------------
# Tests for per-category metrics (EG-4)
# ---------------------------------------------------------------------------


class TestCategoryMetrics:
    """Tests for _calculate_category_metrics and its integration."""

    def test_category_metrics_in_aggregate(self, results_storage):
        """Aggregate metrics must include a 'category_metrics' key."""
        results = [_make_eval_result("q1", "doc1", 0.85, 0.85)]
        metrics = results_storage.calculate_aggregate_metrics(results)
        assert "category_metrics" in metrics

    def test_category_metrics_groups_by_document_type(self, results_storage):
        """Results with document_type should be grouped by that field."""
        results = [
            _make_eval_result("q1", "doc1", 0.90, 0.90, document_type="EOB"),
            _make_eval_result("q2", "doc2", 0.70, 0.70, document_type="EOB"),
            _make_eval_result("q3", "doc3", 0.60, 0.60, document_type="SBC"),
        ]
        metrics = results_storage.calculate_aggregate_metrics(results)
        cat = metrics["category_metrics"]

        assert "EOB" in cat
        assert "SBC" in cat
        assert cat["EOB"]["question_count"] == 2
        assert cat["SBC"]["question_count"] == 1
        assert cat["EOB"]["avg_composite_score"] == pytest.approx(0.80)
        assert cat["SBC"]["avg_composite_score"] == pytest.approx(0.60)

    def test_category_metrics_falls_back_to_document_source(self, results_storage):
        """When document_type is absent, should fall back to document_source."""
        results = [
            _make_eval_result("q1", "doc1", 0.85, 0.85, document_source="baggage"),
            _make_eval_result("q2", "doc2", 0.75, 0.75, document_source="fare_rules"),
        ]
        metrics = results_storage.calculate_aggregate_metrics(results)
        cat = metrics["category_metrics"]

        assert "baggage" in cat
        assert "fare_rules" in cat
        assert cat["baggage"]["question_count"] == 1
        assert cat["fare_rules"]["question_count"] == 1

    def test_category_metrics_unknown_when_no_type_or_source(self, results_storage):
        """When neither document_type nor document_source is present, use 'unknown'."""
        results = [_make_eval_result("q1", "doc1", 0.85, 0.85)]
        metrics = results_storage.calculate_aggregate_metrics(results)
        cat = metrics["category_metrics"]

        assert "unknown" in cat
        assert cat["unknown"]["question_count"] == 1

    def test_category_metrics_includes_all_score_components(self, results_storage):
        """Each category entry should have avg_ keys for all score components."""
        results = [
            _make_eval_result(
                "q1",
                "doc1",
                0.85,
                0.85,
                accuracy=0.9,
                completeness=0.8,
                relevance=0.7,
                clarity=0.6,
                document_type="EOB",
            ),
        ]
        metrics = results_storage.calculate_aggregate_metrics(results)
        cat_eob = metrics["category_metrics"]["EOB"]

        expected_keys = [
            "avg_semantic_similarity",
            "avg_llm_judge_accuracy",
            "avg_llm_judge_completeness",
            "avg_llm_judge_relevance",
            "avg_llm_judge_clarity",
            "avg_composite_score",
        ]
        for key in expected_keys:
            assert key in cat_eob, f"Missing {key} in category metrics"

    def test_category_metrics_averages_correctly(self, results_storage):
        """Verify that per-category averages are computed correctly."""
        results = [
            _make_eval_result(
                "q1",
                "doc1",
                0.80,
                0.80,
                accuracy=0.90,
                completeness=0.70,
                document_type="Plan",
            ),
            _make_eval_result(
                "q2",
                "doc2",
                0.60,
                0.60,
                accuracy=0.50,
                completeness=0.40,
                document_type="Plan",
            ),
        ]
        metrics = results_storage.calculate_aggregate_metrics(results)
        cat = metrics["category_metrics"]["Plan"]

        assert cat["avg_semantic_similarity"] == pytest.approx(0.70)
        assert cat["avg_llm_judge_accuracy"] == pytest.approx(0.70)
        assert cat["avg_llm_judge_completeness"] == pytest.approx(0.55)
        assert cat["avg_composite_score"] == pytest.approx(0.70)

    def test_category_metrics_empty_results(self, results_storage):
        """With no successful results, category_metrics should be empty dict."""
        result = {
            "question_id": "q1",
            "document_id": "doc1",
            "status": "error",
            "error_message": "Failed",
        }
        metrics = results_storage.calculate_aggregate_metrics([result])
        assert metrics["category_metrics"] == {}

    def test_category_metrics_document_type_takes_precedence(self, results_storage):
        """When both document_type and document_source are present,
        document_type should take precedence."""
        results = [
            _make_eval_result(
                "q1",
                "doc1",
                0.85,
                0.85,
                document_type="EOB",
                document_source="baggage",
            ),
        ]
        metrics = results_storage.calculate_aggregate_metrics(results)
        cat = metrics["category_metrics"]

        assert "EOB" in cat
        assert "baggage" not in cat


# ---------------------------------------------------------------------------
# None-composite handling in aggregate metrics
# ---------------------------------------------------------------------------
#
# A None composite is "no signal," not "zero signal." Aggregate helpers must
# drop None composites from the sample rather than coerce them to zero.


def _make_none_composite_result(question_id, document_id):
    """Build a success result row whose composite_score is None."""
    return {
        "question_id": question_id,
        "document_id": document_id,
        "original_question": "Yes/no question?",
        "ground_truth_answer": "Yes.",
        "rag_answer": "Yes.",
        "evaluation_scores": {
            "semantic_similarity": 0.0,
            "llm_judge_accuracy": 0.0,
            "llm_judge_completeness": 0.0,
            "llm_judge_relevance": 0.0,
            "llm_judge_clarity": 0.0,
            "composite_score": None,  # <-- the load-bearing assertion
        },
        "status": "success",
    }


class TestNoneCompositeDroppedFromAggregates:
    """``composite_score == None`` rows must be EXCLUDED from aggregate
    statistics, not silently coerced to 0.0."""

    def test_average_composite_excludes_none_rows(self, results_storage):
        """Site #1: ``_calculate_summary_metrics`` mean over
        ``composite_scores``.  Two scored rows (0.8 and 0.6) and one
        None row → mean should be 0.7, not (0.8 + 0.6 + 0) / 3 = 0.467."""
        results = [
            _make_result({"composite_score": 0.8}),
            _make_result({"composite_score": 0.6}),
            _make_none_composite_result("q3", "doc1"),
        ]
        summary = results_storage._calculate_summary_metrics(
            all_results=results,
            successful_results=results,
            partial_failures=0,
            complete_failures=0,
        )
        assert summary["average_composite_score"] == pytest.approx(0.7), (
            "Mean over [0.8, 0.6, None] must drop None, not coerce to 0.0; "
            f"got {summary['average_composite_score']}"
        )

    def test_score_distribution_excludes_none_rows(self, results_storage):
        """Site #3: ``_calculate_score_distribution`` must not count
        None rows in ANY bin — they have no composite to bin."""
        results = [
            _make_result({"composite_score": 0.85}),
            _make_none_composite_result("q2", "doc1"),
            _make_none_composite_result("q3", "doc1"),
        ]
        dist = results_storage._calculate_score_distribution(results)
        # 1 scored row in [0.8, 0.9) bin; 0 in every other bin.
        assert sum(dist["counts"]) == 1, (
            f"Expected exactly one binned row (the 0.85), got {sum(dist['counts'])} — "
            f"None rows were incorrectly binned. Counts: {dist['counts']}"
        )

    def test_document_level_metrics_exclude_none_rows(self, results_storage):
        """Site #4: ``_calculate_document_level_metrics`` builds per-doc
        means.  A doc with one scored row (0.9) and one None row should
        report mean 0.9, not 0.45."""
        results = [
            {**_make_result({"composite_score": 0.9}), "document_id": "docA"},
            {**_make_none_composite_result("q2", "docA")},
        ]
        doc_metrics = results_storage._calculate_document_level_metrics(results)
        # _calculate_document_level_metrics wraps the per-doc dict
        # inside ``top_performing_documents``.  Walk that container.
        per_doc = doc_metrics["top_performing_documents"]
        assert "docA" in per_doc, f"Expected docA in {per_doc.keys()}"
        assert per_doc["docA"]["avg_composite_score"] == pytest.approx(0.9), (
            f"Per-doc mean over [0.9, None] must drop None; got "
            f"{per_doc['docA']['avg_composite_score']}"
        )
        assert doc_metrics["documents"]["docA"]["question_count"] == 2
        assert doc_metrics["documents"]["docA"]["scored_count"] == 1

    def test_document_level_metrics_include_source_recall(self, results_storage):
        """Per-document metrics should expose recall, not only composite."""
        results = [
            {
                **_make_result({"composite_score": 1.0}),
                "document_id": "docA",
                "evaluation_scores": {
                    "composite_score": 1.0,
                    "source_document_recall": 1.0,
                    "retrieval_metrics": {"precision_at_8": 0.25, "ndcg_at_8": 0.5},
                },
            },
            {
                **_make_result({"composite_score": 0.0}),
                "document_id": "docA",
                "evaluation_scores": {
                    "composite_score": 0.0,
                    "source_document_recall": 0.0,
                    "retrieval_metrics": {"precision_at_8": 0.75, "ndcg_at_8": 1.0},
                },
            },
        ]

        doc_metrics = results_storage._calculate_document_level_metrics(results)

        assert doc_metrics["total_documents"] == 1
        assert doc_metrics["documents"]["docA"]["avg_source_document_recall"] == pytest.approx(0.5)
        assert doc_metrics["documents"]["docA"]["retrieval_metrics"]["precision_at_8"] == pytest.approx(0.5)
        assert doc_metrics["documents"]["docA"]["retrieval_metrics"]["ndcg_at_8"] == pytest.approx(0.75)

    def test_fully_scored_sample_excludes_none_rows(self, results_storage):
        """Site #2: ``fully_scored`` (composite over score_completeness==1.0).
        A None-composite row trivially is not 'fully scored' and must
        not be coerced to 0.0 inside the comprehension."""
        results = [
            _make_result(
                {
                    "composite_score": 0.5,
                    "score_completeness_percent": 1.0,
                },
            ),
            # None composite with score_completeness explicitly 1.0 (the
            # adversarial case — the loop would silently pull it in).
            {
                **_make_none_composite_result("q2", "doc1"),
                "evaluation_scores": {
                    **_make_none_composite_result("q2", "doc1")["evaluation_scores"],
                    "score_completeness_percent": 1.0,
                },
            },
        ]
        summary = results_storage._calculate_summary_metrics(
            all_results=results,
            successful_results=results,
            partial_failures=0,
            complete_failures=0,
        )
        # If the bug were live, fully_scored mean would be (0.5+0)/2=0.25.
        # With None dropped, fully_scored mean must equal the lone scored row.
        if "fully_scored_average_composite_score" in summary:
            assert summary["fully_scored_average_composite_score"] == pytest.approx(0.5)
