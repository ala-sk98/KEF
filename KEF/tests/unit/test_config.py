"""
Tests for AppSettings threshold validation, temperature validation,
and zero-weight normalization guard.

TDD Red-Green tests for Unit 19 (M-7).
"""

import os

import pytest
from pydantic import ValidationError


def _make_settings(**env_overrides):
    """Create a fresh AppSettings instance with optional env var overrides.

    We manipulate os.environ directly and then instantiate
    AppSettings so Pydantic picks up the overrides.
    """
    old_vals = {}
    for key, val in env_overrides.items():
        old_vals[key] = os.environ.get(key)
        os.environ[key] = str(val)

    try:
        from src.utils.config import AppSettings

        return AppSettings()
    finally:
        # Restore original env
        for key, old in old_vals.items():
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old


# ============================================================================
# Threshold fields must be in [0.0, 1.0]
# ============================================================================


class TestThresholdValidation:
    """Threshold fields must be in [0.0, 1.0]."""

    def test_invalid_answer_accuracy_rejected(self):
        """MIN_ANSWER_ACCURACY=1.5 must raise ValidationError."""
        with pytest.raises(ValidationError):
            _make_settings(MIN_ANSWER_ACCURACY="1.5")

    def test_invalid_document_relevance_rejected(self):
        """MIN_DOCUMENT_RELEVANCE=-0.5 must raise ValidationError."""
        with pytest.raises(ValidationError):
            _make_settings(MIN_DOCUMENT_RELEVANCE="-0.5")

    def test_invalid_answer_completeness_rejected(self):
        """MIN_ANSWER_COMPLETENESS=2.0 must raise ValidationError."""
        with pytest.raises(ValidationError):
            _make_settings(MIN_ANSWER_COMPLETENESS="2.0")

    def test_invalid_question_relevance_rejected(self):
        """MIN_QUESTION_RELEVANCE=-0.1 must raise ValidationError."""
        with pytest.raises(ValidationError):
            _make_settings(MIN_QUESTION_RELEVANCE="-0.1")

    def test_invalid_overall_quality_threshold_rejected(self):
        """OVERALL_QUALITY_THRESHOLD=1.1 must raise ValidationError."""
        with pytest.raises(ValidationError):
            _make_settings(OVERALL_QUALITY_THRESHOLD="1.1")

    def test_invalid_high_quality_threshold_rejected(self):
        """HIGH_QUALITY_THRESHOLD=5.0 must raise ValidationError."""
        with pytest.raises(ValidationError):
            _make_settings(HIGH_QUALITY_THRESHOLD="5.0")

    def test_invalid_judge_accuracy_rejected(self):
        """MIN_JUDGE_ACCURACY=-1.0 must raise ValidationError."""
        with pytest.raises(ValidationError):
            _make_settings(MIN_JUDGE_ACCURACY="-1.0")

    def test_invalid_judge_completeness_rejected(self):
        """MIN_JUDGE_COMPLETENESS=1.01 must raise ValidationError."""
        with pytest.raises(ValidationError):
            _make_settings(MIN_JUDGE_COMPLETENESS="1.01")

    def test_invalid_judge_relevance_rejected(self):
        """MIN_JUDGE_RELEVANCE=99.0 must raise ValidationError."""
        with pytest.raises(ValidationError):
            _make_settings(MIN_JUDGE_RELEVANCE="99.0")

    def test_invalid_judge_clarity_rejected(self):
        """MIN_JUDGE_CLARITY=-0.01 must raise ValidationError."""
        with pytest.raises(ValidationError):
            _make_settings(MIN_JUDGE_CLARITY="-0.01")

    # Already-validated fields — should pass even before fix
    def test_invalid_min_quality_threshold_rejected(self):
        """MIN_QUALITY_THRESHOLD=1.5 must raise ValidationError (already validated)."""
        with pytest.raises(ValidationError):
            _make_settings(MIN_QUALITY_THRESHOLD="1.5")

    def test_invalid_max_failure_rate_rejected(self):
        """MAX_FAILURE_RATE=-0.1 must raise ValidationError (already validated)."""
        with pytest.raises(ValidationError):
            _make_settings(MAX_FAILURE_RATE="-0.1")

    def test_valid_thresholds_accepted(self):
        """Valid threshold values should be accepted without error."""
        settings = _make_settings(
            MIN_ANSWER_ACCURACY="0.8",
            MIN_DOCUMENT_RELEVANCE="0.9",
            MIN_ANSWER_COMPLETENESS="0.7",
            MIN_QUESTION_RELEVANCE="0.85",
            OVERALL_QUALITY_THRESHOLD="0.75",
            HIGH_QUALITY_THRESHOLD="0.95",
            MIN_JUDGE_ACCURACY="0.6",
            MIN_JUDGE_COMPLETENESS="0.5",
            MIN_JUDGE_RELEVANCE="0.7",
            MIN_JUDGE_CLARITY="0.8",
        )
        assert settings.MIN_ANSWER_ACCURACY == 0.8
        assert settings.MIN_DOCUMENT_RELEVANCE == 0.9

    def test_boundary_zero_accepted(self):
        """Threshold of 0.0 is valid."""
        settings = _make_settings(MIN_ANSWER_ACCURACY="0.0")
        assert settings.MIN_ANSWER_ACCURACY == 0.0

    def test_boundary_one_accepted(self):
        """Threshold of 1.0 is valid."""
        settings = _make_settings(MIN_ANSWER_ACCURACY="1.0")
        assert settings.MIN_ANSWER_ACCURACY == 1.0


