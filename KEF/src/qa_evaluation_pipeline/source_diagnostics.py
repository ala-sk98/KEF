"""Source-match diagnostics for retrieval evaluation runs."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from src.qa_evaluation_pipeline.source_matching import (
    canonicalize_source_ids,
    extract_result_source_ids,
    is_parent_child_near_miss,
    normalize_source_id,
)

_CATEGORY_LABELS = {
    "exact_hit": "Exact hit",
    "canonical_alias_hit": "Canonical alias hit",
    "parent_child_near_miss": "Parent/child near miss",
    "expected_source_missing": "Expected source missing from DB",
    "wrong_source": "Wrong source",
    "no_retrieval": "No retrieval",
}


def _safe_divide(numerator: int, denominator: int) -> float:
    return numerator / denominator if denominator else 0.0


def _source_url(result: dict[str, Any]) -> str:
    metadata = result.get("metadata") if isinstance(result.get("metadata"), dict) else {}
    for container in (result, metadata):
        for key in ("source_url", "url", "source", "uri", "href", "canonical_url", "page_url", "document_url"):
            value = container.get(key)
            if value:
                return str(value)
    return ""


def _source_title(result: dict[str, Any]) -> str | None:
    metadata = result.get("metadata") if isinstance(result.get("metadata"), dict) else {}
    for container in (result, metadata):
        value = container.get("title")
        if value:
            return str(value)
    return None


def _retrieved_sources(search_results: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    for index, result in enumerate(search_results[:top_k], start=1):
        source_url = _source_url(result)
        if not source_url:
            continue
        sources.append(
            {
                "rank": int(result.get("rank") or index),
                "source_url": source_url,
                "title": _source_title(result),
            }
        )
    return sources


def _classify_result(
    result: dict[str, Any],
    corpus_source_ids: set[str] | None,
    top_k: int,
) -> dict[str, Any] | None:
    expected_sources = [source for source in result.get("expected_sources") or [] if isinstance(source, str) and source]
    expected_exact_ids = {source_id for source in expected_sources if (source_id := normalize_source_id(source))}
    if not expected_exact_ids:
        return None

    search_results = result.get("search_results")
    if not isinstance(search_results, list):
        search_results = []
    top_results = [item for item in search_results[:top_k] if isinstance(item, dict)]
    result_source_ids = [extract_result_source_ids(item) for item in top_results]
    retrieved_exact_ids = set().union(*result_source_ids) if result_source_ids else set()
    retrieved_canonical_ids = set().union(*(canonicalize_source_ids(ids) for ids in result_source_ids))
    expected_canonical_ids = canonicalize_source_ids(expected_exact_ids)

    exact_hit = bool(expected_exact_ids & retrieved_exact_ids)
    canonical_hit = bool(expected_canonical_ids & retrieved_canonical_ids)
    canonical_alias_hit = canonical_hit and not exact_hit
    parent_child_near_miss = (
        not canonical_hit
        and any(
            is_parent_child_near_miss(expected_id, retrieved_id)
            for expected_id in expected_exact_ids
            for retrieved_id in retrieved_exact_ids
        )
    )

    corpus_presence_available = corpus_source_ids is not None
    missing_expected_sources: list[str] = []
    if corpus_source_ids is not None:
        missing_expected_sources = [
            source for source in expected_sources if normalize_source_id(source) not in corpus_source_ids
        ]
    all_expected_missing = bool(
        corpus_source_ids is not None and expected_sources and len(missing_expected_sources) == len(expected_sources)
    )
    no_retrieval = not top_results
    wrong_source = (
        not exact_hit
        and not canonical_hit
        and not parent_child_near_miss
        and not all_expected_missing
        and not no_retrieval
    )

    if exact_hit:
        category = "exact_hit"
    elif canonical_alias_hit:
        category = "canonical_alias_hit"
    elif parent_child_near_miss:
        category = "parent_child_near_miss"
    elif all_expected_missing:
        category = "expected_source_missing"
    elif no_retrieval:
        category = "no_retrieval"
    else:
        category = "wrong_source"

    return {
        "question_id": str(result.get("question_id") or ""),
        "document_id": str(result.get("document_id") or "unknown"),
        "question": str(result.get("original_question") or result.get("question") or ""),
        "expected_sources": expected_sources,
        "retrieved_sources": _retrieved_sources(top_results, top_k),
        "category": category,
        "category_label": _CATEGORY_LABELS[category],
        "exact_hit": exact_hit,
        "canonical_alias_hit": canonical_alias_hit,
        "canonical_hit": canonical_hit,
        "parent_child_near_miss": parent_child_near_miss,
        "expected_source_missing": all_expected_missing,
        "missing_expected_sources": missing_expected_sources,
        "wrong_source": wrong_source,
        "no_retrieval": no_retrieval,
        "corpus_presence_available": corpus_presence_available,
    }


def calculate_source_match_diagnostics(
    results: list[dict[str, Any]],
    *,
    corpus_source_ids: set[str] | None = None,
    top_k: int = 3,
    sample_limit: int = 10,
) -> dict[str, Any]:
    """Classify expected-source retrieval outcomes for a run."""
    classified: list[dict[str, Any]] = []
    for result in results:
        if not isinstance(result, dict):
            continue
        item = _classify_result(result, corpus_source_ids, top_k)
        if item is not None:
            classified.append(item)
    total = len(classified)
    counter = Counter(item["category"] for item in classified)
    exact_hits = sum(1 for item in classified if item["exact_hit"])
    canonical_alias_hits = sum(1 for item in classified if item["canonical_alias_hit"])
    canonical_hits = sum(1 for item in classified if item["canonical_hit"])
    parent_child_near_misses = sum(1 for item in classified if item["parent_child_near_miss"])
    expected_source_missing = sum(1 for item in classified if item["expected_source_missing"])
    wrong_source = sum(1 for item in classified if item["wrong_source"])
    no_retrieval = sum(1 for item in classified if item["no_retrieval"])

    examples_by_category: dict[str, list[dict[str, Any]]] = {}
    for category in _CATEGORY_LABELS:
        examples = [item for item in classified if item["category"] == category][:sample_limit]
        if examples:
            examples_by_category[category] = examples

    document_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in classified:
        document_groups[item["document_id"]].append(item)

    documents: dict[str, dict[str, Any]] = {}
    for document_id, items in document_groups.items():
        count = len(items)
        documents[document_id] = {
            "question_count": count,
            "exact_hit_rate": _safe_divide(sum(1 for item in items if item["exact_hit"]), count),
            "canonical_hit_rate": _safe_divide(sum(1 for item in items if item["canonical_hit"]), count),
            "canonical_alias_rate": _safe_divide(sum(1 for item in items if item["canonical_alias_hit"]), count),
            "parent_child_near_miss_rate": _safe_divide(
                sum(1 for item in items if item["parent_child_near_miss"]), count
            ),
            "expected_source_missing_rate": _safe_divide(
                sum(1 for item in items if item["expected_source_missing"]), count
            ),
            "wrong_source_rate": _safe_divide(sum(1 for item in items if item["wrong_source"]), count),
            "no_retrieval_rate": _safe_divide(sum(1 for item in items if item["no_retrieval"]), count),
        }

    missing_source_counts = Counter(
        source for item in classified for source in item.get("missing_expected_sources", [])
    )

    return {
        "top_k": top_k,
        "rows_with_expected_sources": total,
        "corpus_presence_available": corpus_source_ids is not None,
        "exact_hits": exact_hits,
        "exact_hit_rate": _safe_divide(exact_hits, total),
        "canonical_hits": canonical_hits,
        "canonical_hit_rate": _safe_divide(canonical_hits, total),
        "canonical_alias_hits": canonical_alias_hits,
        "canonical_alias_rate": _safe_divide(canonical_alias_hits, total),
        "parent_child_near_misses": parent_child_near_misses,
        "parent_child_near_miss_rate": _safe_divide(parent_child_near_misses, total),
        "expected_source_missing": expected_source_missing,
        "expected_source_missing_rate": _safe_divide(expected_source_missing, total),
        "wrong_source": wrong_source,
        "wrong_source_rate": _safe_divide(wrong_source, total),
        "no_retrieval": no_retrieval,
        "no_retrieval_rate": _safe_divide(no_retrieval, total),
        "category_counts": dict(counter),
        "missing_expected_sources": [
            {"source_url": source_url, "count": count}
            for source_url, count in missing_source_counts.most_common(sample_limit)
        ],
        "examples_by_category": examples_by_category,
        "documents": dict(sorted(documents.items())),
    }


def merge_source_diagnostics_into_document_metrics(
    document_level_metrics: dict[str, Any],
    diagnostics: dict[str, Any] | None,
) -> dict[str, Any]:
    """Add source diagnostic rates into document retrieval metrics for table display."""
    if not diagnostics:
        return document_level_metrics
    documents = document_level_metrics.get("documents")
    diagnostic_documents = diagnostics.get("documents")
    if not isinstance(documents, dict) or not isinstance(diagnostic_documents, dict):
        return document_level_metrics

    for document_id, doc_metrics in documents.items():
        if not isinstance(doc_metrics, dict):
            continue
        diagnostic_metrics = diagnostic_documents.get(document_id)
        if not isinstance(diagnostic_metrics, dict):
            continue
        retrieval_metrics = doc_metrics.setdefault("retrieval_metrics", {})
        if not isinstance(retrieval_metrics, dict):
            retrieval_metrics = {}
            doc_metrics["retrieval_metrics"] = retrieval_metrics
        for key in (
            "exact_hit_rate",
            "canonical_hit_rate",
            "canonical_alias_rate",
            "parent_child_near_miss_rate",
            "expected_source_missing_rate",
            "wrong_source_rate",
            "no_retrieval_rate",
        ):
            value = diagnostic_metrics.get(key)
            if isinstance(value, int | float):
                retrieval_metrics[key] = float(value)
    return document_level_metrics
