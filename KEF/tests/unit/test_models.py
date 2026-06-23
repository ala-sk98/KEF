"""Tests for shared Pydantic models and enums."""

import pytest

from src.utils.models import EvaluationScoresModel, QAPairModel


class TestQAPairModel:
    """Tests for generated Q&A model validation."""

    def test_accepts_valid_qa_pair(self):
        pair = QAPairModel(question="What is the baggage allowance?", answer="One carry-on item.", quality_score=0.9)

        assert pair.quality_score == 0.9

    def test_rejects_score_outside_normalized_range(self):
        with pytest.raises(ValueError):
            QAPairModel(question="What is the baggage allowance?", answer="One carry-on item.", quality_score=1.5)


class TestEvaluationScoresModel:
    """Tests for normalized evaluation score fields."""

    def test_optional_scores_default_to_none(self):
        scores = EvaluationScoresModel()

        assert scores.semantic_similarity is None
        assert scores.composite_score is None

    def test_rejects_invalid_normalized_score(self):
        with pytest.raises(ValueError):
            EvaluationScoresModel(semantic_similarity=-0.1)
