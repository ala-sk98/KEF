"""Unit tests for RAG composite scoring."""

import pytest

from src.qa_evaluation_pipeline.composite_scorer import CompositeScorer


def test_composite_reweights_missing_components():
    scorer = CompositeScorer()
    score, missing = scorer.calculate_composite_score(
        {
            "groundedness_normalized": 0.7,
            "answer_quality_normalized": None,
            "source_document_recall": 0.9,
        }
    )

    assert score == pytest.approx(0.75)
    assert set(missing) == {"answer_quality_normalized"}


def test_composite_uses_configured_two_judge_weights():
    scorer = CompositeScorer(groundedness_weight=0.50, answer_quality_weight=0.25, retrieval_weight=0.25)
    score, missing = scorer.calculate_composite_score(
        {
            "groundedness_normalized": 0.8,
            "answer_quality_normalized": 0.6,
            "source_document_recall": None,
        }
    )

    assert score == pytest.approx((0.8 * (0.50 / 0.75)) + (0.6 * (0.25 / 0.75)))
    assert set(missing) == {"source_document_recall"}


def test_composite_returns_zero_when_all_components_missing():
    scorer = CompositeScorer()
    score, missing = scorer.calculate_composite_score({})

    assert score == 0.0
    assert set(missing) == set(scorer.weights)
