#!/usr/bin/env python3
"""
QA Evaluation Pipeline Package

A comprehensive evaluation pipeline for assessing RAG response quality against
ground truth Q&A pairs using semantic similarity, LLM judge scoring, and
retrieval metrics.
"""

from .composite_scorer import CompositeScorer
from .data_loader import QADataLoader
from .evaluation_orchestrator import EvaluationOrchestrator
from .llm_judge import LLMJudgeEvaluator
from .results_storage import ResultsStorage
from .retrieval_metrics import RetrievalMetricsCalculator
from .semantic_evaluator import SemanticEvaluator

__version__ = "1.0.0"
__author__ = "Backend Agent Team"

__all__ = [
    "EvaluationOrchestrator",
    "SemanticEvaluator",
    "LLMJudgeEvaluator",
    "RetrievalMetricsCalculator",
    "CompositeScorer",
    "QADataLoader",
    "ResultsStorage",
]
