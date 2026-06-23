#!/usr/bin/env python3
"""
Semantic Similarity Evaluator

Implements deterministic local semantic similarity evaluation using TF-IDF
vectors and scikit-learn's cosine similarity calculation.
"""

import asyncio
import logging

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.utils.config import settings
from src.utils.retry_utils import retry_rate_limited_api_call

logger = logging.getLogger(__name__)


class SemanticEvaluator:
    """
    Evaluates semantic similarity between ground truth and RAG answers
    using local TF-IDF vectors and cosine similarity.
    """

    # Default baseline for cosine similarity rescaling.
    # TF-IDF vectors often produce sparse low similarities,
    # so we treat it as the effective zero point.
    SEMANTIC_SIMILARITY_BASELINE = 0.5

    def __init__(self, embedding_model: str | None = None, similarity_baseline: float | None = None):
        """
        Initialize the semantic evaluator.

        Args:
            embedding_model: Local embedding strategy name for metadata/config display.
            similarity_baseline: Baseline cosine similarity mapped to 0.0
                in the rescaled output. Defaults to SEMANTIC_SIMILARITY_BASELINE.
        """
        if embedding_model is None:
            embedding_model = settings.DEFAULT_EMBEDDING_MODEL
        self.embedding_model = embedding_model
        self.similarity_baseline = (
            similarity_baseline if similarity_baseline is not None else self.SEMANTIC_SIMILARITY_BASELINE
        )
        logger.info("Initialized local semantic evaluator with model: %s", self.embedding_model)

    @retry_rate_limited_api_call
    async def get_embeddings(self, texts: list[str]) -> np.ndarray:
        """
        Get local TF-IDF vectors for a list of texts.

        Args:
            texts: List of text strings to embed

        Returns:
            NumPy array of vectors with one row per input text.
        """
        if not texts:
            return np.zeros((0, 0))
        try:
            cleaned_texts = [self._clean_text(text) for text in texts]
            if not any(cleaned_texts):
                return np.zeros((len(texts), 1))
            vectorizer = TfidfVectorizer(stop_words="english")
            matrix = await asyncio.to_thread(vectorizer.fit_transform, cleaned_texts)
            return matrix.toarray()
        except Exception as e:
            logger.error("Error generating local semantic vectors: %s", e)
            return np.zeros((len(texts), 1))

    def rescale_similarity(self, raw_score: float) -> float:
        """
        Rescale a raw cosine similarity score using a calibrated baseline.

        Maps: baseline -> 0.0, 1.0 -> 1.0, below baseline -> 0.0 (clamped).
        Formula: max(0.0, (score - baseline) / (1.0 - baseline))

        Args:
            raw_score: Raw cosine similarity in [-1, 1] or [0, 1].

        Returns:
            Rescaled score in [0.0, 1.0].
        """
        baseline = self.similarity_baseline
        rescaled = (raw_score - baseline) / (1.0 - baseline)
        return max(0.0, rescaled)

    async def calculate_cosine_similarity(self, ground_truth: str, rag_answer: str) -> float | None:
        """
        Calculate cosine similarity between ground truth and RAG answer.

        Args:
            ground_truth: The expected correct answer
            rag_answer: The answer provided by RAG

        Returns:
            Rescaled cosine similarity score in [0.0, 1.0] (0.0 = at-or-below baseline,
            1.0 = identical meaning), or ``None`` when the embedding call failed for
            infrastructure reasons (empty/zero-vector result). Callers treat ``None``
            as "not scored" so it re-weights through the composite scorer instead of
            polluting aggregates with a false 0.0.
        """
        try:
            # Get embeddings for both texts
            texts = [ground_truth, rag_answer]
            embeddings = await self.get_embeddings(texts)

            if embeddings.shape[0] != 2:
                logger.error("Failed to generate embeddings for both texts")
                return None

            # Detect zero vectors (e.g. from vectorization failures).
            # We return None rather than 0.0 so downstream aggregates don't
            # conflate an API failure with a legitimate low-similarity answer.
            if np.allclose(embeddings[0], 0) or np.allclose(embeddings[1], 0):
                logger.warning("Zero-vector semantic vector detected — returning None")
                return None

            # Calculate cosine similarity using scikit-learn
            similarity_matrix = cosine_similarity(
                embeddings[0].reshape(1, -1),  # Ground truth embedding
                embeddings[1].reshape(1, -1),  # RAG answer embedding
            )

            # Extract the raw similarity score
            raw_score = float(similarity_matrix[0, 0])

            # Rescale using calibrated baseline
            similarity_score = self.rescale_similarity(raw_score)

            logger.debug(f"Cosine similarity calculated: {similarity_score:.4f}")

            return similarity_score

        except Exception as e:
            logger.error(f"Error calculating cosine similarity: {e}")
            return None

    async def evaluate(self, ground_truth: str, rag_answer: str) -> float | None:
        """
        Evaluate semantic similarity between ground truth and RAG answer.

        Args:
            ground_truth: The expected correct answer
            rag_answer: The answer provided by RAG

        Returns:
            Rescaled semantic similarity score between 0 and 1 (0.5 = unrelated, 1.0 = identical),
            ``0.0`` when one of the inputs is empty (legitimate "no answer" signal), or
            ``None`` when the embedding infrastructure failed.
        """
        if not ground_truth or not rag_answer:
            logger.warning("Empty ground truth or RAG answer provided")
            return 0.0

        # Clean and normalize texts
        ground_truth_clean = self._clean_text(ground_truth)
        rag_answer_clean = self._clean_text(rag_answer)

        if not ground_truth_clean or not rag_answer_clean:
            logger.warning("Texts became empty after cleaning")
            return 0.0

        # Calculate semantic similarity
        similarity_score = await self.calculate_cosine_similarity(ground_truth_clean, rag_answer_clean)

        if similarity_score is None:
            logger.info("Semantic similarity unavailable (embedding infrastructure failure)")
        else:
            logger.info(f"Semantic similarity score: {similarity_score:.4f}")

        return similarity_score

    def _clean_text(self, text: str) -> str:
        """
        Clean and normalize text for embedding.

        Args:
            text: Raw text to clean

        Returns:
            Cleaned text
        """
        if not text:
            return ""

        # Basic text cleaning
        cleaned = text.strip()

        # Remove excessive whitespace
        import re

        cleaned = re.sub(r"\s+", " ", cleaned)

        # Remove common artifacts
        cleaned = cleaned.replace("\n", " ").replace("\r", " ")

        return cleaned

    async def batch_evaluate(self, ground_truths: list[str], rag_answers: list[str]) -> list[float | None]:
        """
        Evaluate semantic similarity for multiple pairs efficiently.

        Args:
            ground_truths: List of expected correct answers
            rag_answers: List of answers provided by RAG

        Returns:
            List of semantic similarity scores. ``None`` entries indicate
            infrastructure failures (embedding call raised); downstream scoring
            treats these as missing rather than as a zero score.
        """
        if len(ground_truths) != len(rag_answers):
            raise ValueError("Ground truths and RAG answers must have same length")

        scores: list[float | None] = []

        # Process in batches for efficiency
        batch_size = settings.SEMANTIC_EVAL_BATCH_SIZE  # Use centralized config batch size
        for i in range(0, len(ground_truths), batch_size):
            batch_gt = ground_truths[i : i + batch_size]
            batch_kb = rag_answers[i : i + batch_size]

            # Evaluate batch
            batch_tasks = [self.evaluate(gt, kb) for gt, kb in zip(batch_gt, batch_kb, strict=False)]

            batch_scores = await asyncio.gather(*batch_tasks, return_exceptions=True)
            for j, score in enumerate(batch_scores):
                if isinstance(score, BaseException):
                    logger.error("Semantic evaluation failed for pair %d: %s", i + j, score)
                    scores.append(None)
                else:
                    scores.append(score)

        return scores