# ============================================================================
# Temperature validation
# ============================================================================


class TestTemperatureValidation:
    """Temperature fields must be in [0.0, 2.0]."""

    def test_invalid_temperature_rejected(self):
        """DEFAULT_TEMPERATURE=5.0 must raise ValidationError."""
        with pytest.raises(ValidationError):
            _make_settings(DEFAULT_TEMPERATURE="5.0")

    def test_negative_temperature_rejected(self):
        """DEFAULT_TEMPERATURE=-0.1 must raise ValidationError."""
        with pytest.raises(ValidationError):
            _make_settings(DEFAULT_TEMPERATURE="-0.1")

    def test_invalid_llm_judge_temperature_rejected(self):
        """LLM_JUDGE_TEMPERATURE=3.0 must raise ValidationError."""
        with pytest.raises(ValidationError):
            _make_settings(LLM_JUDGE_TEMPERATURE="3.0")

    def test_valid_temperature_accepted(self):
        """DEFAULT_TEMPERATURE=1.5 should be accepted."""
        settings = _make_settings(DEFAULT_TEMPERATURE="1.5")
        assert settings.DEFAULT_TEMPERATURE == 1.5

    def test_temperature_boundary_zero(self):
        """DEFAULT_TEMPERATURE=0.0 is valid."""
        settings = _make_settings(DEFAULT_TEMPERATURE="0.0")
        assert settings.DEFAULT_TEMPERATURE == 0.0

    def test_temperature_boundary_two(self):
        """DEFAULT_TEMPERATURE=2.0 is valid."""
        settings = _make_settings(DEFAULT_TEMPERATURE="2.0")
        assert settings.DEFAULT_TEMPERATURE == 2.0


# ============================================================================
# Zero-weight normalization guard
# ============================================================================


class TestEmbeddingModelDefaults:
    """Embedding model and dimension defaults, with env var overrides."""

    def test_default_embedding_model(self):
        """DEFAULT_EMBEDDING_MODEL should use the local semantic evaluator."""
        settings = _make_settings()
        assert settings.DEFAULT_EMBEDDING_MODEL == "local-tfidf"

    def test_default_embedding_model_eval(self):
        """EMBEDDING_MODEL (eval pipeline) should use the local semantic evaluator."""
        settings = _make_settings()
        assert settings.EMBEDDING_MODEL == "local-tfidf"

    def test_default_embedding_dimension(self):
        """EMBEDDING_DIMENSION should be 768."""
        settings = _make_settings()
        assert settings.EMBEDDING_DIMENSION == 768

    def test_embedding_dimension_configurable_via_env(self):
        """EMBEDDING_DIMENSION should be overridable via environment variable."""
        settings = _make_settings(EMBEDDING_DIMENSION="1536")
        assert settings.EMBEDDING_DIMENSION == 1536


# ============================================================================
# Zero-weight normalization guard
# ============================================================================


class TestZeroWeightGuard:
    """All zero weights must not cause ZeroDivisionError."""

    def test_all_zero_weights_no_crash(self):
        """Setting active SCORE_WEIGHT_* values to 0.0 must not raise ZeroDivisionError."""
        settings = _make_settings(
            SCORE_WEIGHT_GROUNDEDNESS="0.0",
            SCORE_WEIGHT_ANSWER_QUALITY="0.0",
            SCORE_WEIGHT_SOURCE_DOCUMENT_RECALL="0.0",
        )
        assert settings.SCORE_WEIGHT_GROUNDEDNESS == pytest.approx(1 / 3)
        assert settings.SCORE_WEIGHT_ANSWER_QUALITY == pytest.approx(1 / 3)
        assert settings.SCORE_WEIGHT_SOURCE_DOCUMENT_RECALL == pytest.approx(1 / 3)

    def test_default_score_weights_use_two_judge_model(self):
        """Default score weights expose only the active RAG composite dimensions."""
        settings = _make_settings()

        assert settings.get_default_score_weights() == {
            "groundedness_normalized": pytest.approx(0.45),
            "answer_quality_normalized": pytest.approx(0.40),
            "source_document_recall": pytest.approx(0.15),
        }
