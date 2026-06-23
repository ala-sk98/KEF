from src.qa_evaluation_pipeline.source_diagnostics import (
    calculate_source_match_diagnostics,
    merge_source_diagnostics_into_document_metrics,
)
from src.qa_evaluation_pipeline.source_matching import normalize_source_id


def _result(question_id: str, document_id: str, expected: str, retrieved: str | None) -> dict:
    return {
        "question_id": question_id,
        "document_id": document_id,
        "original_question": f"Question {question_id}?",
        "expected_sources": [expected],
        "search_results": [] if retrieved is None else [{"rank": 1, "metadata": {"source_url": retrieved}}],
    }


def test_source_match_diagnostics_classifies_aliases_missing_sources_and_empty_retrieval() -> None:
    exact_source = "https://www.aircanada.com/ca/en/aco/home/plan/baggage/carry-on.html"
    canonical_expected = "https://www.aircanada.com/ca/en/aco/home/fly/customer-support/cancellation-refund.html"
    canonical_alias = "https://www.aircanada.com/ca/en/aco/home/fly/customer-support/refund-services.html"
    parent_expected = "https://www.aircanada.com/ca/en/aco/home/fly/premium-services.html"
    parent_child = "https://www.aircanada.com/ca/en/aco/home/fly/premium-services/maple-leaf-lounges.html"
    missing_source = "https://www.aircanada.com/ca/en/aco/home/missing.html"
    wrong_expected = "https://www.aircanada.com/ca/en/aco/home/plan/check-in-information.html"
    wrong_retrieved = "https://www.aircanada.com/ca/en/aco/home/plan/baggage/checked.html"
    no_retrieval_expected = "https://www.aircanada.com/ca/en/aco/home/plan/special-assistance/pets.html"

    corpus_source_ids = {
        normalize_source_id(source)
        for source in [
            exact_source,
            canonical_expected,
            parent_expected,
            wrong_expected,
            no_retrieval_expected,
        ]
    }

    diagnostics = calculate_source_match_diagnostics(
        [
            _result("q-exact", "carry-on", exact_source, exact_source),
            _result("q-alias", "refunds", canonical_expected, canonical_alias),
            _result("q-near", "premium", parent_expected, parent_child),
            _result("q-missing", "missing", missing_source, None),
            _result("q-wrong", "check-in", wrong_expected, wrong_retrieved),
            _result("q-empty", "pets", no_retrieval_expected, None),
        ],
        corpus_source_ids=corpus_source_ids,
        top_k=3,
    )

    assert diagnostics["rows_with_expected_sources"] == 6
    assert diagnostics["exact_hits"] == 1
    assert diagnostics["canonical_alias_hits"] == 1
    assert diagnostics["parent_child_near_misses"] == 1
    assert diagnostics["expected_source_missing"] == 1
    assert diagnostics["wrong_source"] == 1
    assert diagnostics["no_retrieval"] == 2
    assert diagnostics["category_counts"]["canonical_alias_hit"] == 1
    assert diagnostics["category_counts"]["expected_source_missing"] == 1
    assert diagnostics["category_counts"]["no_retrieval"] == 1
    assert diagnostics["missing_expected_sources"] == [{"source_url": missing_source, "count": 1}]
    assert diagnostics["examples_by_category"]["canonical_alias_hit"][0]["question_id"] == "q-alias"
    assert diagnostics["documents"]["refunds"]["canonical_alias_rate"] == 1.0
    assert diagnostics["documents"]["pets"]["wrong_source_rate"] == 0.0
    assert diagnostics["documents"]["pets"]["no_retrieval_rate"] == 1.0


def test_merge_source_diagnostics_into_document_metrics() -> None:
    document_metrics = {
        "documents": {
            "refunds": {
                "question_count": 1,
                "retrieval_metrics": {"source_url_recall_at_3": 1.0},
            }
        }
    }
    diagnostics = {
        "documents": {
            "refunds": {
                "exact_hit_rate": 0.0,
                "canonical_hit_rate": 1.0,
                "canonical_alias_rate": 1.0,
                "parent_child_near_miss_rate": 0.0,
                "expected_source_missing_rate": 0.0,
                "wrong_source_rate": 0.0,
                "no_retrieval_rate": 0.0,
            }
        }
    }

    merged = merge_source_diagnostics_into_document_metrics(document_metrics, diagnostics)

    assert merged["documents"]["refunds"]["retrieval_metrics"]["source_url_recall_at_3"] == 1.0
    assert merged["documents"]["refunds"]["retrieval_metrics"]["canonical_alias_rate"] == 1.0
    assert merged["documents"]["refunds"]["retrieval_metrics"]["exact_hit_rate"] == 0.0
