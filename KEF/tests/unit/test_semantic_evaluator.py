import os
import sys
from unittest.mock import AsyncMock, patch

import pytest

# Add src to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../src")))

# We need real numpy for shape assertions
import numpy as np

# Reference to the module for patching asyncio.to_thread on it
import src.qa_evaluation_pipeline.semantic_evaluator as se_module

# Use src-prefixed import for consistency with the rest of the test suite
from src.qa_evaluation_pipeline.semantic_evaluator import SemanticEvaluator


class TestSemanticEvaluator:
    """Test suite for SemanticEvaluator."""

    @pytest.fixture
    def evaluator(self):
        """Fixture to provide a SemanticEvaluator instance."""
        return SemanticEvaluator()

    def test_init_default_model(self):
        """Test initialization uses config default."""
        evaluator = SemanticEvaluator()
        assert evaluator.embedding_model is not None

    def test_init_custom_model(self):
        """Test initialization with custom model."""
        custom_evaluator = SemanticEvaluator(embedding_model="custom-model")
        assert custom_evaluator.embedding_model == "custom-model"

    def test_clean_text(self, evaluator):
        """Test text cleaning logic."""
        assert evaluator._clean_text(None) == ""
        assert evaluator._clean_text("") == ""
        assert evaluator._clean_text("  hello  ") == "hello"
        assert evaluator._clean_text("hello   world") == "hello world"
        assert evaluator._clean_text("hello\nworld") == "hello world"
        assert evaluator._clean_text("hello\rworld") == "hello world"
        assert evaluator._clean_text("  hello \n  world  ") == "hello world"

    @pytest.mark.asyncio
    async def test_get_embeddings_builds_local_vectors(self, evaluator):
        """get_embeddings builds one local TF-IDF vector per input text."""
        result = await evaluator.get_embeddings(["flight change fee", "baggage allowance"])

        assert result.shape[0] == 2
        assert result.shape[1] > 0

    @pytest.mark.asyncio
    async def test_get_embeddings_returns_zeros_on_vectorization_error(self, evaluator):
        """Vectorization failures return zero vectors so callers can mark similarity unavailable."""
        original_to_thread = se_module.asyncio.to_thread
        se_module.asyncio.to_thread = AsyncMock(side_effect=Exception("vectorization error"))
        try:
            result = await evaluator.get_embeddings(["text1"])
        finally:
            se_module.asyncio.to_thread = original_to_thread

        assert result.shape == (1, 1)
        assert np.all(result == 0.0)

    @pytest.mark.asyncio
    async def test_get_embeddings_empty_texts_return_zeros(self):
        """Text that cleans to empty returns zero vectors."""
        evaluator = SemanticEvaluator()
        result = await evaluator.get_embeddings(["   "])
        assert result.shape == (1, 1)
        assert np.all(result == 0.0)

    @pytest.mark.asyncio
    async def test_evaluate(self, evaluator):
        """Test evaluate method."""
        with patch.object(evaluator, "calculate_cosine_similarity", new_callable=AsyncMock) as mock_calc:
            mock_calc.return_value = 0.85

            score = await evaluator.evaluate("  Expected Answer  ", "  Actual Answer  ")
            assert score == 0.85
            mock_calc.assert_called_once_with("Expected Answer", "Actual Answer")

            # Test empty inputs
            mock_calc.reset_mock()
            assert await evaluator.evaluate(None, "answer") == 0.0
            assert await evaluator.evaluate("truth", None) == 0.0
            assert await evaluator.evaluate("", "answer") == 0.0
            assert await evaluator.evaluate("truth", "") == 0.0
            mock_calc.assert_not_called()

            # Test inputs that become empty after cleaning
            assert await evaluator.evaluate("   ", "   ") == 0.0
            mock_calc.assert_not_called()

    @pytest.mark.asyncio
    async def test_batch_evaluate(self, evaluator):
        """Test batch_evaluate method."""
        with patch.object(evaluator, "evaluate", new_callable=AsyncMock) as mock_evaluate:
            mock_evaluate.side_effect = [0.9, 0.8, 0.7, 0.6]

            truths = ["t1", "t2", "t3", "t4"]
            answers = ["a1", "a2", "a3", "a4"]

            scores = await evaluator.batch_evaluate(truths, answers)

            assert len(scores) == 4
            assert scores == [0.9, 0.8, 0.7, 0.6]
            assert mock_evaluate.call_count == 4

            with pytest.raises(ValueError):
                await evaluator.batch_evaluate(["t1"], ["a1", "a2"])

    @pytest.mark.asyncio
    async def test_batch_evaluate_returns_none_on_exception(self, evaluator):
        """Infrastructure failures during batch evaluation surface as None
        so downstream aggregates stay honest about what was actually scored."""
        with patch.object(evaluator, "evaluate", new_callable=AsyncMock) as mock_evaluate:

            async def side_effect(gt, kb):
                if gt == "t2":
                    raise Exception("semantic vectorizer down")
                return 0.9

            mock_evaluate.side_effect = side_effect
            scores = await evaluator.batch_evaluate(["t1", "t2", "t3"], ["a1", "a2", "a3"])

            assert scores[0] == 0.9
            assert scores[1] is None  # failure → None, not 0.0
            assert scores[2] == 0.9

    @pytest.mark.asyncio
    async def test_calculate_cosine_similarity_zero_vector_returns_none(self, evaluator):
        """Zero-vector embeddings (from a failed semantic vectorization call) must
        return None rather than 0.0. Treating them as 0.0 conflates an
        infrastructure failure with a legitimate low-similarity answer."""
        with patch.object(evaluator, "get_embeddings", new_callable=AsyncMock) as mock_embed:
            # Both vectors all zeros — looks like a silent embedding-API failure.
            mock_embed.return_value = np.zeros((2, 8))
            result = await evaluator.calculate_cosine_similarity("ground truth", "answer")
            assert result is None

    @pytest.mark.asyncio
    async def test_calculate_cosine_similarity_exception_returns_none(self, evaluator):
        """Any exception inside similarity calculation surfaces as None."""
        with patch.object(evaluator, "get_embeddings", new_callable=AsyncMock) as mock_embed:
            mock_embed.side_effect = Exception("boom")
            result = await evaluator.calculate_cosine_similarity("ground truth", "answer")
            assert result is None

    @pytest.mark.asyncio
    async def test_evaluate_propagates_none_from_similarity(self, evaluator):
        """evaluate() returns None when calculate_cosine_similarity signals
        an infrastructure failure, but still returns 0.0 for legitimate
        empty-input cases (those aren't infrastructure problems)."""
        with patch.object(evaluator, "calculate_cosine_similarity", new_callable=AsyncMock) as mock_calc:
            mock_calc.return_value = None
            score = await evaluator.evaluate("truth", "answer")
            assert score is None

            # Empty inputs are still "not an infrastructure failure" → 0.0,
            # preserving the existing behavior for the data-quality case.
            assert await evaluator.evaluate("", "answer") == 0.0
            assert await evaluator.evaluate("truth", "") == 0.0


