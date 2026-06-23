#!/usr/bin/env python3
"""
Composite Scorer

Implements the composite scoring framework that combines semantic similarity,
GPT judge scores and retrieval metrics into a single weighted evaluation score.
"""

import logging
from typing import Any

from src.utils.config import settings

logger = logging.getLogger(__name__)


# Components that are expected to be absent for a given evaluation mode. When a
# missing component appears in this whitelist, the log is downgraded from
# WARNING to DEBUG so routine per-row logs don't drown out real failures.
EXPECTED_ABSENT: dict[str, set[str]] = {}


class CompositeScorer:
    """
    Calculates composite evaluation scores by combining groundedness, answer
    quality, and retrieval recall with configurable weights.
    """

    def __init__(
        self,
        semantic_weight: float | None = None,
        groundedness_weight: float | None = None,
        answer_quality_weight: float | None = None,
        retrieval_weight: float | None = None,
    ):
        """
        Initialize the composite scorer with evaluation weights.

        Args:
            semantic_weight: Legacy semantic-only fallback weight.
            groundedness_weight: Weight for groundedness judge score (default: from centralized config)
            answer_quality_weight: Weight for answer quality judge score (default: from centralized config)
            retrieval_weight: Weight for source document recall score (default: from centralized config)
        """
        self.semantic_weight = (
            semantic_weight if semantic_weight is not None else settings.SCORE_WEIGHT_SEMANTIC_SIMILARITY
        )
        self.weights = {
            "groundedness_normalized": groundedness_weight
            if groundedness_weight is not None
            else settings.SCORE_WEIGHT_GROUNDEDNESS,
            "answer_quality_normalized": answer_quality_weight
            if answer_quality_weight is not None
            else settings.SCORE_WEIGHT_ANSWER_QUALITY,
            "source_document_recall": retrieval_weight
            if retrieval_weight is not None
            else settings.SCORE_WEIGHT_SOURCE_DOCUMENT_RECALL,
        }
        self._normalize_weights(self.weights, "active RAG composite")

        self.simple_judge_weights = self.weights.copy()

        logger.info(f"Initialized composite scorer with active weights: {self.weights}")

    @staticmethod
    def _normalize_weights(weights: dict[str, float], label: str) -> None:
        """Normalize a score weight mapping in place."""
        total_weight = sum(weights.values())
        if total_weight <= 0:
            logger.warning(f"All {label} weights are zero. Assigning equal weights.")
            equal_weight = 1.0 / len(weights)
            for key in weights:
                weights[key] = equal_weight
            return

        if abs(total_weight - 1.0) > 0.001:
            logger.warning(f"{label} weights sum to {total_weight:.3f}, not 1.0. Normalizing.")
            for key in weights:
                weights[key] /= total_weight

    @staticmethod
    def _weighted_composite(
        weights: dict[str, float],
        evaluation_results: dict[str, Any],
        evaluation_mode: str | None = None,
    ) -> tuple[float, list[str]]:
        """Shared weighted-composite kernel.

        Used by :meth:`calculate_composite_score`.
        Missing or non-numeric components are dropped and the remaining weights
        are re-normalized so the max attainable score is still 1.0.

        Args:
            weights: Component → weight mapping for this composite.
            evaluation_results: Scores keyed by component name. May also carry
                ``chronicle_id`` and ``question`` for log context.
            evaluation_mode: Optional mode label used to suppress expected-absent
                warnings via :data:`EXPECTED_ABSENT`.
        """
        try:
            missing_components: list[str] = []
            present_scores: dict[str, float] = {}

            for component in weights:
                score = evaluation_results.get(component, None)

                if score is None:
                    missing_components.append(component)
                    continue

                if not isinstance(score, int | float):
                    logger.warning(f"Invalid score type for {component}: {type(score)}")
                    missing_components.append(component)
                    continue

                score = float(score)
                score = max(0.0, min(1.0, score))  # Clamp to [0, 1]

                if score == 0.0:
                    logger.debug(f"Component {component} has intentional zero score")

                present_scores[component] = score

            if missing_components:
                chronicle_id = evaluation_results.get("chronicle_id", "unknown")
                question_raw = str(evaluation_results.get("question", "unknown"))
                question = question_raw[:100] + "..." if len(question_raw) > 100 else question_raw
                expected_absent = EXPECTED_ABSENT.get(evaluation_mode or "", set())
                expected_missing = [c for c in missing_components if c in expected_absent]
                unexpected_missing = [c for c in missing_components if c not in expected_absent]

                if unexpected_missing:
                    logger.warning(
                        f"Missing scores for chronicle_id: {chronicle_id}, question: '{question}', "
                        f"components: {unexpected_missing}"
                    )
                if expected_missing:
                    logger.debug(
                        f"Expected-absent components for chronicle_id: {chronicle_id}, "
                        f"question: '{question}', mode: {evaluation_mode}, components: {expected_missing}"
                    )

            if not present_scores:
                logger.warning("No valid component scores available")
                return 0.0, missing_components

            active_weight_sum = sum(weights[c] for c in present_scores)
            composite_score = 0.0
            for component, score in present_scores.items():
                normalized_weight = weights[component] / active_weight_sum
                weighted_score = score * normalized_weight
                composite_score += weighted_score
                logger.debug(f"{component}: {score:.3f} * {normalized_weight:.3f} = {weighted_score:.3f}")

            composite_score = max(0.0, min(1.0, composite_score))
            logger.debug(f"Calculated composite score: {composite_score:.3f}")

            return composite_score, missing_components

        except Exception as e:
            logger.error(f"Error calculating composite score: {e}")
            return 0.0, []

    def calculate_composite_score(
        self,
        evaluation_results: dict[str, float],
        evaluation_mode: str | None = None,
    ) -> tuple[float, list[str]]:
        """
        Calculate the composite evaluation score from individual component scores.

        When some components are missing (None or invalid), the remaining weights are
        re-normalized so the maximum attainable score stays 1.0.

        Args:
            evaluation_results: Dictionary containing individual evaluation scores
            evaluation_mode: Optional mode identifier (e.g., ``"rag"`` or
                ``"rag"``). Controls which missing components are expected by
                design and should only be logged at DEBUG level
                (see :data:`EXPECTED_ABSENT`). When ``None`` no whitelist is
                applied.

        Returns:
            Tuple of (composite_score, missing_components) where composite_score is
            between 0.0 and 1.0 and missing_components is a list of component names
            that had no valid score.
        """
        return self._weighted_composite(self.weights, evaluation_results, evaluation_mode)

    def calculate_simple_judge_score(
        self,
        evaluation_results: dict[str, float],
        evaluation_mode: str | None = None,
    ) -> tuple[float, list[str]]:
        """Calculate composite score from the two GPT judge scores plus retrieval recall."""
        return self._weighted_composite(self.simple_judge_weights, evaluation_results, evaluation_mode)

    def get_score_breakdown(self, evaluation_results: dict[str, float]) -> dict[str, dict[str, float]]:
        """
        Get detailed breakdown of how the composite score was calculated.

        Args:
            evaluation_results: Dictionary containing individual evaluation scores

        Returns:
            Dictionary with detailed score breakdown
        """
        breakdown: dict[str, dict[str, Any]] = {"components": {}, "summary": {}}

        try:
            # First pass: collect present components, skipping missing/invalid
            present_components: list[tuple[str, float]] = []

            for component, weight in self.weights.items():
                raw_score = evaluation_results.get(component)

                # Skip missing or None values (matching calculate_composite_score)
                if raw_score is None:
                    continue

                # Skip non-numeric values (matching calculate_composite_score)
                if not isinstance(raw_score, int | float):
                    logger.warning(f"Invalid score type for {component}: {type(raw_score)}")
                    continue

                raw_score = float(raw_score)
                raw_score = max(0.0, min(1.0, raw_score))
                present_components.append((component, raw_score))

            # Re-normalize weights over the present components (matching calculate_composite_score)
            active_weight_sum = sum(self.weights[c] for c, _ in present_components)
            total_weighted_score = 0.0
            component_data: list[tuple[str, float, float, float]] = []

            for component, raw_score in present_components:
                if active_weight_sum > 0:
                    normalized_weight = self.weights[component] / active_weight_sum
                else:
                    normalized_weight = self.weights[component]
                weighted_score = raw_score * normalized_weight
                total_weighted_score += weighted_score
                component_data.append((component, raw_score, normalized_weight, weighted_score))

            # Second pass: compute contribution_percent against the final total
            for component, raw_score, weight, weighted_score in component_data:
                breakdown["components"][component] = {
                    "raw_score": raw_score,
                    "weight": weight,
                    "weighted_score": weighted_score,
                    "contribution_percent": (weighted_score / max(total_weighted_score, 0.001)) * 100,
                }

            present_count = len(breakdown["components"])
            breakdown["summary"] = {
                "composite_score": total_weighted_score,
                "total_weight": sum(self.weights.values()),
                "components_count": present_count,
            }

        except Exception as e:
            logger.error(f"Error creating score breakdown: {e}")

        return breakdown

    def get_weights(self) -> dict[str, float]:
        """Get the current scoring weights."""
        return self.weights.copy()

    def update_weights(self, new_weights: dict[str, float]) -> None:
        """
        Update the scoring weights.

        Args:
            new_weights: Dictionary of new weights for components
        """
        # Validate new weights
        for component, weight in new_weights.items():
            if component not in self.weights:
                logger.warning(f"Unknown component in new weights: {component}")
                continue

            if not isinstance(weight, int | float) or weight < 0:
                logger.warning(f"Invalid weight for {component}: {weight}")
                continue

            self.weights[component] = float(weight)

        # Normalize weights to sum to 1.0
        total_weight = sum(self.weights.values())
        if total_weight > 0:
            for component in self.weights:
                self.weights[component] /= total_weight

        self.simple_judge_weights = self.weights.copy()
        logger.info(f"Updated weights: {self.weights}")
