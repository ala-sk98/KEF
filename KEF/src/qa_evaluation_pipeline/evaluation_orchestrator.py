#!/usr/bin/env python3
"""Evaluation orchestration for Air Canada RAG responses."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from src.utils.config import (
    DEFAULT_PARALLEL_BATCH_SIZE,
    ENABLE_LLM_JUDGE,
    ENABLE_RETRIEVAL_METRICS,
    ENABLE_SEMANTIC_EVALUATION,
    settings,
)
from src.utils.models import EvaluationConfigModel, validate_evaluation_result

from .composite_scorer import CompositeScorer
from .data_loader import QADataLoader
from .llm_judge import create_llm_judge_evaluator, get_default_judge_model
from .rag_client import RAGQueryClient
from .results_storage import ResultsStorage
from .retrieval_metrics import RetrievalMetricsCalculator
from .semantic_evaluator import SemanticEvaluator

logger = logging.getLogger(__name__)


class EvaluationOrchestrator:
    """Run a QA set against CHAIAgent RAG and score the retrieved response."""

    _JUDGE_PROMPT_RELATIVE_PATHS: tuple[str, ...] = (
        "prompts/qa_evaluation/groundedness_judge.yaml",
        "prompts/qa_evaluation/answer_quality_judge.yaml",
    )

    def __init__(
        self,
        rag_endpoint: str,
        model_name: str | None = None,
        embedding_model: str | None = None,
        output_dir: str = "data/rag_qa_evaluations",
        progress_callback: Callable[[float, str], Awaitable[None]] | None = None,
        cancellation_check: Callable[[], bool] | None = None,
        run_id: str | None = None,
        evaluation_mode: str = "rag",
        doc_type: str = "air_canada",
        enable_semantic_evaluation: bool | None = None,
        enable_llm_judge: bool | None = None,
        enable_retrieval_metrics: bool | None = None,
    ) -> None:
        self.rag_endpoint = rag_endpoint
        self.model_name = model_name or get_default_judge_model()
        self.embedding_model = embedding_model or settings.DEFAULT_EMBEDDING_MODEL
        self.evaluation_mode = evaluation_mode
        self.doc_type = doc_type or "air_canada"
        self.run_id = run_id
        self._progress_callback = progress_callback
        self._cancellation_check = cancellation_check
        self.current_question_count = 0
        self.enable_semantic_evaluation = (
            ENABLE_SEMANTIC_EVALUATION if enable_semantic_evaluation is None else enable_semantic_evaluation
        )
        self.enable_llm_judge = ENABLE_LLM_JUDGE if enable_llm_judge is None else enable_llm_judge
        self.enable_retrieval_metrics = (
            ENABLE_RETRIEVAL_METRICS if enable_retrieval_metrics is None else enable_retrieval_metrics
        )

        self.output_dir = str(Path(output_dir) / run_id) if run_id else output_dir

        EvaluationConfigModel(
            llm_model=self.model_name,
            embedding_model=self.embedding_model,
            batch_size=DEFAULT_PARALLEL_BATCH_SIZE,
            enable_semantic_evaluation=self.enable_semantic_evaluation,
            enable_llm_judge=self.enable_llm_judge,
            enable_retrieval_metrics=self.enable_retrieval_metrics,
        )

        self.data_loader = QADataLoader()
        needs_rag_answer = self.enable_semantic_evaluation or self.enable_llm_judge
        self.rag_client = RAGQueryClient(
            rag_endpoint,
            timeout=settings.RAG_QUERY_TIMEOUT,
            answer_endpoint=(settings.CHAI_AGENT_ANSWER_URL or None) if needs_rag_answer else None,
            answer_model=settings.CHAI_AGENT_ANSWER_MODEL,
        )
        self.semantic_evaluator = (
            SemanticEvaluator(embedding_model=self.embedding_model) if self.enable_semantic_evaluation else None
        )
        self.llm_judge = create_llm_judge_evaluator(model_name=self.model_name) if self.enable_llm_judge else None
        self.retrieval_metrics = RetrievalMetricsCalculator()
        self.composite_scorer = CompositeScorer()
        self.results_storage = ResultsStorage(self.output_dir)

    def is_cancelled(self) -> bool:
        return bool(self._cancellation_check and self._cancellation_check())

    async def _emit_progress(self, fraction: float, message: str) -> None:
        if self._progress_callback:
            await self._progress_callback(fraction, message)

    def _compute_prompt_hash(self) -> str:
        project_root = Path(__file__).parent.parent.parent
        hasher = hashlib.sha256()
        for rel in self._JUDGE_PROMPT_RELATIVE_PATHS:
            hasher.update(rel.encode("utf-8"))
            hasher.update(b"\x00")
            try:
                hasher.update((project_root / rel).read_bytes())
            except FileNotFoundError:
                logger.debug("Judge prompt %s not found", rel)
            hasher.update(b"\x00")
        return hasher.hexdigest()

    def get_run_metadata(self) -> dict[str, Any]:
        return {
            "llm_judge_model_name": self.model_name,
            "llm_judge_model_version": None,
            "prompt_hash": self._compute_prompt_hash(),
            "config_snapshot": {
                "llm_judge_model": self.model_name,
                "embedding_model": self.embedding_model,
                "enable_semantic_evaluation": self.enable_semantic_evaluation,
                "enable_llm_judge": self.enable_llm_judge,
                "enable_retrieval_metrics": self.enable_retrieval_metrics,
                "evaluation_mode": self.evaluation_mode,
                "doc_type": self.doc_type,
                "rag_endpoint": self.rag_endpoint,
            },
        }

    async def query_rag(self, question: str) -> tuple[str, list[dict[str, Any]]]:
        result = await self.rag_client.query(question)
        return result.answer, result.search_results

    @staticmethod
    def _create_conversation_context(question: str, search_results: list[dict[str, Any]]) -> str:
        context_parts = [f"USER QUESTION:\n{question}"]
        if not search_results:
            return "\n\n".join(context_parts)

        context_parts.append("RETRIEVED CONTEXT:")
        for idx, item in enumerate(search_results[:4], start=1):
            content = str(item.get("content") or "").strip()
            if len(content) > 2000:
                content = f"{content[:2000]}... [truncated]"
            metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
            source = metadata.get("source_url") or metadata.get("url") or metadata.get("source") or ""
            heading = f"[{idx}]"
            if source:
                heading = f"{heading} Source: {source}"
            context_parts.append(f"{heading}\n{content}")

        return "\n\n".join(context_parts)

    def _create_step_tracking_result(self, qa_item: dict) -> dict[str, Any]:
        now = datetime.now().isoformat()
        return {
            "question_id": qa_item.get("question_id", "unknown"),
            "document_id": qa_item.get("document_id", "unknown"),
            "document_type": qa_item.get("document_type", self.doc_type),
            "document_source": qa_item.get("document_id", "unknown"),
            "expected_sources": qa_item.get("expected_sources", []),
            "dataset_source": qa_item.get("dataset_source"),
            "dataset_id": qa_item.get("dataset_id"),
            "provenance": qa_item.get("provenance"),
            "category": qa_item.get("document_type", self.doc_type),
            "data_source": "CHAIAgent RAG",
            "original_question": qa_item.get("question", ""),
            "ground_truth_answer": qa_item.get("answer", ""),
            "rag_answer": "",
            "search_results": [],
            "evaluation_scores": self._empty_scores(),
            "ai_judge_reasoning": None,
            "rag_judge_reasoning": None,
            "timestamp": now,
            "processing_time": None,
            "status": "pending",
            "error_message": None,
            "step_results": {
                "rag_query": {"status": "pending", "error_message": None, "duration_seconds": None},
                "semantic_similarity": {"status": "pending", "error_message": None, "duration_seconds": None},
                "llm_judge": {"status": "pending", "error_message": None, "duration_seconds": None},
                "retrieval_metrics": {"status": "pending", "error_message": None, "duration_seconds": None},
                "composite_scoring": {"status": "pending", "error_message": None, "duration_seconds": None},
            },
        }

    @staticmethod
    def _empty_scores() -> dict[str, Any]:
        return {
            "groundedness_score": None,
            "answer_quality_score": None,
            "groundedness_normalized": None,
            "answer_quality_normalized": None,
            "semantic_similarity": None,
            "llm_judge_accuracy": None,
            "llm_judge_completeness": None,
            "llm_judge_relevance": None,
            "llm_judge_clarity": None,
            "source_document_recall": None,
            "retrieval_metrics": {},
            "composite_score": None,
            "score_completeness_percent": 0.0,
        }

    def _calculate_composite(self, scores: dict[str, Any], result: dict[str, Any], question: str) -> tuple[float, list[str], int]:
        def _score(weights: dict[str, float]) -> tuple[float, list[str], int]:
            composite, missing = self.composite_scorer._weighted_composite(
                weights,
                {
                    **scores,
                    "chronicle_id": result["document_id"],
                    "question": question,
                },
                evaluation_mode="rag",
            )
            return composite, missing, len(weights)

        weights: dict[str, float] = {}
        if self.enable_llm_judge:
            weights["groundedness_normalized"] = self.composite_scorer.weights["groundedness_normalized"]
            weights["answer_quality_normalized"] = self.composite_scorer.weights["answer_quality_normalized"]
            if self.enable_retrieval_metrics:
                weights["source_document_recall"] = self.composite_scorer.weights["source_document_recall"]
        else:
            if self.enable_semantic_evaluation:
                weights["semantic_similarity"] = self.composite_scorer.semantic_weight
            if self.enable_retrieval_metrics:
                weights["source_document_recall"] = self.composite_scorer.weights["source_document_recall"]
        return _score(weights)

    @staticmethod
    def _update_step_result(
        result: dict[str, Any],
        step_name: str,
        status: str,
        error_message: str | None,
        duration_seconds: float,
    ) -> None:
        result["step_results"][step_name] = {
            "status": status,
            "error_message": error_message,
            "duration_seconds": duration_seconds,
        }

    def _create_error_result(self, qa_item: dict, error_message: str, processing_time: float | None = None) -> dict:
        result = self._create_step_tracking_result(qa_item)
        result["status"] = "error"
        result["error_message"] = error_message
        result["processing_time"] = processing_time
        for step in result["step_results"].values():
            if step["status"] == "pending":
                step["status"] = "skipped"
        return result

    async def evaluate_single_qa(self, qa_item: dict) -> dict:
        start_time = time.monotonic()
        result = self._create_step_tracking_result(qa_item)
        question = qa_item.get("question", "")
        ground_truth = qa_item.get("answer", "")

        try:
            step_start = time.monotonic()
            answer, search_results = await self.query_rag(question)
            result["rag_answer"] = answer
            result["search_results"] = search_results
            conversation_context = self._create_conversation_context(question, search_results)
            self._update_step_result(result, "rag_query", "success", None, time.monotonic() - step_start)
            if not answer:
                raise ValueError("CHAIAgent returned an empty RAG response")

            scores = result["evaluation_scores"]

            if self.enable_semantic_evaluation and self.semantic_evaluator is not None:
                step_start = time.monotonic()
                try:
                    scores["semantic_similarity"] = await self.semantic_evaluator.evaluate(ground_truth, answer)
                    self._update_step_result(
                        result, "semantic_similarity", "success", None, time.monotonic() - step_start
                    )
                except Exception as exc:
                    self._update_step_result(
                        result, "semantic_similarity", "error", str(exc), time.monotonic() - step_start
                    )
            else:
                self._update_step_result(result, "semantic_similarity", "skipped", None, 0.0)

            if self.enable_llm_judge and self.llm_judge is not None:
                step_start = time.monotonic()
                try:
                    judge_scores = await self.llm_judge.evaluate(
                        question,
                        ground_truth,
                        answer,
                        conversation_context=conversation_context,
                    )
                    scores.update({k: v for k, v in judge_scores.items() if k != "llm_judge_reasoning"})
                    reasoning = judge_scores.get("llm_judge_reasoning")
                    result["rag_judge_reasoning"] = reasoning
                    result["ai_judge_reasoning"] = reasoning
                    self._update_step_result(result, "llm_judge", "success", None, time.monotonic() - step_start)
                except Exception as exc:
                    self._update_step_result(result, "llm_judge", "error", str(exc), time.monotonic() - step_start)
            else:
                self._update_step_result(result, "llm_judge", "skipped", None, 0.0)

            if self.enable_retrieval_metrics:
                step_start = time.monotonic()
                try:
                    expected_sources = [str(source) for source in qa_item.get("expected_sources", []) if source]
                    if expected_sources:
                        retrieval = self.retrieval_metrics.calculate_expected_source_metrics(
                            search_results, expected_sources, [1, 3]
                        )
                    else:
                        retrieval = self.retrieval_metrics.calculate_metrics(search_results, ground_truth, [1, 3])
                    scores["retrieval_metrics"] = retrieval
                    scores["source_document_recall"] = retrieval.get(
                        "source_url_recall_at_3", retrieval.get("recall_at_3")
                    )
                    self._update_step_result(
                        result, "retrieval_metrics", "success", None, time.monotonic() - step_start
                    )
                except Exception as exc:
                    self._update_step_result(
                        result, "retrieval_metrics", "error", str(exc), time.monotonic() - step_start
                    )
            else:
                self._update_step_result(result, "retrieval_metrics", "skipped", None, 0.0)

            step_start = time.monotonic()
            composite, missing, component_count = self._calculate_composite(scores, result, question)
            scores["composite_score"] = composite
            scores["score_completeness_percent"] = (
                (component_count - len(missing)) / component_count if component_count else 0.0
            )
            self._update_step_result(result, "composite_scoring", "success", None, time.monotonic() - step_start)

            result["status"] = "success"
            result["processing_time"] = time.monotonic() - start_time
            validate_evaluation_result(result)
            return result

        except Exception as exc:
            logger.exception("Evaluation failed for question_id=%s", result.get("question_id"))
            return self._create_error_result(qa_item, str(exc), processing_time=time.monotonic() - start_time)

    async def evaluate_batch(
        self,
        qa_items: list[dict],
        batch_size: int = DEFAULT_PARALLEL_BATCH_SIZE,
        batch_delay: float = 0.0,
    ) -> tuple[list[dict], list[float]]:
        results: list[dict] = []
        batch_times: list[float] = []
        total = len(qa_items)

        for batch_start in range(0, total, batch_size):
            if self.is_cancelled():
                break
            batch = qa_items[batch_start : batch_start + batch_size]
            started = time.monotonic()
            batch_results = await asyncio.gather(*(self.evaluate_single_qa(item) for item in batch))
            results.extend(batch_results)
            batch_times.append(time.monotonic() - started)

            self.current_question_count = len(results)
            await self._emit_progress(
                0.1 + (0.85 * len(results) / max(total, 1)),
                f"Evaluated {len(results)}/{total} questions",
            )

            if batch_delay and batch_start + batch_size < total:
                await asyncio.sleep(batch_delay)

        return results, batch_times

    async def run_full_evaluation(
        self,
        qa_data_dir: str,
        batch_size: int = DEFAULT_PARALLEL_BATCH_SIZE,
        max_files: int | None = None,
        batch_delay: float = 0.0,
        max_questions: int | None = None,
        question_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        start_time = time.monotonic()
        await self._emit_progress(0.02, "Loading evaluation dataset")

        qa_items = self.data_loader.load_qa_data(
            qa_data_dir,
            max_files=max_files,
            doc_type=self.doc_type,
            max_questions=max_questions,
        )
        if question_ids:
            wanted = set(question_ids)
            qa_items = [item for item in qa_items if item.get("question_id") in wanted]
        if not qa_items:
            raise ValueError(f"No Q&A items found in {qa_data_dir}")

        data_stats = self.data_loader.get_data_statistics(qa_items)

        await self._emit_progress(0.1, "Running RAG evaluation")
        evaluation_results, batch_times = await self.evaluate_batch(qa_items, batch_size, batch_delay)

        metrics = self.results_storage.calculate_aggregate_metrics(evaluation_results)
        metrics["timing_metrics"] = {
            "total_duration_seconds": time.monotonic() - start_time,
            "batch_times_seconds": batch_times,
            "average_batch_time_seconds": sum(batch_times) / len(batch_times) if batch_times else 0.0,
        }
        metrics["data_statistics"] = data_stats
        metrics["doc_type"] = self.doc_type
        metrics["evaluation_mode"] = self.evaluation_mode

        metadata = {
            "timestamp": datetime.now().isoformat(),
            "evaluation_model": self.model_name,
            "embedding_model": self.embedding_model,
            "rag_endpoint": self.rag_endpoint,
            **self.get_run_metadata(),
        }
        responses_file = self.results_storage.save_responses(evaluation_results, metadata)
        metrics_file = self.results_storage.save_metrics(metrics)

        await self._emit_progress(1.0, "Evaluation complete")
        return {
            "status": "completed",
            "run_id": self.run_id,
            "total_questions": len(qa_items),
            "successful_evaluations": sum(1 for item in evaluation_results if item.get("status") == "success"),
            "failed_evaluations": sum(1 for item in evaluation_results if item.get("status") == "error"),
            "results_file": str(responses_file),
            "metrics_file": str(metrics_file),
            "metrics": metrics,
        }