class TestRescaleSimilarity:
    """Tests for the rescale_similarity method."""

    @pytest.fixture
    def evaluator(self):
        """Create a SemanticEvaluator with default baseline (0.5)."""
        return SemanticEvaluator()

    def test_baseline_cosine_maps_to_zero(self, evaluator):
        """A cosine similarity equal to the baseline should rescale to 0.0."""
        result = evaluator.rescale_similarity(0.5)
        assert result == pytest.approx(0.0, abs=1e-6)

    def test_perfect_cosine_maps_to_one(self, evaluator):
        """A cosine similarity of 1.0 should rescale to 1.0."""
        result = evaluator.rescale_similarity(1.0)
        assert result == 1.0

    def test_below_baseline_clamped(self, evaluator):
        """Scores below the baseline should be clamped to 0.0."""
        result = evaluator.rescale_similarity(0.3)
        assert result == 0.0

    def test_midpoint_rescaling(self, evaluator):
        """Score of 0.75 (midway between baseline 0.5 and 1.0) should map to 0.5."""
        result = evaluator.rescale_similarity(0.75)
        assert result == pytest.approx(0.5, abs=1e-6)

    def test_custom_baseline(self):
        """Evaluator with a custom baseline should rescale accordingly."""
        evaluator = SemanticEvaluator(similarity_baseline=0.6)
        assert evaluator.rescale_similarity(0.6) == pytest.approx(0.0, abs=1e-6)
        assert evaluator.rescale_similarity(1.0) == 1.0
        assert evaluator.rescale_similarity(0.8) == pytest.approx(0.5, abs=1e-6)
        assert evaluator.rescale_similarity(0.4) == 0.0
