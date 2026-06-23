"""Document-level aggregation helpers for evaluation results."""

from __future__ import annotations

import statistics
from collections import defaultdict
from typing import Any


_SOURCE_RECALL_KEYS = ("source_url_recall_at_3", "recall_at_3", "source_url_recall_at_8", "recall_at_8")


def _numeric_score(result: dict[str, Any], key: str) -> float | None:
    value = result.get("evaluation_scores", {}).get(key)
    if isinstance(value, int | float):
        return float(value)
    return None


def _normalized_judge_score(result: dict[str, Any], score_key: str, fallback_key: str) -> float | None:
    score = _numeric_score(result, score_key)
    if score is None:
        score = _numeric_score(result, fallback_key)
    if score is None:
        return None
    return score / 5 if score > 1 else score


def _source_recall(result: dict[str, Any]) -> float | None:
    score = _numeric_score(result, "source_document_recall")
    if score is not None:
        return score

    metrics = _retrieval_metrics(result)
    for key in _SOURCE_RECALL_KEYS:
        value = metrics.get(key)
        if value is not None:
            return value
    return None


def _retrieval_metrics(result: dict[str, Any]) -> dict[str, float]:
    retrieval_metrics = result.get("evaluation_scores", {}).get("retrieval_metrics")
    if not isinstance(retrieval_metrics, dict):
        return {}
    return {
        key: float(value)
        for key, value in retrieval_metrics.items()
        if isinstance(key, str) and isinstance(value, int | float)
    }


def _mean(values: list[float | None]) -> float | None:
    numeric = [value for value in values if value is not None]
    if not numeric:
        return None
    return statistics.mean(numeric)


def _stdev(values: list[float | None]) -> float:
    numeric = [value for value in values if value is not None]
    return statistics.stdev(numeric) if len(numeric) > 1 else 0.0


def calculate_document_level_metrics(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Calculate evaluation metrics aggregated by source document id."""
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for result in results:
        groups[str(result.get("document_id") or "unknown")].append(result)

    documents: dict[str, dict[str, Any]] = {}
    for doc_id, items in groups.items():
        composite_scores = [_numeric_score(item, "composite_score") for item in items]
        source_recalls = [_source_recall(item) for item in items]
        retrieval_metric_names = sorted({key for item in items for key in _retrieval_metrics(item)})
        groundedness_scores = [
            _normalized_judge_score(item, "groundedness_score", "llm_judge_accuracy") for item in items
        ]
        answer_quality_scores = [
            _normalized_judge_score(item, "answer_quality_score", "llm_judge_completeness") for item in items
        ]

        documents[doc_id] = {
            "question_count": len(items),
            "scored_count": sum(1 for score in composite_scores if score is not None),
            "source_recall_count": sum(1 for score in source_recalls if score is not None),
            "avg_groundedness_score": _mean(groundedness_scores),
            "avg_answer_quality_score": _mean(answer_quality_scores),
            "avg_source_document_recall": _mean(source_recalls),
            "avg_composite_score": _mean(composite_scores),
            "std_composite_score": _stdev(composite_scores),
            "retrieval_metrics": {
                metric_name: _mean([_retrieval_metrics(item).get(metric_name) for item in items])
                for metric_name in retrieval_metric_names
            },
        }

    scored_docs = sorted(
        ((doc_id, metrics) for doc_id, metrics in documents.items() if metrics["avg_composite_score"] is not None),
        key=lambda item: item[1]["avg_composite_score"],
        reverse=True,
    )
    return {
        "total_documents": len(documents),
        "documents": dict(sorted(documents.items())),
        "top_performing_documents": dict(scored_docs[:10]),
        "bottom_performing_documents": dict(scored_docs[-10:]) if len(scored_docs) > 10 else {},
    }
